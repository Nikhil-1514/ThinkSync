import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Clock,
  FileText,
  FlaskConical,
  PlusCircle,
  Send,
  UserPlus,
  Users,
} from 'lucide-react';
import { clinicApi } from '../../api/clinic';
import { directoryApi } from '../../api/directory';
import { extractApiError } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import type { ClinicDashboardData } from '../../types/clinic';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DashboardCard } from '../../components/ui/DashboardCard';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const ClinicDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [data, setData] = useState<ClinicDashboardData | null>(null);
  const [dirSummary, setDirSummary] = useState<{
    hospitals: number;
    centres: number;
    districts: string[];
  }>({ hospitals: 0, centres: 0, districts: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [res, hosps, centres] = await Promise.all([
          clinicApi.getDashboard(),
          directoryApi.listHospitals(),
          directoryApi.listDiagnosticCentres(),
        ]);
        setData(res);
        const districtSet = new Set(hosps.map((h) => h.district));
        setDirSummary({
          hospitals: hosps.length,
          centres: centres.length,
          districts: Array.from(districtSet).sort(),
        });
      } catch (err) {
        setError(extractApiError(err, 'Failed to load clinic dashboard'));
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []);

  if (loading) return <LoadingState message="Loading clinic dashboard..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Welcome, {user?.full_name}
          </h1>
          <p className="text-sm text-slate-500">
            {user?.active_membership?.organization_name} — Overview of clinic patients, diagnostics, and referrals.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => navigate('/clinic/patients/new')}>
            <UserPlus className="h-4 w-4" />
            <span>Register Patient</span>
          </Button>
          <Button variant="secondary" onClick={() => navigate('/clinic/diagnostics')}>
            <FlaskConical className="h-4 w-4" />
            <span>Add Diagnostic Record</span>
          </Button>
          <Button onClick={() => navigate('/clinic/referrals/new')}>
            <Send className="h-4 w-4" />
            <span>Create Referral</span>
          </Button>
        </div>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      {data && data.more_info_requested_count > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0" />
            <span>
              <strong>{data.more_info_requested_count}</strong>{' '}
              {data.more_info_requested_count === 1 ? 'referral requires' : 'referrals require'} additional information from your clinic.
            </span>
          </div>
          <Link
            to="/clinic/referrals"
            className="text-xs font-semibold text-amber-900 underline"
          >
            Review Referrals
          </Link>
        </div>
      )}

      {data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <DashboardCard
              title="Registered Patients"
              value={data.total_patients}
              icon={Users}
              tone="blue"
              subtitle={`${data.patients_this_month} registered this month`}
            />
            <DashboardCard
              title="Active Referrals"
              value={data.active_referrals}
              icon={Activity}
              tone="emerald"
              subtitle={`${data.awaiting_hospital_response} pending hospital response`}
            />
            <DashboardCard
              title="Completed Referrals"
              value={data.completed_referrals}
              icon={Clock}
              tone="indigo"
              subtitle={
                data.avg_processing_hours !== null &&
                data.avg_processing_hours !== undefined
                  ? `Avg processing: ${data.avg_processing_hours} hrs`
                  : 'Avg time: awaiting completions'
              }
            />
            <DashboardCard
              title="Diagnostic Records"
              value={data.total_diagnostic_reports + data.total_diagnostic_tests}
              icon={FileText}
              tone="blue"
              subtitle={`${data.total_diagnostic_reports} reports • ${data.total_diagnostic_tests} tests`}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Recently Registered Patients */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold text-slate-900">
                  Recently Registered Patients
                </h2>
                <Link
                  to="/clinic/patients"
                  className="text-xs font-semibold text-teal-700 hover:underline"
                >
                  View All
                </Link>
              </div>
              {data.recent_patients.length === 0 ? (
                <div className="mt-4">
                  <EmptyState
                    title="No patients yet"
                    description="Register your first patient to start managing diagnostic records."
                    action={
                      <Button onClick={() => navigate('/clinic/patients/new')}>
                        <PlusCircle className="h-4 w-4" />
                        <span>Register Patient</span>
                      </Button>
                    }
                  />
                </div>
              ) : (
                <div className="mt-4 divide-y divide-slate-100">
                  {data.recent_patients.map((p) => (
                    <div
                      key={p.id}
                      onClick={() => navigate(`/clinic/patients/${p.id}`)}
                      className="flex cursor-pointer items-center justify-between py-3 px-2 rounded-lg hover:bg-slate-50"
                    >
                      <div>
                        <p className="text-sm font-semibold text-slate-900">
                          {p.full_name}
                        </p>
                        <p className="text-xs text-slate-500">
                          <span className="font-mono text-sky-700">{p.patient_code}</span> •{' '}
                          {p.district}
                        </p>
                      </div>
                      <span className="text-xs text-slate-400">
                        {new Date(p.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Recently Submitted Referrals */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold text-slate-900">
                  Recently Submitted Referrals
                </h2>
                <Link
                  to="/clinic/referrals"
                  className="text-xs font-semibold text-teal-700 hover:underline"
                >
                  View All
                </Link>
              </div>
              {data.recent_referrals.length === 0 ? (
                <div className="mt-4">
                  <EmptyState
                    title="No referrals yet"
                    description="Create a referral to send patient diagnostic data to a registered hospital."
                    action={
                      <Button onClick={() => navigate('/clinic/referrals/new')}>
                        <Send className="h-4 w-4" />
                        <span>Create Referral</span>
                      </Button>
                    }
                  />
                </div>
              ) : (
                <div className="mt-4 divide-y divide-slate-100">
                  {data.recent_referrals.map((r) => (
                    <div
                      key={r.id}
                      onClick={() => navigate(`/clinic/referrals/${r.id}`)}
                      className="flex cursor-pointer items-center justify-between gap-3 py-3 px-2 rounded-lg hover:bg-slate-50"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-900">
                          <span className="font-mono text-xs text-sky-700 mr-1.5">
                            {r.referral_code}
                          </span>
                          {r.patient_name}
                        </p>
                        <p className="truncate text-xs text-slate-500">
                          {r.receiving_hospital_name} • {r.requested_department_name}
                        </p>
                      </div>
                      <StatusBadge status={r.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
          {/* Andhra Pradesh Healthcare Directory Summary */}
          <div className="rounded-2xl border border-teal-200 bg-teal-50/40 p-6 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Andhra Pradesh Healthcare Directory
                </h2>
                <p className="text-xs text-slate-600">
                  {dirSummary.hospitals} registered hospitals • {dirSummary.centres} diagnostic centres across {dirSummary.districts.length} districts
                </p>
              </div>
              <Link
                to="/clinic/directory"
                className="rounded-lg bg-teal-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-700"
              >
                Browse Full Directory
              </Link>
            </div>
            {dirSummary.districts.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {dirSummary.districts.slice(0, 12).map((dist) => (
                  <Link
                    key={dist}
                    to="/clinic/directory"
                    className="rounded-md border border-teal-200 bg-white px-2.5 py-1 text-xs font-medium text-teal-800 hover:bg-teal-50"
                  >
                    {dist}
                  </Link>
                ))}
              </div>
            )}
          </div>

          {/* Recent Diagnostic Records & Clinic Activity */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold text-slate-900">
                  Recent Diagnostic Records
                </h2>
                <Link
                  to="/clinic/diagnostics"
                  className="text-xs font-semibold text-teal-700 hover:underline"
                >
                  Open Diagnostics
                </Link>
              </div>
              {data.recent_diagnostic_tests.length === 0 ? (
                <p className="mt-3 text-sm text-slate-500">
                  No diagnostic test results recorded yet.
                </p>
              ) : (
                <div className="mt-4 divide-y divide-slate-100">
                  {data.recent_diagnostic_tests.map((t) => (
                    <div
                      key={t.id}
                      onClick={() => navigate(`/clinic/patients/${t.patient_id}/records`)}
                      className="flex cursor-pointer items-center justify-between gap-3 py-2.5 px-2 rounded-lg hover:bg-slate-50 text-sm"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-semibold text-slate-900">
                          {t.standardized_name}
                        </p>
                        <p className="truncate text-xs text-slate-500">
                          {t.diagnostic_centre ?? 'Clinic Entry'}
                          {t.test_date ? ` • ${t.test_date}` : ''}
                        </p>
                      </div>
                      <span className="font-semibold text-teal-700 shrink-0">
                        {t.result_value} {t.unit ?? ''}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <h2 className="text-base font-bold text-slate-900">Recent Clinic Activity</h2>
              {data.recent_activity.length === 0 ? (
                <p className="mt-3 text-sm text-slate-500">No recent activity recorded yet.</p>
              ) : (
                <div className="mt-4 space-y-2.5">
                  {data.recent_activity.slice(0, 5).map((act) => (
                    <div
                      key={act.id}
                      className="rounded-xl border border-slate-100 bg-slate-50/70 px-3.5 py-2 text-xs"
                    >
                      <p className="font-semibold text-slate-800">
                        {act.action.replace(/_/g, ' ')}
                      </p>
                      <p className="mt-0.5 text-slate-500">
                        {act.actor_name ?? 'System'} •{' '}
                        {new Date(act.created_at).toLocaleString()}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
