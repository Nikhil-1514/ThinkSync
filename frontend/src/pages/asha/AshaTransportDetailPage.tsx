import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  MapPin,
  Phone,
  RefreshCw,
  Truck,
  XCircle,
} from 'lucide-react';
import { ashaApi } from '../../api/asha';
import { extractApiError } from '../../api/client';
import type {
  TransportHistoryItem,
  TransportRequestItem,
  TransportStatus,
} from '../../types/asha';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { Modal } from '../../components/ui/Modal';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const AshaTransportDetailPage: React.FC = () => {
  const { requestId } = useParams<{ requestId: string }>();
  const navigate = useNavigate();

  const [item, setItem] = useState<TransportRequestItem | null>(null);
  const [history, setHistory] = useState<TransportHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [providerName, setProviderName] = useState('');
  const [contactPerson, setContactPerson] = useState('');
  const [contactPhone, setContactPhone] = useState('');
  const [confirmedTime, setConfirmedTime] = useState('');
  const [arrangementNotes, setArrangementNotes] = useState('');

  const [reasonModal, setReasonModal] = useState<null | 'cancelled' | 'unavailable'>(
    null
  );
  const [reasonText, setReasonText] = useState('');
  const [modalError, setModalError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!requestId) return;
    setLoading(true);
    setError(null);
    try {
      const [tr, hist] = await Promise.all([
        ashaApi.getTransportRequest(requestId),
        ashaApi.getTransportHistory(requestId),
      ]);
      setItem(tr);
      setHistory(hist);
      setProviderName(tr.provider_name ?? '');
      setContactPerson(tr.contact_person ?? '');
      setContactPhone(tr.contact_phone ?? '');
      setConfirmedTime(tr.confirmed_pickup_time ?? '');
      setArrangementNotes(tr.arrangement_notes ?? '');
    } catch (err) {
      setError(extractApiError(err, 'Failed to load transport request'));
    } finally {
      setLoading(false);
    }
  }, [requestId]);

  useEffect(() => {
    void load();
  }, [load]);

  const updateStatus = async (
    nextStatus: TransportStatus,
    extra?: { includeDetails?: boolean; reason?: string }
  ) => {
    if (!requestId) return;
    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await ashaApi.updateTransportRequest(requestId, {
        status: nextStatus,
        ...(extra?.includeDetails
          ? {
              provider_name: providerName.trim() || undefined,
              contact_person: contactPerson.trim() || undefined,
              contact_phone: contactPhone.trim() || undefined,
              confirmed_pickup_time: confirmedTime.trim() || undefined,
              arrangement_notes: arrangementNotes.trim() || undefined,
            }
          : {}),
        ...(extra?.reason ? { cancellation_reason: extra.reason } : {}),
      });
      setItem(updated);
      setHistory(await ashaApi.getTransportHistory(requestId));
      setSuccessMsg(`Transport status updated to ${nextStatus.replace(/_/g, ' ')}.`);
    } catch (err) {
      setError(extractApiError(err, 'Failed to update transport request'));
    } finally {
      setSaving(false);
    }
  };

  const handleReasonSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reasonModal) return;
    if (reasonText.trim().length < 5) {
      setModalError('Please enter an explanation (at least 5 characters).');
      return;
    }
    setModalError(null);
    await updateStatus(reasonModal, { reason: reasonText.trim() });
    setReasonModal(null);
    setReasonText('');
  };

  if (loading) return <LoadingState message="Loading transport request..." />;
  if (!item) {
    return (
      <EmptyState
        title="Transport request not found"
        description={error ?? 'This transport request is unavailable.'}
      />
    );
  }

  const isClosed = [
    'completed',
    'cancelled',
    'unavailable',
    'transport_unavailable',
  ].includes(item.status);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            onClick={() => navigate('/asha/transport')}
            className="px-3 py-2"
          >
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-semibold text-teal-700">
                {item.referral_code}
              </span>
              <StatusBadge status={item.status} />
              <StatusBadge status={item.priority.toLowerCase()} />
            </div>
            <h1 className="text-xl font-bold text-slate-900">
              {item.patient_name} → {item.destination_hospital_name}
            </h1>
          </div>
        </div>
        <Button variant="outline" onClick={() => void load()}>
          <RefreshCw className="h-4 w-4" />
          <span>Refresh</span>
        </Button>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}
      {successMsg && (
        <Alert
          type="success"
          message={successMsg}
          onDismiss={() => setSuccessMsg(null)}
        />
      )}

      {!isClosed && (
        <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          {(item.status === 'requested' || item.status === 'required') && (
            <Button
              variant="outline"
              disabled={saving}
              onClick={() => void updateStatus('contacting_provider')}
            >
              <Truck className="h-4 w-4 text-sky-600" />
              <span>Contacting Provider</span>
            </Button>
          )}
          {['requested', 'required', 'contacting_provider'].includes(item.status) && (
            <Button
              variant="secondary"
              disabled={saving}
              onClick={() => void updateStatus('arranged', { includeDetails: true })}
            >
              <CheckCircle2 className="h-4 w-4" />
              <span>Mark Transport Arranged</span>
            </Button>
          )}
          {['arranged', 'transport_arranged'].includes(item.status) && (
            <Button
              variant="outline"
              disabled={saving}
              onClick={() => void updateStatus('patient_informed')}
            >
              <Phone className="h-4 w-4 text-teal-600" />
              <span>Mark Patient Informed</span>
            </Button>
          )}
          {['arranged', 'transport_arranged', 'patient_informed'].includes(
            item.status
          ) && (
            <Button
              disabled={saving}
              onClick={() => void updateStatus('completed')}
            >
              <CheckCircle2 className="h-4 w-4" />
              <span>Mark Journey Completed</span>
            </Button>
          )}
          <Button
            variant="outline"
            disabled={saving}
            onClick={() => {
              setModalError(null);
              setReasonText('');
              setReasonModal('unavailable');
            }}
          >
            <span>Mark Unavailable</span>
          </Button>
          <Button
            variant="outline"
            className="border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100"
            disabled={saving}
            onClick={() => {
              setModalError(null);
              setReasonText('');
              setReasonModal('cancelled');
            }}
          >
            <XCircle className="h-4 w-4" />
            <span>Cancel</span>
          </Button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3 text-sm">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Trip Details
            </h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <p className="text-xs text-slate-500">Pickup Location</p>
                <p className="inline-flex items-center gap-1 font-medium text-slate-900">
                  <MapPin className="h-3.5 w-3.5 text-teal-600" />
                  {item.pickup_location ?? '—'}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Destination Hospital</p>
                <p className="font-medium text-slate-900">
                  {item.destination_hospital_name}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Required Date & Time</p>
                <p className="text-slate-800">
                  {item.required_date ?? '—'} {item.preferred_time ?? ''}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Requirement</p>
                <p className="text-slate-800">
                  {item.transport_requirement ?? 'General transport'}
                </p>
              </div>
            </div>
            {item.cancellation_reason && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                <p className="font-semibold">Reason / Explanation</p>
                <p className="mt-0.5">{item.cancellation_reason}</p>
              </div>
            )}
          </div>

          {/* Provider / Arrangement Form */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void updateStatus(item.status, { includeDetails: true });
            }}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4"
          >
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Verified Arrangement Details
            </h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Transport Provider / Type
                </label>
                <input
                  type="text"
                  value={providerName}
                  onChange={(e) => setProviderName(e.target.value)}
                  placeholder="e.g. Panchayat Volunteer Auto / Community Van"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Contact Person
                </label>
                <input
                  type="text"
                  value={contactPerson}
                  onChange={(e) => setContactPerson(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Contact Number
                </label>
                <input
                  type="text"
                  value={contactPhone}
                  onChange={(e) => setContactPhone(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Confirmed Pickup Time
                </label>
                <input
                  type="text"
                  value={confirmedTime}
                  onChange={(e) => setConfirmedTime(e.target.value)}
                  placeholder="e.g. 08:30 AM"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Arrangement Notes
              </label>
              <textarea
                rows={2}
                value={arrangementNotes}
                onChange={(e) => setArrangementNotes(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            {!isClosed && (
              <div className="flex justify-end">
                <Button type="submit" variant="outline" isLoading={saving}>
                  Save Arrangement Details
                </Button>
              </div>
            )}
          </form>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Coordination History
          </h2>
          <ol className="mt-4 space-y-4 border-l-2 border-slate-200 pl-4">
            {history.map((h) => (
              <li key={h.id} className="relative">
                <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-teal-600 ring-4 ring-white" />
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={h.to_status} />
                  <span className="text-[11px] text-slate-400">
                    {new Date(h.created_at).toLocaleString()}
                  </span>
                </div>
                {h.notes && (
                  <p className="mt-1 text-xs text-slate-600">{h.notes}</p>
                )}
              </li>
            ))}
          </ol>
        </div>
      </div>

      <Modal
        open={reasonModal !== null}
        onClose={() => {
          if (!saving) setReasonModal(null);
        }}
        title={
          reasonModal === 'cancelled'
            ? 'Cancel Transport Request'
            : 'Mark Transport Unavailable'
        }
      >
        <form onSubmit={handleReasonSubmit} className="space-y-4">
          {modalError && (
            <Alert
              type="error"
              message={modalError}
              onDismiss={() => setModalError(null)}
            />
          )}
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              {reasonModal === 'cancelled'
                ? 'Cancellation Reason *'
                : 'Explanation *'}
            </label>
            <textarea
              required
              rows={3}
              value={reasonText}
              onChange={(e) => setReasonText(e.target.value)}
              placeholder="Provide a clear reason for the record and hospital..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={saving}
              onClick={() => setReasonModal(null)}
            >
              Close
            </Button>
            <Button
              type="submit"
              variant="outline"
              className="border-rose-300 bg-rose-600 text-white hover:bg-rose-700"
              isLoading={saving}
            >
              Confirm
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
