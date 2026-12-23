import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Bell,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Clock,
  PhoneCall,
  RefreshCw,
  Users,
} from 'lucide-react';
import { ashaApi } from '../../api/asha';
import { extractApiError } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import type { AshaDashboardData } from '../../types/asha';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DashboardCard } from '../../components/ui/DashboardCard';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const AshaDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState<AshaDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await ashaApi.getDashboard();
      setData(res);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load ASHA dashboard'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState message="Loading ASHA worker dashboard..." />;

  const metrics = data?.metrics;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Welcome, {user?.full_name}
          </h1>
          <p className="text-sm text-slate-500">
            {user?.active_membership?.organization_name} — Community outreach, patient contact, and appointment coordination.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => void load()}>
            <RefreshCw className="h-4 w-4" />
            <span>Refresh</span>
          </Button>
          <Button onClick={() => navigate('/asha/assignments')}>
            <ClipboardList className="h-4 w-4" />
            <span>My Assignments</span>
          </Button>
        </div>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      {metrics && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Link to="/asha/assignments?filter=new" className="block">
            <DashboardCard
              title="New Assignments"
              value={metrics.new_assignments}
              icon={Clock}
              tone="amber"
              subtitle="Requires acknowledgement"
            />
          </Link>
          <Link to="/asha/assignments?filter=active" className="block">
            <DashboardCard
              title="Active Tasks"
              value={metrics.active_assignments}
              icon={Users}
              tone="emerald"
              subtitle="Accepted / in progress"
            />
          </Link>
          <Link to="/asha/assignments?filter=active" className="block">
            <DashboardCard
              title="Contact Pending"
              value={metrics.patient_contact_pending}
              icon={PhoneCall}
              tone="blue"
              subtitle="Awaiting first call"
            />
          </Link>
          <Link to="/asha/assignments?filter=followup" className="block">
            <DashboardCard
              title="Follow-ups Required"
              value={metrics.followups_required}
              icon={Bell}
              tone="rose"
              subtitle="Needs follow-up"
            />
          </Link>
          <Link to="/asha/assignments?filter=completed" className="block">
            <DashboardCard
              title="Completed"
              value={metrics.completed_assignments}
              icon={CheckCircle2}
              tone="emerald"
              subtitle="Outreach completed"
            />
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">
              Recent Assignments
            </h2>
            <Link
              to="/asha/assignments"
              className="text-xs font-semibold text-teal-700 hover:underline"
            >
              View all assignments →
            </Link>
          </div>

          {!data || data.recent_assignments.length === 0 ? (
            <EmptyState
              title="No assignments yet"
              description="Hospital-assigned community coordination tasks will appear here."
            />
          ) : (
            <div className="space-y-3">
              {data.recent_assignments.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => navigate(`/asha/assignments/${item.id}`)}
                  className="w-full rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-xs transition hover:border-teal-300"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-slate-900">
                        {item.patient_name}{' '}
                        <span className="font-mono text-xs text-slate-500">
                          ({item.patient_code})
                        </span>
                      </p>
                      <p className="text-xs text-slate-600">
                        {item.hospital_name} · {item.requested_department_name}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={item.priority.toLowerCase()} />
                      <StatusBadge status={item.assignment_status} />
                    </div>
                  </div>
                  {item.assistance_categories.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {item.assistance_categories.map((cat) => (
                        <span
                          key={cat}
                          className="rounded-full bg-teal-50 px-2 py-0.5 text-[11px] font-medium text-teal-800"
                        >
                          {cat}
                        </span>
                      ))}
                    </div>
                  )}
                  {(item.service_district || item.service_village) && (
                    <p className="mt-2 text-xs text-slate-500">
                      Location: {[item.service_district, item.service_mandal, item.service_village].filter(Boolean).join(' · ')}
                    </p>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">
                Upcoming Hospital Visits
              </h2>
              <Calendar className="h-4 w-4 text-teal-600" />
            </div>
            {!data || data.upcoming_appointments.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">
                No upcoming scheduled appointments for your active assignments.
              </p>
            ) : (
              <div className="mt-3 space-y-2.5">
                {data.upcoming_appointments.map((appt) => (
                  <div
                    key={appt.id}
                    className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs"
                  >
                    <p className="font-semibold text-slate-900">
                      {appt.department_name}
                    </p>
                    <p className="text-slate-600">
                      {appt.appointment_date} at {appt.appointment_time.slice(0, 5)}
                    </p>
                    {appt.assigned_doctor_name && (
                      <p className="text-slate-500">Dr. {appt.assigned_doctor_name}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">
                Notifications
              </h2>
              <span className="rounded-full bg-teal-50 px-2 py-0.5 text-xs font-semibold text-teal-700">
                {data?.unread_notifications ?? 0} unread
              </span>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Stay updated on new hospital assignments, reschedules, and cancellations.
            </p>
            <Button
              variant="outline"
              className="mt-3 w-full"
              onClick={() => navigate('/asha/notifications')}
            >
              <Bell className="h-4 w-4" />
              <span>Open Notifications</span>
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};
