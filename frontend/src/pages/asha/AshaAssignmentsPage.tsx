import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Calendar, MapPin, Phone, RefreshCw } from 'lucide-react';
import { ashaApi } from '../../api/asha';
import { extractApiError } from '../../api/client';
import type { AshaAssignmentFilter, AshaAssignmentSummary } from '../../types/asha';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { SearchInput } from '../../components/ui/SearchInput';
import { StatusBadge } from '../../components/ui/StatusBadge';

const FILTERS: Array<{ id: AshaAssignmentFilter; label: string }> = [
  { id: 'all', label: 'All' },
  { id: 'new', label: 'New' },
  { id: 'active', label: 'Active' },
  { id: 'followup', label: 'Follow-up Required' },
  { id: 'completed', label: 'Completed' },
];

export const AshaAssignmentsPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialFilter = (searchParams.get('filter') as AshaAssignmentFilter) || 'all';

  const [filter, setFilter] = useState<AshaAssignmentFilter>(initialFilter);
  const [search, setSearch] = useState('');
  const [assignments, setAssignments] = useState<AshaAssignmentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const urlFilter = (searchParams.get('filter') as AshaAssignmentFilter) || 'all';
    setFilter(urlFilter);
  }, [searchParams]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await ashaApi.listAssignments(filter);
      setAssignments(data);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load assignments'));
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    void load();
  }, [load]);

  const visible = assignments.filter((a) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      a.patient_name.toLowerCase().includes(q) ||
      a.patient_code.toLowerCase().includes(q) ||
      a.referral_code.toLowerCase().includes(q) ||
      a.hospital_name.toLowerCase().includes(q) ||
      (a.service_district ?? '').toLowerCase().includes(q) ||
      (a.service_village ?? '').toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">My Assignments</h1>
          <p className="text-sm text-slate-500">
            Hospital-assigned patient coordination tasks in your service area.
          </p>
        </div>
        <Button variant="outline" onClick={() => void load()}>
          <RefreshCw className="h-4 w-4" />
          <span>Refresh</span>
        </Button>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {FILTERS.map((f) => (
            <Button
              key={f.id}
              type="button"
              variant={filter === f.id ? 'primary' : 'outline'}
              className="px-3 py-1.5 text-xs"
              onClick={() => {
                setFilter(f.id);
                if (f.id === 'all') setSearchParams({});
                else setSearchParams({ filter: f.id });
              }}
            >
              {f.label}
            </Button>
          ))}
        </div>

        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Search patient, referral ID, or village..."
          className="w-full sm:max-w-xs"
        />
      </div>

      {loading ? (
        <LoadingState message="Loading your assignments..." />
      ) : visible.length === 0 ? (
        <EmptyState
          title="No assignments found"
          description="No ASHA coordination assignments match the selected filter."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {visible.map((a) => (
            <div
              key={a.id}
              onClick={() => navigate(`/asha/assignments/${a.id}`)}
              className="cursor-pointer rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-teal-300"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-mono text-xs font-semibold text-teal-700">
                    {a.referral_code}
                  </p>
                  <h2 className="mt-0.5 text-base font-bold text-slate-900">
                    {a.patient_name}{' '}
                    <span className="font-mono text-xs font-normal text-slate-500">
                      ({a.patient_code})
                    </span>
                  </h2>
                  <p className="text-xs text-slate-600">
                    {a.hospital_name} · {a.requested_department_name}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <StatusBadge status={a.assignment_status} />
                  <StatusBadge status={a.priority.toLowerCase()} />
                </div>
              </div>

              {a.assistance_categories.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {a.assistance_categories.map((cat) => (
                    <span
                      key={cat}
                      className="rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-medium text-teal-800"
                    >
                      {cat}
                    </span>
                  ))}
                </div>
              )}

              {(a.assistance_description || a.notes) && (
                <p className="mt-3 line-clamp-2 text-xs text-slate-600">
                  {a.notes ?? a.assistance_description}
                </p>
              )}

              <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-slate-100 pt-3 text-xs text-slate-500">
                {a.patient_phone && (
                  <span className="inline-flex items-center gap-1">
                    <Phone className="h-3.5 w-3.5" />
                    {a.patient_phone}
                  </span>
                )}
                {(a.service_district || a.service_village) && (
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5" />
                    {[a.service_district, a.service_mandal, a.service_village]
                      .filter(Boolean)
                      .join(', ')}
                  </span>
                )}
                {a.upcoming_appointment && (
                  <span className="inline-flex items-center gap-1 text-teal-700 font-medium">
                    <Calendar className="h-3.5 w-3.5" />
                    {a.upcoming_appointment.appointment_date}{' '}
                    {a.upcoming_appointment.appointment_time.slice(0, 5)}
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
