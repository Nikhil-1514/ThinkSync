import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import {
  Activity,
  Building2,
  ClipboardCheck,
  FileUp,
  HeartHandshake,
  LayoutDashboard,
  Truck,
  Users,
} from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ProtectedRoute } from './components/auth/ProtectedRoute';
import { PortalLayout, type NavItem } from './components/layout/PortalLayout';
import { LoginPage } from './pages/LoginPage';
import { OrganizationPage } from './pages/shared/OrganizationPage';
import { ProfilePage } from './pages/shared/ProfilePage';
import {
  AshaDashboardShell,
  ClinicDashboardShell,
  ComingSoonModule,
  HospitalDashboardShell,
} from './pages/portals/PortalShells';
import { getPortalHomeRoute } from './theme/portalTheme';

const CLINIC_NAV: NavItem[] = [
  { to: '/clinic', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/clinic/patients', label: 'Patients', icon: Users, badge: 'Soon' },
  { to: '/clinic/diagnostics', label: 'Diagnostics', icon: FileUp, badge: 'Soon' },
  { to: '/clinic/referrals', label: 'Referrals', icon: Activity, badge: 'Soon' },
];

const HOSPITAL_NAV: NavItem[] = [
  { to: '/hospital', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/hospital/inbox', label: 'Referral Inbox', icon: ClipboardCheck, badge: 'Soon' },
  { to: '/hospital/asha', label: 'ASHA Allocation', icon: Users, badge: 'Soon' },
  { to: '/hospital/departments', label: 'Departments', icon: Building2, badge: 'Soon' },
];

const ASHA_NAV: NavItem[] = [
  { to: '/asha', label: 'My Tasks', icon: LayoutDashboard, end: true },
  { to: '/asha/assignments', label: 'Assignments', icon: Users, badge: 'Soon' },
  { to: '/asha/schemes', label: 'Gov Schemes', icon: HeartHandshake, badge: 'Soon' },
  { to: '/asha/transport', label: 'Transport', icon: Truck, badge: 'Soon' },
];

const RootRedirect: React.FC = () => {
  const { user, isLoading, isAuthenticated } = useAuth();
  if (isLoading) return null;
  if (!isAuthenticated || !user) return <Navigate to="/login" replace />;
  return <Navigate to={getPortalHomeRoute(user.active_membership?.organization_type)} replace />;
};

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<RootRedirect />} />

          {/* Clinic Portal */}
          <Route element={<ProtectedRoute allowedOrgTypes={['clinic']} />}>
            <Route path="/clinic" element={<PortalLayout navItems={CLINIC_NAV} />}>
              <Route index element={<ClinicDashboardShell />} />
              <Route
                path="patients"
                element={
                  <ComingSoonModule
                    title="Patient Management"
                    phase="Phase 2"
                    description="Patient registration, search, profile, and consent records will be implemented here."
                  />
                }
              />
              <Route
                path="diagnostics"
                element={
                  <ComingSoonModule
                    title="Diagnostic Intelligence"
                    phase="Phase 3"
                    description="Diagnostic report upload, OCR extraction, test standardization, and history comparison will be implemented here."
                  />
                }
              />
              <Route
                path="referrals"
                element={
                  <ComingSoonModule
                    title="Clinic Referrals"
                    phase="Phase 4"
                    description="Structured referral creation and status timeline tracking will be implemented here."
                  />
                }
              />
              <Route path="organization" element={<OrganizationPage />} />
              <Route path="profile" element={<ProfilePage />} />
            </Route>
          </Route>

          {/* Hospital Portal */}
          <Route element={<ProtectedRoute allowedOrgTypes={['hospital']} />}>
            <Route path="/hospital" element={<PortalLayout navItems={HOSPITAL_NAV} />}>
              <Route index element={<HospitalDashboardShell />} />
              <Route
                path="inbox"
                element={
                  <ComingSoonModule
                    title="Hospital Referral Inbox"
                    phase="Phase 4"
                    description="Incoming referral triage, clinical review, and approve/reject/more-info actions will be implemented here."
                  />
                }
              />
              <Route
                path="asha"
                element={
                  <ComingSoonModule
                    title="ASHA Worker Allocation"
                    phase="Phase 5"
                    description="Automated ASHA recommendations and manual worker assignment will be implemented here."
                  />
                }
              />
              <Route
                path="departments"
                element={
                  <ComingSoonModule
                    title="Hospital Departments"
                    phase="Phase 4"
                    description="Department and specialty management for hospital administrators will be implemented here."
                  />
                }
              />
              <Route path="organization" element={<OrganizationPage />} />
              <Route path="profile" element={<ProfilePage />} />
            </Route>
          </Route>

          {/* ASHA Worker Portal */}
          <Route element={<ProtectedRoute allowedOrgTypes={['community_health_org']} />}>
            <Route path="/asha" element={<PortalLayout navItems={ASHA_NAV} mobileFirst />}>
              <Route index element={<AshaDashboardShell />} />
              <Route
                path="assignments"
                element={
                  <ComingSoonModule
                    title="ASHA Assignments & Follow-ups"
                    phase="Phase 5"
                    description="Assigned patient list, contact status updates, and follow-up scheduling will be implemented here."
                  />
                }
              />
              <Route
                path="schemes"
                element={
                  <ComingSoonModule
                    title="Government Scheme Assistance"
                    phase="Phase 6"
                    description="Verified government scheme lookup, eligibility guidance, and document tracking will be implemented here."
                  />
                }
              />
              <Route
                path="transport"
                element={
                  <ComingSoonModule
                    title="Transportation Coordination"
                    phase="Phase 6"
                    description="Patient transport request and coordination tracking will be implemented here."
                  />
                }
              />
              <Route path="organization" element={<OrganizationPage />} />
              <Route path="profile" element={<ProfilePage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
