import React from 'react';
import { Activity, Building2, ClipboardList, Clock, FileText, HeartHandshake, Users } from 'lucide-react';
import { DashboardCard } from '../../components/ui/DashboardCard';
import { EmptyState } from '../../components/ui/EmptyState';

export const ComingSoonModule: React.FC<{ title: string; phase: string; description: string }> = ({
  title,
  phase,
  description,
}) => (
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

export const ClinicDashboardShell: React.FC = () => (
  <div className="space-y-6">
    <div>
      <h1 className="text-xl font-bold text-slate-900">Clinic Portal</h1>
      <p className="text-sm text-slate-500">
        Patient registration, diagnostic standardization, and structured hospital referrals.
      </p>
    </div>
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <DashboardCard title="Registered Patients" value="—" icon={Users} tone="blue" subtitle="Coming in Phase 2" />
      <DashboardCard title="Diagnostic Reports" value="—" icon={FileText} tone="blue" subtitle="Coming in Phase 3" />
      <DashboardCard title="Active Referrals" value="—" icon={ClipboardList} tone="amber" subtitle="Coming in Phase 4" />
      <DashboardCard title="Completed" value="—" icon={Activity} tone="emerald" subtitle="Coming in Phase 4" />
    </div>
    <EmptyState
      title="Clinic Portal Foundation Ready (Phase 1)"
      description="Authentication, organization isolation, Organization & Membership management, and My Profile are active. Patient Management (Phase 2) and Diagnostic Intelligence (Phase 3) are pending."
    />
  </div>
);

export const HospitalDashboardShell: React.FC = () => (
  <div className="space-y-6">
    <div>
      <h1 className="text-xl font-bold text-slate-900">Hospital Referral Portal</h1>
      <p className="text-sm text-slate-500">
        Incoming referral triage, clinical review, and ASHA worker allocation.
      </p>
    </div>
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <DashboardCard title="Incoming Referrals" value="—" icon={ClipboardList} tone="indigo" subtitle="Coming in Phase 4" />
      <DashboardCard title="Pending Review" value="—" icon={FileText} tone="amber" subtitle="Coming in Phase 4" />
      <DashboardCard title="Awaiting ASHA" value="—" icon={Users} tone="indigo" subtitle="Coming in Phase 5" />
      <DashboardCard title="Departments" value="—" icon={Building2} tone="slate" subtitle="Coming in Phase 4" />
    </div>
    <EmptyState
      title="Hospital Portal Foundation Ready (Phase 1)"
      description="Hospital authentication and role isolation are active. Use Organization and My Profile in the sidebar to test Phase 1 features. Referral Inbox and ASHA Allocation will be built in Phases 4–5."
    />
  </div>
);

export const AshaDashboardShell: React.FC = () => (
  <div className="space-y-5">
    <div>
      <h1 className="text-xl font-bold text-slate-900">ASHA Worker Portal</h1>
      <p className="text-sm text-slate-500">
        Mobile-first outreach for assigned patients, scheme assistance, and transport coordination.
      </p>
    </div>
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
