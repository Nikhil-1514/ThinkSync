from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict


class DirectoryDepartmentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hospital_id: uuid.UUID
    name: str
    specialty_code: Optional[str] = None
    description: Optional[str] = None
    is_active: bool


class DirectoryHospitalItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    facility_type: Optional[str] = None
    district: str
    mandal: Optional[str] = None
    town: Optional[str] = None
    state: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool
    departments: List[DirectoryDepartmentItem] = []


class DirectoryDoctorItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hospital_id: uuid.UUID
    hospital_name: Optional[str] = None
    department_id: Optional[uuid.UUID] = None
    department_name: Optional[str] = None
    full_name: str
    specialization: str
    district: str
    is_available: bool
    is_active: bool
    is_demo: bool


class DirectoryAshaItem(BaseModel):
    user_id: uuid.UUID
    full_name: str
    phone: Optional[str] = None
    worker_code: Optional[str] = None
    organization_name: str
    district: str
    mandal: Optional[str] = None
    village: Optional[str] = None
    service_area_name: Optional[str] = None
    is_available: bool
    active_assignments: int
    max_active_assignments: int
    is_eligible: bool


class DiagnosticCentreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    centre_code: str
    name: str
    centre_type: str
    district: str
    mandal: Optional[str] = None
    location: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool
    is_demo: bool
