import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronLeft, ChevronRight, PlusCircle } from 'lucide-react';
import { clinicApi } from '../../api/clinic';
import { extractApiError } from '../../api/client';
import type { ReferralStatus, ReferralSummary } from '../../types/clinic';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DataTable, type Column } from '../../components/ui/DataTable';
import { SearchInput } from '../../components/ui/SearchInput';
import { StatusBadge } from '../../components/ui/StatusBadge';

const STATUS_FILTERS: Array<{ value: '' | ReferralStatus; label: string }> = [
  { value: '', label: 'All Statuses' },
  { value: 'draft', label: 'Draft' },
  { value: 'submitted', label: 'Submitted' },
  { value: 'under_review', label: 'Under Review' },
  { value: 'more_info_requested', label: 'More Info Requested' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'awaiting_asha_allocation', label: 'Awaiting ASHA Allocation' },
  { value: 'asha_assigned', label: 'ASHA Assigned' },
  { value: 'patient_contacted', label: 'Patient Contacted' },
  { value: 'visit_scheduled', label: 'Visit Scheduled' },
  { value: 'attended', label: 'Attended' },
  { value: 'completed', label: 'Completed' },
];

export const ReferralsPage: React.FC = () => {
  const navigate = useNavigate();
  const [referrals, setReferrals] = useState<ReferralSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'' | ReferralStatus>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadReferrals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await clinicApi.listReferrals({
        status: statusFilter || undefined,
        search: search.trim() || undefined,
        page,
        page_size: pageSize,
      });
      setReferrals(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load referrals'));
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadReferrals();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadReferrals]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const columns: Column<ReferralSummary>[] = [
    {
      key: 'code',
      header: 'Referral ID',
      render: (r) => (
        <span className="font-mono text-xs font-semibold text-sky-700">
          {r.referral_code}
        </span>
      ),
    },
    {
      key: 'patient',
      header: 'Patient',
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.patient_name}</p>
          <p className="font-mono text-xs text-slate-500">{r.patient_code}</p>
        </div>
      ),
    },
    {
      key: 'hospital',
      header: 'Receiving Hospital',
      render: (r) => (
        <div>
          <p className="font-medium text-slate-800">{r.receiving_hospital_name}</p>
          <p className="text-xs text-slate-500">{r.requested_department_name}</p>
        </div>
      ),
    },
    {
      key: 'reason',
      header: 'Reason',
      render: (r) => (
        <span className="block max-w-xs truncate text-slate-600">
          {r.referral_reason}
        </span>
      ),
    },
    {
      key: 'urgency',
      header: 'Urgency',
      render: (r) => <StatusBadge status={r.urgency} />,
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => <StatusBadge status={r.status} />,
    },
    {
      key: 'updated',
      header: 'Last Updated',
      render: (r) => new Date(r.updated_at).toLocaleDateString(),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Hospital Referrals</h1>
          <p className="text-sm text-slate-500">
            Track submitted referrals, hospital responses, and ASHA coordination progress.
          </p>
        </div>
        <Button onClick={() => navigate('/clinic/referrals/new')}>
          <PlusCircle className="h-4 w-4" />
          <span>Create Referral</span>
        </Button>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      <div className="flex flex-wrap items-center gap-3">
        <SearchInput
          value={search}
          onChange={(val) => {
            setPage(1);
            setSearch(val);
          }}
          placeholder="Search by Referral ID, patient name, or Patient ID..."
          className="w-full sm:max-w-sm"
        />
        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value as '' | ReferralStatus);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
        >
          {STATUS_FILTERS.map((opt) => (
            <option key={opt.label} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      </div>

      <DataTable
        columns={columns}
        data={referrals}
        rowKey={(r) => r.id}
        isLoading={loading}
        emptyTitle="No referrals found"
        emptyDescription="Create a referral for a registered patient or clear your status filter."
        onRowClick={(r) =>
          navigate(
            r.status === 'draft'
              ? `/clinic/referrals/new?draftId=${r.id}`
              : `/clinic/referrals/${r.id}`
          )
        }
      />

      {total > pageSize && (
        <div className="flex items-center justify-between border-t border-slate-200 pt-4 text-sm text-slate-600">
          <span>
            Page {page} of {totalPages}
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft className="h-4 w-4" />
              <span>Previous</span>
            </Button>
            <Button
              variant="outline"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              <span>Next</span>
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};
