from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.deps import AuthContext, get_auth_context
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.enums import OrganizationType
from app.models.organization import (
    AshaProfile,
    Department,
    HospitalDoctor,
    Organization,
    ServiceArea,
    User,
)
from app.models.patient import DiagnosticCentre
from app.models.referral import AshaAssignment
from app.schemas.directory import (
    DiagnosticCentreResponse,
    DirectoryAshaItem,
    DirectoryDepartmentItem,
    DirectoryDoctorItem,
    DirectoryHospitalItem,
)

router = APIRouter(prefix="/directory", tags=["Healthcare Directory"])


@router.get("/hospitals", response_model=List[DirectoryHospitalItem])
def list_directory_hospitals(
    district: Optional[str] = Query(default=None),
    facility_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    _ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> List[DirectoryHospitalItem]:
    query = (
        select(Organization)
        .options(joinedload(Organization.departments))
        .where(
            Organization.org_type == OrganizationType.HOSPITAL,
            Organization.is_active.is_(True),
        )
    )
    if district and district.strip():
        query = query.where(Organization.district.ilike(f"%{district.strip()}%"))
    if facility_type and facility_type.strip():
        query = query.where(
            Organization.facility_type.ilike(f"%{facility_type.strip()}%")
        )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Organization.name.ilike(term),
                Organization.district.ilike(term),
                Organization.mandal.ilike(term),
                Organization.town.ilike(term),
            )
        )

    hospitals = db.scalars(query.order_by(Organization.name.asc())).unique().all()
    return [
        DirectoryHospitalItem(
            id=h.id,
            name=h.name,
            facility_type=h.facility_type,
            district=h.district,
            mandal=h.mandal,
            town=h.town,
            state=h.state,
            address=h.address,
            phone=h.phone,
            is_active=h.is_active,
            departments=[
                DirectoryDepartmentItem.model_validate(d)
                for d in h.departments
                if d.is_active
            ],
        )
        for h in hospitals
    ]


@router.get(
    "/hospitals/{hospital_id}/departments",
    response_model=List[DirectoryDepartmentItem],
)
def list_hospital_departments(
    hospital_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> List[DirectoryDepartmentItem]:
    depts = db.scalars(
        select(Department)
        .where(
            Department.hospital_id == hospital_id,
            Department.is_active.is_(True),
        )
        .order_by(Department.name.asc())
    ).all()
    return [DirectoryDepartmentItem.model_validate(d) for d in depts]


@router.get("/doctors", response_model=List[DirectoryDoctorItem])
def list_directory_doctors(
    hospital_id: Optional[uuid.UUID] = Query(default=None),
    department_id: Optional[uuid.UUID] = Query(default=None),
    district: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    _ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> List[DirectoryDoctorItem]:
    query = (
        select(HospitalDoctor, Organization, Department)
        .join(Organization, HospitalDoctor.hospital_id == Organization.id)
        .outerjoin(Department, HospitalDoctor.department_id == Department.id)
        .where(HospitalDoctor.is_active.is_(True), Organization.is_active.is_(True))
    )
    if hospital_id is not None:
        query = query.where(HospitalDoctor.hospital_id == hospital_id)
    if department_id is not None:
        query = query.where(HospitalDoctor.department_id == department_id)
    if district and district.strip():
        query = query.where(HospitalDoctor.district.ilike(f"%{district.strip()}%"))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                HospitalDoctor.full_name.ilike(term),
                HospitalDoctor.specialization.ilike(term),
            )
        )

    rows = db.execute(query.order_by(HospitalDoctor.full_name.asc())).all()
    return [
        DirectoryDoctorItem(
            id=doc.id,
            hospital_id=doc.hospital_id,
            hospital_name=hosp.name,
            department_id=doc.department_id,
            department_name=dept.name if dept else None,
            full_name=doc.full_name,
            specialization=doc.specialization,
            district=doc.district,
            is_available=doc.is_available,
            is_active=doc.is_active,
            is_demo=doc.is_demo,
        )
        for doc, hosp, dept in rows
    ]


@router.get("/asha-workers", response_model=List[DirectoryAshaItem])
def list_directory_asha_workers(
    district: Optional[str] = Query(default=None),
    mandal: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    _ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> List[DirectoryAshaItem]:
    query = (
        select(AshaProfile, User, Organization, ServiceArea)
        .join(User, AshaProfile.user_id == User.id)
        .join(Organization, AshaProfile.organization_id == Organization.id)
        .outerjoin(ServiceArea, AshaProfile.service_area_id == ServiceArea.id)
        .where(User.is_active.is_(True), Organization.is_active.is_(True))
    )
    if district and district.strip():
        term = f"%{district.strip()}%"
        query = query.where(
            or_(ServiceArea.district.ilike(term), Organization.district.ilike(term))
        )
    if mandal and mandal.strip():
        query = query.where(ServiceArea.mandal.ilike(f"%{mandal.strip()}%"))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                User.full_name.ilike(term),
                ServiceArea.name.ilike(term),
                ServiceArea.village.ilike(term),
            )
        )

    rows = db.execute(query.order_by(User.full_name.asc())).all()
    items: List[DirectoryAshaItem] = []
    for profile, user, org, area in rows:
        active_count = (
            db.scalar(
                select(func.count(AshaAssignment.id)).where(
                    AshaAssignment.asha_user_id == user.id,
                    AshaAssignment.is_active.is_(True),
                )
            )
            or 0
        )
        items.append(
            DirectoryAshaItem(
                user_id=user.id,
                full_name=user.full_name,
                phone=user.phone,
                worker_code=profile.worker_code,
                organization_name=org.name,
                district=area.district if area else org.district,
                mandal=area.mandal if area else None,
                village=area.village if area else None,
                service_area_name=area.name if area else None,
                is_available=profile.is_available,
                active_assignments=active_count,
                max_active_assignments=profile.max_active_assignments,
                is_eligible=profile.is_available
                and active_count < profile.max_active_assignments,
            )
        )
    return items


@router.get("/diagnostic-centres", response_model=List[DiagnosticCentreResponse])
def list_diagnostic_centres(
    district: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    active_only: bool = Query(default=True),
    _ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> List[DiagnosticCentreResponse]:
    query = select(DiagnosticCentre)
    if active_only:
        query = query.where(DiagnosticCentre.is_active.is_(True))
    if district and district.strip():
        query = query.where(DiagnosticCentre.district.ilike(f"%{district.strip()}%"))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                DiagnosticCentre.name.ilike(term),
                DiagnosticCentre.district.ilike(term),
                DiagnosticCentre.mandal.ilike(term),
                DiagnosticCentre.location.ilike(term),
            )
        )
    rows = db.scalars(query.order_by(DiagnosticCentre.district.asc(), DiagnosticCentre.name.asc())).all()
    return [DiagnosticCentreResponse.model_validate(r) for r in rows]


@router.get("/diagnostic-centres/{centre_id}", response_model=DiagnosticCentreResponse)
def get_diagnostic_centre(
    centre_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> DiagnosticCentreResponse:
    centre = db.get(DiagnosticCentre, centre_id)
    if centre is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="DIAGNOSTIC_CENTRE_NOT_FOUND",
            message="Diagnostic centre not found",
        )
    return DiagnosticCentreResponse.model_validate(centre)
