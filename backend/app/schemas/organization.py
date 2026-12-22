from datetime import datetime
from typing import Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import OrganizationType, UserRole


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    org_type: OrganizationType
    registration_code: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=30)
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    district: str = Field(min_length=2, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=30)
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    district: Optional[str] = Field(default=None, min_length=2, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    working_hours: Optional[str] = Field(default=None, max_length=200)
    is_active: Optional[bool] = None


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    org_type: OrganizationType
    registration_code: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    district: str
    state: Optional[str] = None
    working_hours: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class MembershipCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=30)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    role: UserRole
    is_primary: bool = True


class MembershipUpdate(BaseModel):
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    is_primary: Optional[bool] = None


class MembershipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    organization_id: uuid.UUID
    user_email: str
    user_full_name: str
    user_phone: Optional[str] = None
    role: UserRole
    is_active: bool
    is_primary: bool
    created_at: datetime


class ServiceAreaCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    district: str = Field(min_length=2, max_length=120)
    block_or_ward: Optional[str] = Field(default=None, max_length=120)
    pincode: Optional[str] = Field(default=None, max_length=20)


class ServiceAreaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    district: str
    block_or_ward: Optional[str] = None
    pincode: Optional[str] = None
    organization_id: Optional[uuid.UUID] = None
    created_at: datetime
