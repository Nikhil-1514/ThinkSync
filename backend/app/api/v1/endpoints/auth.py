from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import AuthContext, get_auth_context
from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.organization import OrganizationMembership, User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MembershipSummary,
    TokenResponse,
    UpdateProfileRequest,
    UserProfile,
)
from app.schemas.common import MessageResponse
from app.services.audit import log_audit_event

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _build_user_profile(
    user: User, active_membership: OrganizationMembership | None
) -> UserProfile:
    active_memberships = [
        MembershipSummary(
            id=m.id,
            organization_id=m.organization_id,
            organization_name=m.organization.name,
            organization_type=m.organization.org_type,
            role=m.role,
            is_active=m.is_active,
            is_primary=m.is_primary,
        )
        for m in user.memberships
        if m.is_active and m.organization.is_active
    ]
    active_summary = (
        next((m for m in active_memberships if m.id == active_membership.id), None)
        if active_membership
        else None
    )
    return UserProfile(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        is_active=user.is_active,
        is_platform_admin=user.is_platform_admin,
        created_at=user.created_at,
        active_membership=active_summary,
        memberships=active_memberships,
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user = db.scalar(
        select(User)
        .options(
            joinedload(User.memberships).joinedload(OrganizationMembership.organization)
        )
        .where(User.email == payload.email.lower().strip())
    )
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_CREDENTIALS",
            message="Invalid email or password",
        )

    if not user.is_active:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="ACCOUNT_DISABLED",
            message="Your account has been disabled",
        )

    active_memberships = [
        m for m in user.memberships if m.is_active and m.organization.is_active
    ]

    selected_membership: OrganizationMembership | None = None
    if payload.organization_id:
        selected_membership = next(
            (m for m in active_memberships if m.organization_id == payload.organization_id),
            None,
        )
        if selected_membership is None and not user.is_platform_admin:
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="ORG_ACCESS_DENIED",
                message="You do not belong to the specified organization",
            )
    elif active_memberships:
        selected_membership = next(
            (m for m in active_memberships if m.is_primary), active_memberships[0]
        )

    if selected_membership is None and not user.is_platform_admin:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="NO_ACTIVE_ORGANIZATION",
            message="No active organization membership found for this user",
        )

    settings = get_settings()
    claims = {}
    if selected_membership is not None:
        claims["org_id"] = str(selected_membership.organization_id)
        claims["role"] = selected_membership.role.value

    token = create_access_token(subject=str(user.id), extra_claims=claims)

    log_audit_event(
        db,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        organization_id=selected_membership.organization_id if selected_membership else None,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=_build_user_profile(user, selected_membership),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    log_audit_event(
        db,
        action="USER_LOGOUT",
        entity_type="user",
        entity_id=str(ctx.user.id),
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization_id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserProfile)
def get_me(ctx: AuthContext = Depends(get_auth_context)) -> UserProfile:
    return _build_user_profile(ctx.user, ctx.membership)


@router.patch("/me", response_model=UserProfile)
def update_me(
    payload: UpdateProfileRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> UserProfile:
    if payload.full_name is not None:
        ctx.user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        ctx.user.phone = payload.phone.strip()

    log_audit_event(
        db,
        action="USER_PROFILE_UPDATED",
        entity_type="user",
        entity_id=str(ctx.user.id),
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization_id,
    )
    db.commit()
    db.refresh(ctx.user)
    return _build_user_profile(ctx.user, ctx.membership)


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    if not verify_password(payload.current_password, ctx.user.hashed_password):
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_CURRENT_PASSWORD",
            message="Current password is incorrect",
        )

    ctx.user.hashed_password = hash_password(payload.new_password)
    log_audit_event(
        db,
        action="USER_PASSWORD_CHANGED",
        entity_type="user",
        entity_id=str(ctx.user.id),
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization_id,
    )
    db.commit()
    return MessageResponse(message="Password updated successfully")
