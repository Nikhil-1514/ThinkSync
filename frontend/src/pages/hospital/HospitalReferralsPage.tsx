import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Eye,
  FileQuestion,
  PlayCircle,
  RefreshCw,
  RotateCcw,
  XCircle,
} from 'lucide-react';
import { hospitalApi } from '../../api/hospital';
import { extractApiError } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import type { ReferralStatus } from '../../types/clinic';
import type { HospitalReferralSummary } from '../../types/hospital';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DataTable, type Column } from '../../components/ui/DataTable';
import { Modal } from '../../components/ui/Modal';
import { SearchInput } from '../../components/ui/SearchInput';
import { StatusBadge } from '../../components/ui/StatusBadge';

const STATUS_OPTIONS: Array<{ value: '' | ReferralStatus; label: string }> = [
  { value: '', label: 'All Statuses' },
  { value: 'submitted', label: 'Submitted' },
  { value: 'under_review', label: 'Under Review' },
  { value: 'more_info_requested', label: 'More Info Requested' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'visit_scheduled', label: 'Visit Scheduled' },
  { value: 'asha_assigned', label: 'ASHA Assigned' },
  { value: 'attended', label: 'Attended' },
  { value: 'completed', label: 'Completed' },
];

export const HospitalReferralsPage: React.FC<{ inboxOnly?: boolean }> = ({
  inboxOnly = false,
}) => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const urlStatus = (searchParams.get('status') ?? '') as '' | ReferralStatus;

  const role = user?.active_membership?.role;
  const canReview =
    user?.is_platform_admin ||
    role === 'hospital_admin' ||
    role === 'hospital_reviewer';

  const [referrals, setReferrals] = useState<HospitalReferralSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'' | ReferralStatus>(urlStatus);
  const [urgencyFilter, setUrgencyFilter] = useState('');
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc'>('desc');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Inline decision modal state
  const [selectedReferral, setSelectedReferral] =
    useState<HospitalReferralSummary | null>(null);
  const [modalType, setModalType] = useState<
    null | 'approve' | 'reject' | 'request_info'
  >(null);
  const [actionNotes, setActionNotes] = useState('');
  const [modalError, setModalError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [busyRowId, setBusyRowId] = useState<string | null>(null);

  useEffect(() => {
    setStatusFilter(urlStatus);
    setPage(1);
  }, [urlStatus]);

  const loadReferrals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await hospitalApi.listReferrals({
        inbox_only: inboxOnly,
        status: statusFilter || undefined,
        urgency: urgencyFilter || undefined,
        search: search.trim() || undefined,
        sort_order: sortOrder,
        page,
        page_size: pageSize,
      });
      setReferrals(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load hospital referrals'));
    } finally {
      setLoading(false);
    }
  }, [inboxOnly, page, search, sortOrder, statusFilter, urgencyFilter]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadReferrals();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadReferrals]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const openDecisionModal = (
    referral: HospitalReferralSummary,
    type: 'approve' | 'reject' | 'request_info'
  ) => {
    setSelectedReferral(referral);
    setModalType(type);
    setActionNotes('');
    setModalError(null);
  };

  const handleStartReview = async (
    e: React.MouseEvent,
    referral: HospitalReferralSummary
  ) => {
    e.stopPropagation();
    setBusyRowId(referral.id);
    setError(null);
    setSuccessMsg(null);
    try {
      await hospitalApi.startReview(referral.id);
      setSuccessMsg(`Review started for ${referral.referral_code}.`);
      await loadReferrals();
    } catch (err) {
      setError(extractApiError(err, 'Failed to start referral review'));
    } finally {
      setBusyRowId(null);
    }
  };

  const handleDecisionSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedReferral || !modalType) return;
    setModalError(null);
    setSuccessMsg(null);

    if (
      (modalType === 'reject' || modalType === 'request_info') &&
      actionNotes.trim().length < 3
    ) {
      setModalError(
        modalType === 'reject'
          ? 'Please provide a clear rejection reason.'
          : 'Please enter the information requested from the clinic.'
      );
      return;
    }

    setSubmitting(true);
    try {
      if (modalType === 'approve') {
        await hospitalApi.approveReferral(selectedReferral.id, actionNotes.trim());
        setSuccessMsg(`Referral ${selectedReferral.referral_code} approved.`);
      } else if (modalType === 'reject') {
        await hospitalApi.rejectReferral(selectedReferral.id, actionNotes.trim());
        setSuccessMsg(`Referral ${selectedReferral.referral_code} rejected.`);
      } else if (modalType === 'request_info') {
        await hospitalApi.requestMoreInfo(selectedReferral.id, actionNotes.trim());
        setSuccessMsg(
          `Requested additional information for ${selectedReferral.referral_code}.`
        );
      }
      setModalType(null);
      setSelectedReferral(null);
      await loadReferrals();
    } catch (err) {
      setModalError(extractApiError(err, 'Failed to update referral status'));
    } finally {
      setSubmitting(false);
    }
  };

  const columns: Column<HospitalReferralSummary>[] = [
    {
      key: 'code',
      header: 'Referral ID',
      render: (r) => (
        <span className="font-mono text-xs font-semibold text-indigo-700">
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
      key: 'clinic',
      header: 'Referring Clinic',
      render: (r) => (
        <div>
          <p className="font-medium text-slate-800">{r.referring_clinic_name}</p>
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
      key: 'submitted',
      header: 'Submitted',
      render: (r) => new Date(r.created_at).toLocaleDateString(),
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => (
        <div className="flex flex-wrap items-center gap-1.5">
          <StatusBadge status={r.status} />
          {r.is_broadcast && (
            <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">
              Broadcast
            </span>
          )}
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => {
        const closedForMe =
          Boolean(r.accepted_hospital_id && !r.accepted_by_current_hospital) ||
          r.recipient_status === 'rejected' ||
          r.recipient_status === 'withdrawn';
        const isEligibleDecision =
          canReview &&
          !closedForMe &&
          (r.status === 'submitted' || r.status === 'under_review');
        const isBusy = busyRowId === r.id;
        return (
          <div
            className="flex flex-wrap items-center gap-1.5"
            onClick={(e) => e.stopPropagation()}
          >
            <Button
              type="button"
              variant="outline"
              className="px-2.5 py-1 text-xs"
              onClick={(e) => {
                e.stopPropagation();
                navigate(`/hospital/referrals/${r.id}`);
              }}
              title="View Details"
            >
              <Eye className="h-3.5 w-3.5" />
              <span>View</span>
            </Button>

            {canReview && r.status === 'submitted' && (
              <Button
                type="button"
                variant="outline"
                className="px-2.5 py-1 text-xs"
                disabled={isBusy}
                onClick={(e) => void handleStartReview(e, r)}
                title="Start Review"
              >
                <PlayCircle className="h-3.5 w-3.5 text-indigo-600" />
                <span>Review</span>
              </Button>
            )}

            {isEligibleDecision && (
              <>
                <Button
                  type="button"
                  className="px-2.5 py-1 text-xs"
                  disabled={isBusy}
                  onClick={(e) => {
                    e.stopPropagation();
                    openDecisionModal(r, 'approve');
                  }}
                  title="Approve Referral"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Approve</span>
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  className="border-rose-200 bg-rose-50 px-2.5 py-1 text-xs text-rose-700 hover:bg-rose-100"
                  disabled={isBusy}
                  onClick={(e) => {
                    e.stopPropagation();
                    openDecisionModal(r, 'reject');
                  }}
                  title="Reject Referral"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  <span>Reject</span>
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  className="px-2.5 py-1 text-xs"
                  disabled={isBusy}
                  onClick={(e) => {
                    e.stopPropagation();
                    openDecisionModal(r, 'request_info');
                  }}
                  title="Request More Information"
                >
                  <FileQuestion className="h-3.5 w-3.5 text-amber-600" />
                  <span>Info</span>
                </Button>
              </>
            )}
          </div>
        );
      },
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          {inboxOnly ? 'Incoming Referral Inbox' : 'All Hospital Referrals'}
        </h1>
        <p className="text-sm text-slate-500">
          {inboxOnly
            ? 'Submitted referrals awaiting triage, review, or clinic clarification.'
            : 'Complete list of referrals addressed to your hospital.'}
        </p>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}
      {successMsg && (
        <Alert
          type="success"
          message={successMsg}
          onDismiss={() => setSuccessMsg(null)}
        />
      )}

      <div className="flex flex-wrap items-center gap-3">
        <SearchInput
          value={search}
          onChange={(val) => {
            setPage(1);
            setSearch(val);
          }}
          placeholder="Search Referral ID, patient, or clinic..."
          className="w-full sm:max-w-xs"
        />

        {!inboxOnly && (
          <select
            value={statusFilter}
            onChange={(e) => {
              const val = e.target.value as '' | ReferralStatus;
              setPage(1);
              setStatusFilter(val);
              if (val) setSearchParams({ status: val });
              else setSearchParams({});
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.label} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        )}

        <select
          value={urgencyFilter}
          onChange={(e) => {
            setPage(1);
            setUrgencyFilter(e.target.value);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="">All Urgencies</option>
          <option value="routine">Routine</option>
          <option value="urgent">Urgent</option>
          <option value="emergency">Emergency</option>
        </select>

        <select
          value={sortOrder}
          onChange={(e) => setSortOrder(e.target.value as 'asc' | 'desc')}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="desc">Newest First</option>
          <option value="asc">Oldest First</option>
        </select>

        {(search || statusFilter || urgencyFilter || sortOrder !== 'desc') && (
          <Button
            variant="outline"
            onClick={() => {
              setSearch('');
              setStatusFilter('');
              setUrgencyFilter('');
              setSortOrder('desc');
              setPage(1);
              setSearchParams({});
            }}
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Reset</span>
          </Button>
        )}

        <Button variant="outline" onClick={() => void loadReferrals()}>
          <RefreshCw className="h-3.5 w-3.5" />
          <span>Refresh</span>
        </Button>
      </div>

      <DataTable
        columns={columns}
        data={referrals}
        rowKey={(r) => r.id}
        isLoading={loading}
        emptyTitle="No referrals found"
        emptyDescription="No submitted referrals match your current filters."
        onRowClick={(r) => navigate(`/hospital/referrals/${r.id}`)}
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

      <Modal
        open={modalType !== null && selectedReferral !== null}
        onClose={() => {
          if (!submitting) {
            setModalType(null);
            setSelectedReferral(null);
            setModalError(null);
          }
        }}
        title={
          modalType === 'approve'
            ? `Approve Referral ${selectedReferral?.referral_code ?? ''}`
            : modalType === 'reject'
            ? `Reject Referral ${selectedReferral?.referral_code ?? ''}`
            : `Request More Information (${selectedReferral?.referral_code ?? ''})`
        }
      >
        <form onSubmit={handleDecisionSubmit} className="space-y-4">
          {modalError && (
            <Alert
              type="error"
              message={modalError}
              onDismiss={() => setModalError(null)}
            />
          )}
          {selectedReferral && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
              <p className="font-semibold text-slate-900">
                {selectedReferral.patient_name} ({selectedReferral.patient_code})
              </p>
              <p className="mt-0.5 text-slate-600">
                From: {selectedReferral.referring_clinic_name} · Dept:{' '}
                {selectedReferral.requested_department_name}
              </p>
            </div>
          )}
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {modalType === 'approve'
                ? 'Approval Notes (Optional)'
                : modalType === 'reject'
                ? 'Rejection Reason (Required)'
                : 'Information Request Message (Required)'}
            </label>
            <textarea
              rows={3}
              required={modalType === 'reject' || modalType === 'request_info'}
              value={actionNotes}
              onChange={(e) => setActionNotes(e.target.value)}
              placeholder={
                modalType === 'approve'
                  ? 'Optional guidance for clinic or scheduling team...'
                  : modalType === 'reject'
                  ? 'Explain why this referral cannot be accepted...'
                  : 'Specify what reports or clinical details the clinic must provide...'
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={submitting}
              onClick={() => {
                setModalType(null);
                setSelectedReferral(null);
                setModalError(null);
              }}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant={modalType === 'reject' ? 'outline' : 'primary'}
              className={
                modalType === 'reject'
                  ? 'border-rose-300 bg-rose-600 text-white hover:bg-rose-700'
                  : ''
              }
              isLoading={submitting}
            >
              {modalType === 'approve'
                ? 'Confirm Approval'
                : modalType === 'reject'
                ? 'Confirm Rejection'
                : 'Send Request'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
