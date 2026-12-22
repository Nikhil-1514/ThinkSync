import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Eye,
  FileQuestion,
  Inbox,
  Users,
  XCircle,
} from 'lucide-react';
import { hospitalApi } from '../../api/hospital';
import { extractApiError } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import type { HospitalDashboardData } from '../../types/hospital';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DashboardCard } from '../../components/ui/DashboardCard';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const HospitalDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [data, setData] = useState<HospitalDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await hospitalApi.getDashboard();
        setData(res);
      } catch (err) {
        setError(extractApiError(err, 'Failed to load hospital dashboard'));
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []);

  if (loading) return <LoadingState message="Loading hospital dashboard..." />;

  const statTiles = data
    ? [
        {
          title: 'Incoming Referrals',
          value: data.total_incoming_referrals,
          icon: Inbox,
          tone: 'indigo' as const,
          subtitle: 'Open referral inbox',
          to: '/hospital/inbox',
        },
        {
          title: 'Awaiting Review',
          value: data.awaiting_review,
          icon: Clock,
          tone: 'amber' as const,
          subtitle: 'Submitted referrals',
          to: '/hospital/referrals?status=submitted',
        },
        {
          title: 'Under Review',
          value: data.under_review,
          icon: Eye,
          tone: 'blue' as const,
          subtitle: 'Active clinical review',
          to: '/hospital/referrals?status=under_review',
        },
        {
          title: 'More Info Required',
          value: data.more_info_requested,
          icon: FileQuestion,
          tone: 'rose' as const,
          subtitle: 'Awaiting clinic response',
          to: '/hospital/referrals?status=more_info_requested',
        },
        {
          title: 'Approved Referrals',
          value: data.approved_referrals,
          icon: ClipboardCheck,
          tone: 'emerald' as const,
          subtitle: 'Ready for scheduling',
          to: '/hospital/referrals?status=approved',
        },
        {
          title: 'Upcoming Appointments',
          value: data.upcoming_appointments,
          icon: Calendar,
          tone: 'indigo' as const,
          subtitle: 'Manage appointments',
          to: '/hospital/appointments',
        },
        {
          title: 'Rejected Referrals',
          value: data.rejected_referrals,
          icon: XCircle,
          tone: 'rose' as const,
          subtitle: 'Declined by hospital',
          to: '/hospital/referrals?status=rejected',
        },
        {
          title: 'Pending ASHA Requests',
          value: data.pending_asha_requests,
          icon: Users,
          tone: 'amber' as const,
          subtitle: 'Awaiting worker allocation',
          to: '/hospital/asha',
        },
        {
          title: 'Assigned ASHA Workers',
          value: data.assigned_asha_count,
          icon: Users,
          tone: 'indigo' as const,
          subtitle: `${data.unacknowledged_asha_assignments} unacknowledged`,
          to: '/hospital/asha',
        },
        {
          title: 'Completed ASHA',
          value: data.completed_asha_assignments,
          icon: CheckCircle2,
          tone: 'emerald' as const,
          subtitle: 'Outreach completed',
          to: '/hospital/asha',
        },
        {
          title: 'Completed Referrals',
          value: data.completed_referrals,
          icon: CheckCircle2,
          tone: 'emerald' as const,
          subtitle: 'Attendance confirmed',
          to: '/hospital/referrals?status=completed',
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Welcome, {user?.full_name}
          </h1>
          <p className="text-sm text-slate-500">
            {user?.active_membership?.organization_name} — Referral triage, appointments, and ASHA coordination.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => navigate('/hospital/inbox')}>
            <Inbox className="h-4 w-4" />
            <span>Open Referral Inbox</span>
          </Button>
          <Button variant="secondary" onClick={() => navigate('/hospital/appointments')}>
            <Calendar className="h-4 w-4" />
            <span>Appointments</span>
          </Button>
          <Button onClick={() => navigate('/hospital/asha')}>
            <Users className="h-4 w-4" />
            <span>ASHA Directory</span>
          </Button>
        </div>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      {data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {statTiles.map((tile) => (
              <button
                key={tile.title}
                type="button"
                onClick={() => navigate(tile.to)}
                className="text-left transition-transform hover:-translate-y-0.5 focus:outline-none"
              >
                <DashboardCard
                  title={tile.title}
                  value={tile.value}
                  icon={tile.icon}
                  tone={tile.tone}
                  subtitle={tile.subtitle}
                />
              </button>
            ))}
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Recent Referrals */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold text-slate-900">
                  Recent Incoming Referrals
                </h2>
                <Link
                  to="/hospital/inbox"
                  className="text-xs font-semibold text-teal-700 hover:underline"
                >
                  Open Inbox
                </Link>
              </div>
              {data.recent_referrals.length === 0 ? (
                <div className="mt-4">
                  <EmptyState
                    title="No incoming referrals"
                    description="Submitted clinic referrals addressed to your hospital will appear here."
                  />
                </div>
              ) : (
                <div className="mt-4 divide-y divide-slate-100">
                  {data.recent_referrals.map((r) => (
                    <div
                      key={r.id}
                      onClick={() => navigate(`/hospital/referrals/${r.id}`)}
                      className="flex cursor-pointer items-center justify-between gap-3 py-3 px-2 rounded-lg hover:bg-slate-50"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-900">
                          <span className="font-mono text-xs text-indigo-700 mr-1.5">
                            {r.referral_code}
                          </span>
                          {r.patient_name}
                        </p>
                        <p className="truncate text-xs text-slate-500">
                          {r.referring_clinic_name} • {r.requested_department_name}
                        </p>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <StatusBadge status={r.urgency} />
                        <StatusBadge status={r.status} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Upcoming Appointments */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold text-slate-900">
                  Upcoming Appointments
                </h2>
                <Link
                  to="/hospital/appointments"
                  className="text-xs font-semibold text-teal-700 hover:underline"
                >
                  View All
                </Link>
              </div>
              {data.upcoming_appointment_items.length === 0 ? (
                <div className="mt-4">
                  <EmptyState
                    icon={Clock}
                    title="No upcoming appointments"
                    description="Approve a referral and schedule an appointment to see it here."
                  />
                </div>
              ) : (
                <div className="mt-4 divide-y divide-slate-100">
                  {data.upcoming_appointment_items.map((a) => (
                    <div
                      key={a.id}
                      onClick={() => navigate(`/hospital/referrals/${a.referral_id}`)}
                      className="flex cursor-pointer items-center justify-between gap-3 py-3 px-2 rounded-lg hover:bg-slate-50"
                    >
                      <div>
                        <p className="text-sm font-semibold text-slate-900">
                          {a.patient_name ?? 'Patient'}{' '}
                          <span className="font-mono text-xs text-indigo-700">
                            ({a.referral_code})
                          </span>
                        </p>
                        <p className="text-xs text-slate-500">
                          {a.department_name} • {a.appointment_date} at{' '}
                          {a.appointment_time.slice(0, 5)}
                        </p>
                      </div>
                      <StatusBadge status={a.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Recent Hospital Activity */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-indigo-600" />
              <h2 className="text-base font-bold text-slate-900">
                Recent Hospital Activity
              </h2>
            </div>
            {data.recent_activity.length === 0 ? (
              <p className="mt-3 text-sm text-slate-500">No hospital activity recorded yet.</p>
            ) : (
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {data.recent_activity.map((act) => {
                  const isRef = act.entity_type === 'referral' && Boolean(act.entity_id);
                  return (
                    <button
                      key={act.id}
                      type="button"
                      disabled={!isRef}
                      onClick={() => {
                        if (isRef) navigate(`/hospital/referrals/${act.entity_id}`);
                      }}
                      className={`rounded-xl border border-slate-100 bg-slate-50/70 px-3.5 py-2.5 text-left text-xs ${
                        isRef ? 'hover:border-indigo-200 hover:bg-indigo-50/40 cursor-pointer' : 'cursor-default'
                      }`}
                    >
                      <p className="font-semibold text-slate-800">
                        {act.action.replace(/_/g, ' ')}
                      </p>
                      <p className="mt-0.5 text-slate-500">
                        {act.actor_name ?? 'System'} •{' '}
                        {new Date(act.created_at).toLocaleString()}
                      </p>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
