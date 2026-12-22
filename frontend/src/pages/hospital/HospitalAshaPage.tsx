import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { UserPlus } from 'lucide-react';
import { hospitalApi } from '../../api/hospital';
import { extractApiError } from '../../api/client';
import { AP_DISTRICTS } from '../../constants/apLocations';
import type {
  AshaAssignmentItem,
  AshaWorkerDirectoryItem,
  HospitalReferralSummary,
} from '../../types/hospital';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DataTable, type Column } from '../../components/ui/DataTable';
import { Input } from '../../components/ui/Input';
import { Modal } from '../../components/ui/Modal';
import { SearchInput } from '../../components/ui/SearchInput';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const HospitalAshaPage: React.FC = () => {
  const navigate = useNavigate();
  const [workers, setWorkers] = useState<AshaWorkerDirectoryItem[]>([]);
  const [assignments, setAssignments] = useState<AshaAssignmentItem[]>([]);
  const [eligibleReferrals, setEligibleReferrals] = useState<HospitalReferralSummary[]>([]);

  const [search, setSearch] = useState('');
  const [districtFilter, setDistrictFilter] = useState('');
  const [mandalFilter, setMandalFilter] = useState('');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [assignWorker, setAssignWorker] = useState<AshaWorkerDirectoryItem | null>(null);
  const [selectedReferralId, setSelectedReferralId] = useState('');
  const [instructions, setInstructions] = useState('');
  const [assignmentTab, setAssignmentTab] = useState<
    'active' | 'requested' | 'history' | 'all'
  >('active');
  const [reassignTarget, setReassignTarget] = useState<AshaAssignmentItem | null>(null);
  const [cancelTarget, setCancelTarget] = useState<AshaAssignmentItem | null>(null);
  const [assignRequestTarget, setAssignRequestTarget] =
    useState<AshaAssignmentItem | null>(null);
  const [targetWorkerId, setTargetWorkerId] = useState('');
  const [actionReason, setActionReason] = useState('');
  const [modalError, setModalError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [w, a, refsRes] = await Promise.all([
        hospitalApi.listAshaWorkers({
          district: districtFilter || undefined,
          mandal: mandalFilter.trim() || undefined,
          search: search.trim() || undefined,
        }),
        hospitalApi.listAshaAssignments(),
        hospitalApi.listReferrals({ page_size: 100 }),
      ]);
      setWorkers(w);
      setAssignments(a);

      const assignedIds = new Set(
        a
          .filter((item) => item.is_active && item.asha_user_id)
          .map((item) => item.referral_id)
      );
      const eligible = refsRes.items.filter(
        (r) =>
          ['approved', 'awaiting_asha_allocation', 'visit_scheduled'].includes(
            r.status
          ) && !assignedIds.has(r.id)
      );
      setEligibleReferrals(eligible);
      if (eligible.length > 0 && !selectedReferralId) {
        setSelectedReferralId(eligible[0].id);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load ASHA directory'));
    } finally {
      setLoading(false);
    }
  }, [districtFilter, mandalFilter, search, selectedReferralId]);

  useEffect(() => {
    const t = setTimeout(() => void load(), 200);
    return () => clearTimeout(t);
  }, [load]);

  const handleAssignSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignWorker || !selectedReferralId) return;
    setSubmitting(true);
    setModalError(null);
    setSuccessMsg(null);
    try {
      await hospitalApi.assignAsha(
        selectedReferralId,
        assignWorker.user_id,
        instructions
      );
      setAssignWorker(null);
      setInstructions('');
      setSuccessMsg(
        `Assigned ${assignWorker.full_name} and sent notifications to ASHA worker & clinic.`
      );
      await load();
    } catch (err) {
      setModalError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleAssignToRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignRequestTarget || !targetWorkerId) return;
    setSubmitting(true);
    setModalError(null);
    setSuccessMsg(null);
    try {
      await hospitalApi.assignAsha(
        assignRequestTarget.referral_id,
        targetWorkerId,
        instructions
      );
      setAssignRequestTarget(null);
      setInstructions('');
      setSuccessMsg(
        `Assigned ASHA worker to ${assignRequestTarget.referral_code}.`
      );
      await load();
    } catch (err) {
      setModalError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleReassignSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reassignTarget || !targetWorkerId) return;
    if (actionReason.trim().length < 3) {
      setModalError('Please provide a reason for reassignment.');
      return;
    }
    setSubmitting(true);
    setModalError(null);
    setSuccessMsg(null);
    try {
      await hospitalApi.reassignAsha(reassignTarget.id, {
        new_asha_user_id: targetWorkerId,
        reason: actionReason.trim(),
        notes: instructions.trim() || undefined,
      });
      setReassignTarget(null);
      setActionReason('');
      setInstructions('');
      setSuccessMsg(`Reassigned ASHA worker for ${reassignTarget.referral_code}.`);
      await load();
    } catch (err) {
      setModalError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cancelTarget) return;
    if (actionReason.trim().length < 3) {
      setModalError('Please provide a reason for cancellation.');
      return;
    }
    setSubmitting(true);
    setModalError(null);
    setSuccessMsg(null);
    try {
      await hospitalApi.cancelAshaAssignment(cancelTarget.id, actionReason.trim());
      setCancelTarget(null);
      setActionReason('');
      setSuccessMsg(`Cancelled ASHA assignment for ${cancelTarget.referral_code}.`);
      await load();
    } catch (err) {
      setModalError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const workerColumns: Column<AshaWorkerDirectoryItem>[] = [
    {
      key: 'name',
      header: 'ASHA Worker',
      render: (w) => (
        <div>
          <p className="font-medium text-slate-900">{w.full_name}</p>
          <p className="text-xs text-slate-500">{w.worker_code ?? w.organization_name}</p>
        </div>
      ),
    },
    { key: 'phone', header: 'Contact', render: (w) => w.phone ?? '—' },
    {
      key: 'area',
      header: 'Service Area',
      render: (w) => (
        <span>
          {w.service_area_name ?? '—'}
          {w.mandal ? `, ${w.mandal}` : ''} ({w.district ?? ''})
        </span>
      ),
    },
    {
      key: 'workload',
      header: 'Active Workload',
      render: (w) => `${w.active_assignments} / ${w.max_active_assignments}`,
    },
    {
      key: 'eligible',
      header: 'Eligibility',
      render: (w) => (
        <StatusBadge
          status={w.is_eligible ? 'eligible' : 'unavailable'}
          variant={w.is_eligible ? 'success' : 'neutral'}
        />
      ),
    },
    {
      key: 'action',
      header: 'Action',
      render: (w) => (
        <Button
          variant="outline"
          disabled={!w.is_eligible || eligibleReferrals.length === 0}
          onClick={() => {
            setModalError(null);
            setInstructions('');
            if (eligibleReferrals.length > 0) {
              setSelectedReferralId(eligibleReferrals[0].id);
            }
            setAssignWorker(w);
          }}
          className="px-2.5 py-1 text-xs"
        >
          <UserPlus className="h-3.5 w-3.5" />
          <span>Assign</span>
        </Button>
      ),
    },
  ];

  const filteredAssignments = assignments.filter((a) => {
    if (assignmentTab === 'requested') {
      return a.is_active && a.assignment_status === 'requested';
    }
    if (assignmentTab === 'active') {
      return a.is_active;
    }
    if (assignmentTab === 'history') {
      return !a.is_active || a.assignment_status === 'completed';
    }
    return true;
  });

  const assignmentColumns: Column<AshaAssignmentItem>[] = [
    {
      key: 'referral',
      header: 'Referral',
      render: (a) => (
        <button
          type="button"
          onClick={() => navigate(`/hospital/referrals/${a.referral_id}`)}
          className="font-mono text-xs font-semibold text-indigo-700 hover:underline"
        >
          {a.referral_code}
        </button>
      ),
    },
    {
      key: 'patient',
      header: 'Patient',
      render: (a) => (
        <div>
          <p className="font-medium text-slate-900">{a.patient_name}</p>
          <p className="text-xs text-slate-500">
            {a.patient_code}
            {a.service_district ? ` · ${a.service_district}` : ''}
          </p>
        </div>
      ),
    },
    {
      key: 'asha',
      header: 'Assigned ASHA',
      render: (a) => a.asha_name ?? 'Unassigned (Pending)',
    },
    {
      key: 'categories',
      header: 'Assistance',
      render: (a) => (
        <div className="max-w-xs">
          <p className="truncate text-xs font-medium text-slate-700">
            {a.assistance_categories?.join(', ') || 'General support'}
          </p>
          {(a.reassignment_reason || a.cancellation_reason) && (
            <p className="truncate text-[11px] text-rose-600">
              Reason: {a.reassignment_reason ?? a.cancellation_reason}
            </p>
          )}
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Assignment Status',
      render: (a) => <StatusBadge status={a.assignment_status} />,
    },
    {
      key: 'assigned_at',
      header: 'Date',
      render: (a) =>
        new Date(a.assigned_at ?? a.requested_at ?? Date.now()).toLocaleDateString(),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (a) =>
        a.is_active ? (
          <div className="flex flex-wrap gap-1.5">
            {!a.asha_user_id ? (
              <Button
                type="button"
                variant="outline"
                className="px-2 py-1 text-xs"
                onClick={() => {
                  setModalError(null);
                  setInstructions('');
                  const first = workers.find((w) => w.is_eligible);
                  setTargetWorkerId(first?.user_id ?? '');
                  setAssignRequestTarget(a);
                }}
              >
                Assign Worker
              </Button>
            ) : (
              <Button
                type="button"
                variant="outline"
                className="px-2 py-1 text-xs"
                onClick={() => {
                  setModalError(null);
                  setActionReason('');
                  setInstructions('');
                  const alt = workers.find(
                    (w) => w.is_eligible && w.user_id !== a.asha_user_id
                  );
                  setTargetWorkerId(alt?.user_id ?? '');
                  setReassignTarget(a);
                }}
              >
                Reassign
              </Button>
            )}
            <Button
              type="button"
              variant="outline"
              className="border-rose-200 bg-rose-50 px-2 py-1 text-xs text-rose-700 hover:bg-rose-100"
              onClick={() => {
                setModalError(null);
                setActionReason('');
                setCancelTarget(a);
              }}
            >
              Cancel
            </Button>
          </div>
        ) : (
          <span className="text-xs text-slate-400">Closed</span>
        ),
    },
  ];

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          ASHA Worker Directory & Allocation
        </h1>
        <p className="text-sm text-slate-500">
          Filter eligible ASHA workers by district or mandal and assign them to approved referrals.
        </p>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}
      {successMsg && (
        <Alert type="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}

      <div className="flex flex-wrap items-center gap-3">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Search worker name or village..."
          className="w-full sm:max-w-xs"
        />
        <select
          value={districtFilter}
          onChange={(e) => setDistrictFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="">All Districts</option>
          {AP_DISTRICTS.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
          <option value="Varanasi">Varanasi</option>
        </select>
        <div className="w-full sm:w-48">
          <Input
            placeholder="Filter by mandal..."
            value={mandalFilter}
            onChange={(e) => setMandalFilter(e.target.value)}
          />
        </div>
      </div>

      <div className="space-y-3">
        <h2 className="text-base font-semibold text-slate-900">
          Registered ASHA Workers ({workers.length})
        </h2>
        <DataTable
          columns={workerColumns}
          data={workers}
          rowKey={(w) => w.user_id}
          isLoading={loading}
          emptyTitle="No ASHA workers found"
          emptyDescription="No ASHA worker profiles match your current filters."
        />
      </div>

      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-slate-900">
            Hospital ASHA Assignments ({filteredAssignments.length})
          </h2>
          <div className="flex flex-wrap gap-1.5">
            {(
              [
                { id: 'active', label: 'Active & Pending' },
                { id: 'requested', label: 'Pending Requests' },
                { id: 'history', label: 'Completed & History' },
                { id: 'all', label: 'All' },
              ] as const
            ).map((tab) => (
              <Button
                key={tab.id}
                type="button"
                variant={assignmentTab === tab.id ? 'primary' : 'outline'}
                className="px-3 py-1.5 text-xs"
                onClick={() => setAssignmentTab(tab.id)}
              >
                {tab.label}
              </Button>
            ))}
          </div>
        </div>
        <DataTable
          columns={assignmentColumns}
          data={filteredAssignments}
          rowKey={(a) => a.id}
          isLoading={loading}
          emptyTitle="No ASHA assignments in this view"
          emptyDescription="Assign an eligible ASHA worker or request assistance from a referral detail page."
        />
      </div>

      <Modal
        open={assignWorker !== null}
        onClose={() => setAssignWorker(null)}
        title={`Assign ASHA Worker: ${assignWorker?.full_name ?? ''}`}
      >
        <form onSubmit={handleAssignSubmit} className="space-y-4">
          {modalError && (
            <Alert
              type="error"
              message={modalError}
              onDismiss={() => setModalError(null)}
            />
          )}
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Select Eligible Referral *
            </label>
            <select
              required
              value={selectedReferralId}
              onChange={(e) => setSelectedReferralId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {eligibleReferrals.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.referral_code} — {r.patient_name} ({r.status.replace(/_/g, ' ')})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Outreach Instructions (Optional)
            </label>
            <textarea
              rows={3}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="Guidance for patient contact and visit support..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setAssignWorker(null)}
            >
              Cancel
            </Button>
            <Button type="submit" isLoading={submitting}>
              {submitting ? 'Assigning...' : 'Confirm Assignment'}
            </Button>
          </div>
        </form>
      </Modal>
      <Modal
        open={assignRequestTarget !== null}
        onClose={() => setAssignRequestTarget(null)}
        title={`Assign ASHA Worker (${assignRequestTarget?.referral_code ?? ''})`}
      >
        <form onSubmit={handleAssignToRequest} className="space-y-4">
          {modalError && (
            <Alert
              type="error"
              message={modalError}
              onDismiss={() => setModalError(null)}
            />
          )}
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Select Eligible ASHA Worker *
            </label>
            <select
              required
              value={targetWorkerId}
              onChange={(e) => setTargetWorkerId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {workers.map((w) => (
                <option key={w.user_id} value={w.user_id} disabled={!w.is_eligible}>
                  {w.full_name} ({w.service_area_name ?? w.district}) —{' '}
                  {w.active_assignments}/{w.max_active_assignments} active
                  {!w.is_eligible ? ' [Unavailable]' : ''}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Outreach Instructions (Optional)
            </label>
            <textarea
              rows={2}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setAssignRequestTarget(null)}
            >
              Cancel
            </Button>
            <Button type="submit" isLoading={submitting}>
              Confirm Assignment
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={reassignTarget !== null}
        onClose={() => setReassignTarget(null)}
        title={`Reassign ASHA Worker (${reassignTarget?.referral_code ?? ''})`}
      >
        <form onSubmit={handleReassignSubmit} className="space-y-4">
          {modalError && (
            <Alert
              type="error"
              message={modalError}
              onDismiss={() => setModalError(null)}
            />
          )}
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              New ASHA Worker *
            </label>
            <select
              required
              value={targetWorkerId}
              onChange={(e) => setTargetWorkerId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {workers
                .filter((w) => w.user_id !== reassignTarget?.asha_user_id)
                .map((w) => (
                  <option key={w.user_id} value={w.user_id} disabled={!w.is_eligible}>
                    {w.full_name} ({w.service_area_name ?? w.district}) —{' '}
                    {w.active_assignments}/{w.max_active_assignments} active
                    {!w.is_eligible ? ' [Unavailable]' : ''}
                  </option>
                ))}
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Reassignment Reason *
            </label>
            <textarea
              required
              rows={2}
              value={actionReason}
              onChange={(e) => setActionReason(e.target.value)}
              placeholder="Explain why this assignment is being reassigned..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setReassignTarget(null)}
            >
              Cancel
            </Button>
            <Button type="submit" isLoading={submitting}>
              Confirm Reassignment
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={cancelTarget !== null}
        onClose={() => setCancelTarget(null)}
        title={`Cancel ASHA Assignment (${cancelTarget?.referral_code ?? ''})`}
      >
        <form onSubmit={handleCancelSubmit} className="space-y-4">
          {modalError && (
            <Alert
              type="error"
              message={modalError}
              onDismiss={() => setModalError(null)}
            />
          )}
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Cancellation Reason *
            </label>
            <textarea
              required
              rows={3}
              value={actionReason}
              onChange={(e) => setActionReason(e.target.value)}
              placeholder="Explain why this ASHA assignment is being cancelled..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setCancelTarget(null)}
            >
              Close
            </Button>
            <Button
              type="submit"
              variant="outline"
              className="border-rose-300 bg-rose-600 text-white hover:bg-rose-700"
              isLoading={submitting}
            >
              Confirm Cancellation
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
