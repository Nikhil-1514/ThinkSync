from dataclasses import dataclass
from typing import Callable, Iterable, Optional
import uuid

from fastapi import Depends, Header, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.enums import OrganizationType, UserRole
from app.models.organization import Organization, OrganizationMembership, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    membership: Optional[OrganizationMembership]
    organization: Optional[Organization]

    @property
    def role(self) -> Optional[UserRole]:
        if self.user.is_platform_admin and self.membership is None:
            return UserRole.PLATFORM_ADMIN
        return self.membership.role if self.membership else None

    @property
    def organization_id(self) -> Optional[uuid.UUID]:
        return self.organization.id if self.organization else None

    @property
    def org_type(self) -> Optional[OrganizationType]:
        return self.organization.org_type if self.organization else None


def get_auth_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_organization_id: Optional[str] = Header(default=None, alias="X-Organization-Id"),
    db: Session = Depends(get_db),
) -> AuthContext:
    if credentials is None or not credentials.credentials:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="AUTH_REQUIRED",
            message="Authentication credentials were not provided",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id_str = payload.get("sub")
        if not user_id_str:
            raise ValueError("Missing subject")
        user_id = uuid.UUID(user_id_str)
    except (ValueError, TypeError) as exc:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Invalid or expired authentication token",
        ) from exc

    user = db.scalar(
        select(User)
        .options(
            joinedload(User.memberships).joinedload(OrganizationMembership.organization)
        )
        .where(User.id == user_id)
    )
    if user is None or not user.is_active:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="USER_INACTIVE",
            message="User account not found or inactive",
        )

    active_memberships = [
        m for m in user.memberships if m.is_active and m.organization.is_active
    ]

    selected_membership: Optional[OrganizationMembership] = None
    requested_org_id_str = x_organization_id or payload.get("org_id")

    if requested_org_id_str:
        try:
            requested_org_id = uuid.UUID(str(requested_org_id_str))
        except ValueError as exc:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_ORG_HEADER",
                message="Invalid organization ID",
            ) from exc

        for m in active_memberships:
            if m.organization_id == requested_org_id:
                selected_membership = m
                break
        if selected_membership is None and not user.is_platform_admin:
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="ORG_ACCESS_DENIED",
                message="You do not have active membership in the requested organization",
            )
    elif active_memberships:
        selected_membership = next(
            (m for m in active_memberships if m.is_primary), active_memberships[0]
        )

    if selected_membership is None and not user.is_platform_admin:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="NO_ACTIVE_ORGANIZATION",
            message="User has no active organization membership",
        )

    return AuthContext(
        user=user,
        membership=selected_membership,
        organization=selected_membership.organization if selected_membership else None,
    )


def require_roles(
    allowed_roles: Iterable[UserRole],
    allowed_org_types: Optional[Iterable[OrganizationType]] = None,
) -> Callable[[AuthContext], AuthContext]:
    allowed_role_set = set(allowed_roles)
    allowed_org_type_set = set(allowed_org_types) if allowed_org_types else None

    def dependency(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if ctx.user.is_platform_admin:
            return ctx

        if ctx.membership is None or ctx.organization is None:
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="NO_ACTIVE_ORGANIZATION",
                message="Active organization membership required",
            )

        if ctx.membership.role not in allowed_role_set:
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="INSUFFICIENT_ROLE",
                message="Your role is not authorized to perform this action",
            )

        if (
            allowed_org_type_set is not None
            and ctx.organization.org_type not in allowed_org_type_set
        ):
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="ORG_TYPE_MISMATCH",
                message="Your organization type is not authorized for this resource",
            )

        return ctx

    return dependency
