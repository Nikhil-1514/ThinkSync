import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, ExternalLink, RefreshCw, Save } from 'lucide-react';
import { ashaApi } from '../../api/asha';
import { extractApiError } from '../../api/client';
import type {
  SchemeApplicationStatus,
  SchemeAssistanceCase,
  SchemeAssistanceHistoryItem,
  SchemeDocumentChecklistItem,
} from '../../types/asha';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { StatusBadge } from '../../components/ui/StatusBadge';

const STATUS_OPTIONS: Array<{ value: SchemeApplicationStatus; label: string }> = [
  { value: 'recommended', label: 'MediBridge: Recommended' },
  { value: 'discussed_with_patient', label: 'MediBridge: Discussed with Patient' },
  { value: 'patient_interested', label: 'MediBridge: Patient Interested' },
  { value: 'documents_pending', label: 'MediBridge: Documents Pending' },
  { value: 'documents_required', label: 'MediBridge: Documents Required' },
  { value: 'documents_collected', label: 'MediBridge: Documents Collected' },
  { value: 'ready_for_application', label: 'MediBridge: Ready for Application' },
  { value: 'in_progress', label: 'MediBridge: In Progress' },
  { value: 'application_submitted_externally', label: 'External: Submitted to Authority' },
  { value: 'under_official_review', label: 'External: Under Official Review' },
  { value: 'approved', label: 'Authority: Approved' },
  { value: 'rejected', label: 'Authority: Rejected' },
  { value: 'assistance_completed', label: 'MediBridge: Assistance Completed' },
  { value: 'withdrawn', label: 'MediBridge: Withdrawn' },
];

export const AshaSchemeDetailPage: React.FC = () => {
  const { caseId } = useParams<{ caseId: string }>();
  const navigate = useNavigate();

  const [item, setItem] = useState<SchemeAssistanceCase | null>(null);
  const [history, setHistory] = useState<SchemeAssistanceHistoryItem[]>([]);
  const [checklist, setChecklist] = useState<SchemeDocumentChecklistItem[]>([]);
  const [statusVal, setStatusVal] =
    useState<SchemeApplicationStatus>('documents_required');
  const [notes, setNotes] = useState('');

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    try {
      const [c, hist] = await Promise.all([
        ashaApi.getSchemeAssistance(caseId),
        ashaApi.getSchemeAssistanceHistory(caseId),
      ]);
      setItem(c);
      setHistory(hist);
      setChecklist(c.document_checklist);
      setStatusVal(c.status);
      setNotes(c.notes ?? '');
    } catch (err) {
      setError(extractApiError(err, 'Failed to load scheme assistance case'));
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSaveDocuments = async () => {
    if (!caseId) return;
    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await ashaApi.updateSchemeDocuments(caseId, {
        document_checklist: checklist,
      });
      setItem(updated);
      setHistory(await ashaApi.getSchemeAssistanceHistory(caseId));
      setSuccessMsg('Document collection checklist saved.');
    } catch (err) {
      setError(extractApiError(err, 'Failed to update documents'));
    } finally {
      setSaving(false);
    }
  };

  const handleUpdateStatus = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!caseId) return;
    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await ashaApi.updateSchemeAssistance(caseId, {
        status: statusVal,
        notes: notes.trim() || undefined,
      });
      setItem(updated);
      setHistory(await ashaApi.getSchemeAssistanceHistory(caseId));
      setSuccessMsg('Scheme assistance progress updated.');
    } catch (err) {
      setError(extractApiError(err, 'Failed to update scheme status'));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState message="Loading scheme assistance case..." />;
  if (!item) {
    return (
      <EmptyState
        title="Case not found"
        description={error ?? 'This scheme assistance case is unavailable.'}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            onClick={() => navigate('/asha/schemes')}
            className="px-3 py-2"
          >
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-semibold text-teal-700">
                {item.referral_code} · {item.scheme_code}
              </span>
              <StatusBadge status={item.status} />
            </div>
            <h1 className="text-xl font-bold text-slate-900">
              {item.patient_name} — {item.scheme_name}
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

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          {/* Document Collection Checklist */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
                Required Documents Checklist
              </h2>
              <Button
                variant="outline"
                isLoading={saving}
                onClick={() => void handleSaveDocuments()}
                className="px-3 py-1.5 text-xs"
              >
                <Save className="h-3.5 w-3.5" />
                <span>Save Checklist</span>
              </Button>
            </div>
            <div className="space-y-2">
              {checklist.map((doc, idx) => (
                <label
                  key={doc.name}
                  className={`flex cursor-pointer items-center justify-between rounded-xl border px-3.5 py-2.5 text-sm ${
                    doc.collected
                      ? 'border-emerald-200 bg-emerald-50/50 text-emerald-900'
                      : 'border-slate-200 bg-white text-slate-800'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <input
                      type="checkbox"
                      checked={doc.collected}
                      onChange={(e) => {
                        const next = [...checklist];
                        next[idx] = { ...doc, collected: e.target.checked };
                        setChecklist(next);
                      }}
                      className="h-4 w-4 rounded border-slate-300 text-teal-600"
                    />
                    <span>{doc.name}</span>
                  </span>
                  <span className="text-xs font-medium">
                    {doc.collected ? 'Collected' : 'Pending'}
                  </span>
                </label>
              ))}
            </div>
          </div>

          {/* Update Status Form */}
          <form
            onSubmit={handleUpdateStatus}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4"
          >
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Update Assistance Progress
            </h2>
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Assistance Status
              </label>
              <select
                value={statusVal}
                onChange={(e) =>
                  setStatusVal(e.target.value as SchemeApplicationStatus)
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {STATUS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Progress Notes
              </label>
              <textarea
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Record verified updates from Ayushman Mitra / official authority..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end">
              <Button type="submit" isLoading={saving}>
                Update Progress
              </Button>
            </div>
          </form>
        </div>

        <div className="space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-2 text-xs">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Case Details
            </h2>
            <p>
              <span className="text-slate-500">Hospital:</span>{' '}
              <span className="font-medium text-slate-900">{item.hospital_name}</span>
            </p>
            <p>
              <span className="text-slate-500">ASHA Coordinator:</span>{' '}
              <span className="font-medium text-slate-900">{item.assisted_by_name}</span>
            </p>
            {item.assistance_required && (
              <p>
                <span className="text-slate-500">Assistance Needed:</span>{' '}
                {item.assistance_required}
              </p>
            )}
            <a
              href={item.official_source_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 pt-1 font-semibold text-sky-700 hover:underline"
            >
              <span>Official Scheme Portal</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Progress History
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
      </div>
    </div>
  );
};
