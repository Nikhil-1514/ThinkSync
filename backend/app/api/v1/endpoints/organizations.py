from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.deps import AuthContext, get_auth_context, require_roles
from app.core.exceptions import AppError
from app.core.security import hash_password
from app.db.session import get_db
from app.models.enums import OrganizationType, UserRole
from app.models.organization import (
    Organization,
    OrganizationMembership,
    ServiceArea,
    User,
)
from app.schemas.common import PaginatedResponse
from app.schemas.organization import (
    MembershipCreate,
    MembershipResponse,
    MembershipUpdate,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    ServiceAreaCreate,
    ServiceAreaResponse,
)
from app.services.audit import log_audit_event

router = APIRouter(prefix="/organizations", tags=["Organizations"])

ADMIN_ROLES = [
    UserRole.CLINIC_ADMIN,
    UserRole.HOSPITAL_ADMIN,
    UserRole.PLATFORM_ADMIN,
]

ORG_ALLOWED_ROLES = {
    OrganizationType.CLINIC: {
        UserRole.CLINIC_ADMIN,
        UserRole.CLINIC_DOCTOR,
        UserRole.CLINIC_STAFF,
    },
    OrganizationType.HOSPITAL: {
        UserRole.HOSPITAL_ADMIN,
        UserRole.HOSPITAL_REVIEWER,
        UserRole.HOSPITAL_STAFF,
    },
    OrganizationType.COMMUNITY_HEALTH_ORG: {
        UserRole.ASHA_WORKER,
    },
}


def _ensure_org_access(ctx: AuthContext, org_id: uuid.UUID) -> None:
    if ctx.user.is_platform_admin:
        return
    if ctx.organization_id != org_id:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="ORG_ISOLATION_VIOLATION",
            message="You cannot access or modify another organization's resources",
        )


@router.get("", response_model=PaginatedResponse[OrganizationResponse])
def list_organizations(
    org_type: Optional[OrganizationType] = Query(default=None),
    district: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OrganizationResponse]:
    """List active organizations (e.g. hospitals for referral selection)."""
    query = select(Organization).where(Organization.is_active.is_(True))
    if org_type is not None:
        query = query.where(Organization.org_type == org_type)
    if district:
        query = query.where(Organization.district.ilike(f"%{district.strip()}%"))

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Organization.name.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedResponse(
        items=[OrganizationResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_organization(
    payload: OrganizationCreate,
    ctx: AuthContext = Depends(require_roles([UserRole.PLATFORM_ADMIN])),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    if payload.registration_code:
        existing = db.scalar(
            select(Organization).where(
                Organization.registration_code == payload.registration_code
            )
        )
        if existing:
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="DUPLICATE_REGISTRATION_CODE",
                message="An organization with this registration code already exists",
            )

    org = Organization(
        name=payload.name.strip(),
        org_type=payload.org_type,
        registration_code=payload.registration_code,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
        address=payload.address,
        district=payload.district.strip(),
        state=payload.state,
    )
    db.add(org)
    db.flush()

    log_audit_event(
        db,
        action="ORGANIZATION_CREATED",
        entity_type="organization",
        entity_id=str(org.id),
        actor_user_id=ctx.user.id,
        organization_id=org.id,
        details={"name": org.name, "org_type": org.org_type.value},
    )
    db.commit()
    db.refresh(org)
    return OrganizationResponse.model_validate(org)


@router.get("/current", response_model=OrganizationResponse)
def get_current_organization(
    ctx: AuthContext = Depends(get_auth_context),
) -> OrganizationResponse:
    if ctx.organization is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NO_ACTIVE_ORGANIZATION",
            message="No active organization in current context",
        )
    return OrganizationResponse.model_validate(ctx.organization)


@router.get("/{org_id}", response_model=OrganizationResponse)
def get_organization(
    org_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    _ensure_org_access(ctx, org_id)
    org = db.get(Organization, org_id)
    if org is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="ORGANIZATION_NOT_FOUND",
            message="Organization not found",
        )
    return OrganizationResponse.model_validate(org)


@router.patch("/{org_id}", response_model=OrganizationResponse)
def update_organization(
    org_id: uuid.UUID,
    payload: OrganizationUpdate,
    ctx: AuthContext = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    _ensure_org_access(ctx, org_id)
    org = db.get(Organization, org_id)
    if org is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="ORGANIZATION_NOT_FOUND",
            message="Organization not found",
        )

    for field in ("name", "phone", "address", "district", "state", "working_hours", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(org, field, val.strip() if isinstance(val, str) else val)
    if payload.email is not None:
        org.email = str(payload.email)

    log_audit_event(
        db,
        action="ORGANIZATION_UPDATED",
        entity_type="organization",
        entity_id=str(org.id),
        actor_user_id=ctx.user.id,
        organization_id=org.id,
    )
    db.commit()
    db.refresh(org)
    return OrganizationResponse.model_validate(org)


@router.get("/{org_id}/memberships", response_model=List[MembershipResponse])
def list_memberships(
    org_id: uuid.UUID,
    ctx: AuthContext = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> List[MembershipResponse]:
    _ensure_org_access(ctx, org_id)
    rows = db.scalars(
        select(OrganizationMembership)
        .options(joinedload(OrganizationMembership.user))
        .where(OrganizationMembership.organization_id == org_id)
        .order_by(OrganizationMembership.created_at.desc())
    ).all()
    return [
        MembershipResponse(
            id=m.id,
            user_id=m.user_id,
            organization_id=m.organization_id,
            user_email=m.user.email,
            user_full_name=m.user.full_name,
            user_phone=m.user.phone,
            role=m.role,
            is_active=m.is_active,
            is_primary=m.is_primary,
            created_at=m.created_at,
        )
        for m in rows
    ]


@router.post(
    "/{org_id}/memberships",
    response_model=MembershipResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_membership(
    org_id: uuid.UUID,
    payload: MembershipCreate,
    ctx: AuthContext = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> MembershipResponse:
    _ensure_org_access(ctx, org_id)
    org = db.get(Organization, org_id)
    if org is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="ORGANIZATION_NOT_FOUND",
            message="Organization not found",
        )

    allowed_for_org = ORG_ALLOWED_ROLES.get(org.org_type, set())
    if payload.role not in allowed_for_org and not ctx.user.is_platform_admin:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_ROLE_FOR_ORG",
            message=f"Role {payload.role.value} is not valid for {org.org_type.value}",
        )

    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        if not payload.password:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PASSWORD_REQUIRED",
                message="Password is required when creating a new user account",
            )
        user = User(
            email=email,
            hashed_password=hash_password(payload.password),
            full_name=payload.full_name.strip(),
            phone=payload.phone,
        )
        db.add(user)
        db.flush()

    existing_membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.organization_id == org_id,
        )
    )
    if existing_membership is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="MEMBERSHIP_EXISTS",
            message="User already has a membership in this organization",
        )

    membership = OrganizationMembership(
        user_id=user.id,
        organization_id=org_id,
        role=payload.role,
        is_primary=payload.is_primary,
    )
    db.add(membership)
    db.flush()

    log_audit_event(
        db,
        action="MEMBERSHIP_ADDED",
        entity_type="organization_membership",
        entity_id=str(membership.id),
        actor_user_id=ctx.user.id,
        organization_id=org_id,
        details={"member_email": user.email, "role": payload.role.value},
    )
    db.commit()
    db.refresh(membership)

    return MembershipResponse(
        id=membership.id,
        user_id=user.id,
        organization_id=org_id,
        user_email=user.email,
        user_full_name=user.full_name,
        user_phone=user.phone,
        role=membership.role,
        is_active=membership.is_active,
        is_primary=membership.is_primary,
        created_at=membership.created_at,
    )


@router.patch(
    "/{org_id}/memberships/{membership_id}",
    response_model=MembershipResponse,
)
def update_membership(
    org_id: uuid.UUID,
    membership_id: uuid.UUID,
    payload: MembershipUpdate,
    ctx: AuthContext = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> MembershipResponse:
    _ensure_org_access(ctx, org_id)
    membership = db.scalar(
        select(OrganizationMembership)
        .options(
            joinedload(OrganizationMembership.user),
            joinedload(OrganizationMembership.organization),
        )
        .where(
            OrganizationMembership.id == membership_id,
            OrganizationMembership.organization_id == org_id,
        )
    )
    if membership is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="MEMBERSHIP_NOT_FOUND",
            message="Membership not found",
        )

    if payload.role is not None:
        allowed_for_org = ORG_ALLOWED_ROLES.get(
            membership.organization.org_type, set()
        )
        if payload.role not in allowed_for_org and not ctx.user.is_platform_admin:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_ROLE_FOR_ORG",
                message=f"Role {payload.role.value} is not valid for {membership.organization.org_type.value}",
            )
        membership.role = payload.role
    if payload.is_active is not None:
        membership.is_active = payload.is_active
    if payload.is_primary is not None:
        membership.is_primary = payload.is_primary

    log_audit_event(
        db,
        action="MEMBERSHIP_UPDATED",
        entity_type="organization_membership",
        entity_id=str(membership.id),
        actor_user_id=ctx.user.id,
        organization_id=org_id,
    )
    db.commit()
    db.refresh(membership)

    return MembershipResponse(
        id=membership.id,
        user_id=membership.user_id,
        organization_id=membership.organization_id,
        user_email=membership.user.email,
        user_full_name=membership.user.full_name,
        user_phone=membership.user.phone,
        role=membership.role,
        is_active=membership.is_active,
        is_primary=membership.is_primary,
        created_at=membership.created_at,
    )


@router.get("/service-areas/list", response_model=List[ServiceAreaResponse])
def list_service_areas(
    district: Optional[str] = Query(default=None),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> List[ServiceAreaResponse]:
    query = select(ServiceArea)
    if district:
        query = query.where(ServiceArea.district.ilike(f"%{district.strip()}%"))
    rows = db.scalars(query.order_by(ServiceArea.name.asc())).all()
    return [ServiceAreaResponse.model_validate(r) for r in rows]


@router.post(
    "/service-areas",
    response_model=ServiceAreaResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_service_area(
    payload: ServiceAreaCreate,
    ctx: AuthContext = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> ServiceAreaResponse:
    existing = db.scalar(
        select(ServiceArea).where(
            ServiceArea.name == payload.name.strip(),
            ServiceArea.district == payload.district.strip(),
        )
    )
    if existing:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="SERVICE_AREA_EXISTS",
            message="Service area already exists in this district",
        )
    area = ServiceArea(
        name=payload.name.strip(),
        district=payload.district.strip(),
        block_or_ward=payload.block_or_ward,
        pincode=payload.pincode,
        organization_id=ctx.organization_id,
    )
    db.add(area)
    db.commit()
    db.refresh(area)
    return ServiceAreaResponse.model_validate(area)
