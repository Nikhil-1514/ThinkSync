import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Clock,
  MapPin,
  Plus,
  RefreshCw,
  Truck,
  XCircle,
} from 'lucide-react';
import { ashaApi } from '../../api/asha';
import { extractApiError } from '../../api/client';
import type { AshaAssignmentSummary, TransportListResponse } from '../../types/asha';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DashboardCard } from '../../components/ui/DashboardCard';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { Modal } from '../../components/ui/Modal';
import { SearchableSelect } from '../../components/ui/SearchableSelect';
import { StatusBadge } from '../../components/ui/StatusBadge';

const TRANSPORT_TYPES = [
  'General transport',
  'Wheelchair assistance',
  'Stretcher assistance',
  'Emergency transport coordination',
];

export const AshaTransportPage: React.FC = () => {
  const navigate = useNavigate();

  const [data, setData] = useState<TransportListResponse | null>(null);
  const [assignments, setAssignments] = useState<AshaAssignmentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [selectedReferralId, setSelectedReferralId] = useState('');
  const [pickupLocation, setPickupLocation] = useState('');
  const [destinationHospital, setDestinationHospital] = useState('');
  const [requiredDate, setRequiredDate] = useState('');
  const [preferredTime, setPreferredTime] = useState('09:00');
  const [requirement, setRequirement] = useState('General transport');
  const [mobility, setMobility] = useState('');
  const [priority, setPriority] = useState('ROUTINE');
  const [notes, setNotes] = useState('');
  const [modalError, setModalError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [trRes, activeAssigns] = await Promise.all([
        ashaApi.listTransportRequests(),
        ashaApi.listAssignments('active'),
      ]);
      setData(trRes);
      setAssignments(activeAssigns);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load transport requests'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleReferralSelect = (refId: string) => {
    setSelectedReferralId(refId);
    const match = assignments.find((a) => a.referral_id === refId);
    if (match) {
      setDestinationHospital(match.hospital_name);
      const loc = [match.service_village, match.service_mandal, match.service_district]
        .filter(Boolean)
        .join(', ');
      if (loc && !pickupLocation) setPickupLocation(loc);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedReferralId) {
      setModalError('Please select an assigned patient.');
      return;
    }
    if (pickupLocation.trim().length < 2) {
      setModalError('Please enter a pickup location.');
      return;
    }
    if (!requiredDate) {
      setModalError('Please select the required travel date.');
      return;
    }

    setSubmitting(true);
    setModalError(null);
    setSuccessMsg(null);
    try {
      const created = await ashaApi.createTransportRequest({
        referral_id: selectedReferralId,
        pickup_location: pickupLocation.trim(),
        destination_hospital_name: destinationHospital.trim() || undefined,
        required_date: requiredDate,
        preferred_time: preferredTime.trim() || undefined,
        transport_requirement: requirement,
        mobility_assistance: mobility.trim() || undefined,
        priority,
        notes: notes.trim() || undefined,
      });
      setModalOpen(false);
      setSuccessMsg(`Transport coordination request created for ${created.patient_name}.`);
      await load();
    } catch (err) {
      setModalError(extractApiError(err, 'Failed to create transport request'));
    } finally {
      setSubmitting(false);
    }
  };

  const metrics = data?.metrics;
  const requests = data?.requests ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Patient Transport Coordination
          </h1>
          <p className="text-sm text-slate-500">
            Coordinate community travel arrangements for assigned hospital visits.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => void load()}>
            <RefreshCw className="h-4 w-4" />
            <span>Refresh</span>
          </Button>
          <Button
            onClick={() => {
              setSelectedReferralId('');
              setPickupLocation('');
              setDestinationHospital('');
              setRequiredDate(new Date().toISOString().slice(0, 10));
              setPreferredTime('09:00');
              setRequirement('General transport');
              setMobility('');
              setPriority('ROUTINE');
              setNotes('');
              setModalError(null);
              setModalOpen(true);
            }}
            disabled={assignments.length === 0}
          >
            <Plus className="h-4 w-4" />
            <span>New Transport Request</span>
          </Button>
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <p>
          <strong>Emergency Notice:</strong> MediBridge is a coordination tool, not an emergency dispatch service.
          For medical emergencies, contact <strong>108 / 112</strong> or appropriate emergency services immediately.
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

      {metrics && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <DashboardCard
            title="New Requests"
            value={metrics.new_requests}
            icon={Clock}
            tone="amber"
          />
          <DashboardCard
            title="Pending Arrangement"
            value={metrics.pending_arrangements}
            icon={Truck}
            tone="blue"
          />
          <DashboardCard
            title="Arranged"
            value={metrics.arranged}
            icon={CheckCircle2}
            tone="indigo"
          />
          <DashboardCard
            title="Completed"
            value={metrics.completed}
            icon={CheckCircle2}
            tone="emerald"
          />
          <DashboardCard
            title="Cancelled / Unavail."
            value={metrics.cancelled_or_unavailable}
            icon={XCircle}
            tone="rose"
          />
        </div>
      )}

      {loading ? (
        <LoadingState message="Loading transport requests..." />
      ) : requests.length === 0 ? (
        <EmptyState
          title="No transport requests yet"
          description="Create a transport coordination request for an assigned patient."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {requests.map((r) => (
            <div
              key={r.id}
              onClick={() => navigate(`/asha/transport/${r.id}`)}
              className="cursor-pointer rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-teal-300"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-mono text-xs font-semibold text-teal-700">
                    {r.referral_code}
                  </p>
                  <h2 className="mt-0.5 text-base font-bold text-slate-900">
                    {r.patient_name}{' '}
                    <span className="font-mono text-xs font-normal text-slate-500">
                      ({r.patient_code})
                    </span>
                  </h2>
                  <p className="text-xs text-slate-600">
                    To: {r.destination_hospital_name}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <StatusBadge status={r.status} />
                  <StatusBadge status={r.priority.toLowerCase()} />
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-slate-100 pt-3 text-xs text-slate-500">
                {r.pickup_location && (
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5" />
                    {r.pickup_location}
                  </span>
                )}
                {r.required_date && (
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="h-3.5 w-3.5" />
                    {r.required_date} {r.preferred_time ?? ''}
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => {
          if (!submitting) setModalOpen(false);
        }}
        title="New Transport Coordination Request"
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {modalError && (
            <Alert
              type="error"
              message={modalError}
              onDismiss={() => setModalError(null)}
            />
          )}
          <SearchableSelect
            label="Assigned Patient *"
            placeholder="Search and select an assigned patient"
            value={selectedReferralId}
            onChange={handleReferralSelect}
            options={assignments.map((a) => ({
              value: a.referral_id,
              label: `${a.patient_name} (${a.patient_code})`,
              sublabel: `${a.referral_code} · ${a.hospital_name}`,
              searchText: `${a.patient_name} ${a.patient_code} ${a.referral_code}`,
            }))}
          />
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Pickup Location *
            </label>
            <input
              type="text"
              required
              value={pickupLocation}
              onChange={(e) => setPickupLocation(e.target.value)}
              placeholder="Village, landmark, or home address"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Destination Hospital *
            </label>
            <input
              type="text"
              required
              value={destinationHospital}
              onChange={(e) => setDestinationHospital(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Required Travel Date *
              </label>
              <input
                type="date"
                required
                value={requiredDate}
                onChange={(e) => setRequiredDate(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Preferred Time
              </label>
              <input
                type="time"
                value={preferredTime}
                onChange={(e) => setPreferredTime(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Transport Requirement
              </label>
              <select
                value={requirement}
                onChange={(e) => setRequirement(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {TRANSPORT_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Priority
              </label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="ROUTINE">Routine</option>
                <option value="URGENT">Urgent</option>
                <option value="EMERGENCY">Emergency</option>
              </select>
            </div>
          </div>
          {requirement === 'Emergency transport coordination' && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-xs text-rose-800">
              Emergency cases require contacting <strong>108 / 112</strong> emergency services immediately.
            </div>
          )}
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Mobility Assistance / Additional Notes (Optional)
            </label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Patient needs companion seat or wheelchair ramp"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="outline"
              disabled={submitting}
              onClick={() => setModalOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" isLoading={submitting}>
              Create Request
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
