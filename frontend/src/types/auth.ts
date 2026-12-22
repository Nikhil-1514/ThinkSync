export type OrganizationType = 'clinic' | 'hospital' | 'community_health_org';

export type UserRole =
  | 'clinic_admin'
  | 'clinic_doctor'
  | 'clinic_staff'
  | 'hospital_admin'
  | 'hospital_reviewer'
  | 'hospital_staff'
  | 'asha_worker'
  | 'platform_admin';

export interface MembershipSummary {
  id: string;
  organization_id: string;
  organization_name: string;
  organization_type: OrganizationType;
  role: UserRole;
  is_active: boolean;
  is_primary: boolean;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone?: string | null;
  is_active: boolean;
  is_platform_admin: boolean;
  created_at: string;
  active_membership?: MembershipSummary | null;
  memberships: MembershipSummary[];
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: UserProfile;
}

export interface Organization {
  id: string;
  name: string;
  org_type: OrganizationType;
  registration_code?: string | null;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  district: string;
  state?: string | null;
  working_hours?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface OrganizationMembership {
  id: string;
  user_id: string;
  organization_id: string;
  user_email: string;
  user_full_name: string;
  user_phone?: string | null;
  role: UserRole;
  is_active: boolean;
  is_primary: boolean;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
