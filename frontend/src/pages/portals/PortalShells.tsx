import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  Building2,
  ClipboardList,
  Clock,
  FileText,
  HeartHandshake,
  LogOut,
  Users,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { DashboardCard } from '../../components/ui/DashboardCard';
import { EmptyState } from '../../components/ui/EmptyState';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const ComingSoonModule: React.FC<{
  title: string;
  phase: string;
  description: string;
}> = ({ title, phase, description }) => (
  <div className="space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div>
        <h1 className="text-xl font-bold text-slate-900">{title}</h1>
        <p className="text-sm text-slate-500">Scheduled for {phase}</p>
      </div>
      <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800">
        <Clock className="h-3.5 w-3.5" />
        Coming in {phase}
      </span>
    </div>
    <EmptyState
      icon={Clock}
      title={`${title} is not implemented yet`}
      description={`${description} In Phase 1, you can inspect Organization, My Profile, and role-based portal navigation.`}
    />
  </div>
);

const PortalWelcomeBanner: React.FC<{
  stakeholderTitle: string;
  subtitle: string;
}> = ({ stakeholderTitle, subtitle }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-teal-700">
            MediBridge • {stakeholderTitle}
          </span>
          {user?.active_membership && (
            <StatusBadge status={user.active_membership.role} variant="info" />
          )}
        </div>
        <h1 className="mt-1 text-xl font-bold text-slate-900">
          Welcome, {user?.full_name}
        </h1>
        <p className="mt-0.5 text-sm text-slate-500">
          {user?.active_membership?.organization_name} — {subtitle}
        </p>
      </div>

      <div className="flex items-center gap-3">
        <div className="hidden sm:block text-right text-xs text-slate-500">
          <p className="font-medium text-slate-700">{user?.email}</p>
          <p>Authenticated Session</p>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <LogOut className="h-3.5 w-3.5" />
          <span>Logout</span>
        </button>
      </div>
    </div>
  );
};

export const ClinicDashboardShell: React.FC = () => (
  <div className="space-y-6">
    <PortalWelcomeBanner
      stakeholderTitle="General Clinic Portal"
      subtitle="Patient registration, diagnostic standardization, and hospital referrals."
    />
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <DashboardCard title="Registered Patients" value="—" icon={Users} tone="blue" subtitle="Coming in Phase 2" />
      <DashboardCard title="Diagnostic Reports" value="—" icon={FileText} tone="blue" subtitle="Coming in Phase 3" />
      <DashboardCard title="Active Referrals" value="—" icon={ClipboardList} tone="amber" subtitle="Coming in Phase 4" />
      <DashboardCard title="Completed" value="—" icon={Activity} tone="emerald" subtitle="Coming in Phase 4" />
    </div>
    <EmptyState
      title="Clinic Portal Foundation Ready (Phase 1)"
      description="Authentication, organization isolation, Organization & Membership management, and My Profile are active. Clinical modules will be built in Phases 2–4."
    />
  </div>
);

export const HospitalDashboardShell: React.FC = () => (
  <div className="space-y-6">
    <PortalWelcomeBanner
      stakeholderTitle="Hospital Portal"
      subtitle="Incoming referral triage, clinical review, and ASHA worker allocation."
    />
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <DashboardCard title="Incoming Referrals" value="—" icon={ClipboardList} tone="indigo" subtitle="Coming in Phase 4" />
      <DashboardCard title="Pending Review" value="—" icon={FileText} tone="amber" subtitle="Coming in Phase 4" />
      <DashboardCard title="Awaiting ASHA" value="—" icon={Users} tone="indigo" subtitle="Coming in Phase 5" />
      <DashboardCard title="Departments" value="—" icon={Building2} tone="slate" subtitle="Coming in Phase 4" />
    </div>
    <EmptyState
      title="Hospital Portal Foundation Ready (Phase 1)"
      description="Hospital authentication and role isolation are active. Use Organization and My Profile in the sidebar to inspect Phase 1 features. Referral Inbox and ASHA Allocation will be built in Phases 4–5."
    />
  </div>
);

export const AshaDashboardShell: React.FC = () => (
  <div className="space-y-5">
    <PortalWelcomeBanner
      stakeholderTitle="ASHA Worker Portal"
      subtitle="Mobile-first outreach for assigned patients, scheme assistance, and visits."
    />
    <div className="grid gap-3 grid-cols-2">
      <DashboardCard title="Assigned Patients" value="—" icon={Users} tone="emerald" subtitle="Coming in Phase 5" />
      <DashboardCard title="Pending Contacts" value="—" icon={HeartHandshake} tone="amber" subtitle="Coming in Phase 5" />
    </div>
    <EmptyState
      title="ASHA Portal Foundation Ready (Phase 1)"
      description="Mobile-first ASHA workspace is ready. Assignments, follow-ups, government schemes, and transport coordination will be built in Phases 5–6."
    />
  </div>
);
