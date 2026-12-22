import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import {
  Activity,
  Bell,
  Calendar,
  ClipboardCheck,
  FileSearch,
  FileUp,
  HeartHandshake,
  Inbox,
  LayoutDashboard,
  MapPinned,
  Truck,
  Users,
} from 'lucide-react';
import { AuthProvider } from './context/AuthContext';
import { ProtectedRoute } from './components/auth/ProtectedRoute';
import { PortalLayout, type NavItem } from './components/layout/PortalLayout';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { OrganizationPage } from './pages/shared/OrganizationPage';
import { ProfilePage } from './pages/shared/ProfilePage';
import { NotificationsPage } from './pages/shared/NotificationsPage';
import { ClinicDashboardPage } from './pages/clinic/ClinicDashboardPage';
import { PatientsPage } from './pages/clinic/PatientsPage';
import { PatientNewPage } from './pages/clinic/PatientNewPage';
import { PatientProfilePage } from './pages/clinic/PatientProfilePage';
import { DiagnosticRecordsPage } from './pages/clinic/DiagnosticRecordsPage';
import { ReferralsPage } from './pages/clinic/ReferralsPage';
import { ReferralNewPage } from './pages/clinic/ReferralNewPage';
import { ReferralDetailPage } from './pages/clinic/ReferralDetailPage';
import { ClinicDirectoryPage } from './pages/clinic/ClinicDirectoryPage';
import { HospitalDashboardPage } from './pages/hospital/HospitalDashboardPage';
import { HospitalReferralsPage } from './pages/hospital/HospitalReferralsPage';
import { HospitalReferralDetailPage } from './pages/hospital/HospitalReferralDetailPage';
import { HospitalAppointmentsPage } from './pages/hospital/HospitalAppointmentsPage';
import { HospitalAshaPage } from './pages/hospital/HospitalAshaPage';
import { HospitalPatientRecordsPage } from './pages/hospital/HospitalPatientRecordsPage';
import { AshaDashboardShell, ComingSoonModule } from './pages/portals/PortalShells';

const CLINIC_NAV: NavItem[] = [
  { to: '/clinic/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/clinic/patients', label: 'Patients', icon: Users },
  { to: '/clinic/diagnostics', label: 'Diagnostic Records', icon: FileUp },
  { to: '/clinic/referrals', label: 'Referrals', icon: Activity },
  { to: '/clinic/directory', label: 'AP Directory', icon: MapPinned },
  { to: '/clinic/notifications', label: 'Notifications', icon: Bell },
];

const HOSPITAL_NAV: NavItem[] = [
  { to: '/hospital/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/hospital/inbox', label: 'Referral Inbox', icon: Inbox },
  { to: '/hospital/referrals', label: 'All Referrals', icon: ClipboardCheck },
  { to: '/hospital/appointments', label: 'Appointments', icon: Calendar },
  { to: '/hospital/asha', label: 'ASHA Workers', icon: Users },
  { to: '/hospital/patient-records', label: 'Patient Records', icon: FileSearch },
  { to: '/hospital/notifications', label: 'Notifications', icon: Bell },
];

const ASHA_NAV: NavItem[] = [
  { to: '/asha/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/asha/assignments', label: 'Assignments', icon: Users, badge: 'Soon' },
  { to: '/asha/schemes', label: 'Gov Schemes', icon: HeartHandshake, badge: 'Soon' },
  { to: '/asha/transport', label: 'Transport', icon: Truck, badge: 'Soon' },
];

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />

          {/* Clinic Portal (Phase 2 & 2.5 Implemented) */}
          <Route element={<ProtectedRoute allowedOrgTypes={['clinic']} />}>
            <Route path="/clinic" element={<PortalLayout navItems={CLINIC_NAV} />}>
              <Route index element={<Navigate to="dashboard" replace />} />
              <Route path="dashboard" element={<ClinicDashboardPage />} />
              <Route path="patients" element={<PatientsPage />} />
              <Route path="patients/new" element={<PatientNewPage />} />
              <Route path="patients/:patientId" element={<PatientProfilePage />} />
              <Route
                path="patients/:patientId/records"
                element={<DiagnosticRecordsPage />}
              />
              <Route path="diagnostics" element={<DiagnosticRecordsPage />} />
              <Route path="referrals" element={<ReferralsPage />} />
              <Route path="referrals/new" element={<ReferralNewPage />} />
              <Route path="referrals/:referralId" element={<ReferralDetailPage />} />
              <Route path="directory" element={<ClinicDirectoryPage />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="organization" element={<OrganizationPage />} />
              <Route path="profile" element={<ProfilePage />} />
            </Route>
          </Route>

          {/* Hospital Portal (Phase 3 Implemented) */}
          <Route element={<ProtectedRoute allowedOrgTypes={['hospital']} />}>
            <Route path="/hospital" element={<PortalLayout navItems={HOSPITAL_NAV} />}>
              <Route index element={<Navigate to="dashboard" replace />} />
              <Route path="dashboard" element={<HospitalDashboardPage />} />
              <Route
                path="inbox"
                element={<HospitalReferralsPage inboxOnly />}
              />
              <Route
                path="referrals"
                element={<HospitalReferralsPage />}
              />
              <Route
                path="referrals/:referralId"
                element={<HospitalReferralDetailPage />}
              />
              <Route path="appointments" element={<HospitalAppointmentsPage />} />
              <Route path="asha" element={<HospitalAshaPage />} />
              <Route
                path="patient-records"
                element={<HospitalPatientRecordsPage />}
              />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="organization" element={<OrganizationPage />} />
              <Route path="profile" element={<ProfilePage />} />
            </Route>
          </Route>

          {/* ASHA Worker Portal (Phase 4) */}
          <Route element={<ProtectedRoute allowedOrgTypes={['community_health_org']} />}>
            <Route path="/asha" element={<PortalLayout navItems={ASHA_NAV} mobileFirst />}>
              <Route index element={<Navigate to="dashboard" replace />} />
              <Route path="dashboard" element={<AshaDashboardShell />} />
              <Route
                path="assignments"
                element={
                  <ComingSoonModule
                    title="ASHA Assignments & Follow-ups"
                    phase="Phase 4"
                    description="Assigned patient list, contact status updates, and follow-up scheduling will be implemented here."
                  />
                }
              />
              <Route
                path="schemes"
                element={
                  <ComingSoonModule
                    title="Government Scheme Assistance"
                    phase="Phase 5"
                    description="Verified government scheme lookup, eligibility guidance, and document tracking will be implemented here."
                  />
                }
              />
              <Route
                path="transport"
                element={
                  <ComingSoonModule
                    title="Transportation Coordination"
                    phase="Phase 5"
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
