import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  CheckCircle2,
  ClipboardList,
  ExternalLink,
  FileCheck2,
  HeartHandshake,
  Info,
  Plus,
  RefreshCw,
} from 'lucide-react';
import { ashaApi } from '../../api/asha';
import { extractApiError } from '../../api/client';
import type {
  AshaAssignmentSummary,
  GovernmentSchemeItem,
  SchemeApplicationStatus,
  SchemeAssistanceListResponse,
} from '../../types/asha';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DashboardCard } from '../../components/ui/DashboardCard';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { Modal } from '../../components/ui/Modal';
import { SearchableSelect } from '../../components/ui/SearchableSelect';
import { SearchInput } from '../../components/ui/SearchInput';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const AshaSchemesPage: React.FC = () => {
  const navigate = useNavigate();

  const [schemes, setSchemes] = useState<GovernmentSchemeItem[]>([]);
  const [casesData, setCasesData] = useState<SchemeAssistanceListResponse | null>(null);
  const [assignments, setAssignments] = useState<AshaAssignmentSummary[]>([]);

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Create Assistance Case Modal
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedReferralId, setSelectedReferralId] = useState('');
  const [selectedSchemeId, setSelectedSchemeId] = useState('');
  const [assistanceRequired, setAssistanceRequired] = useState('');
  const [caseNotes, setCaseNotes] = useState('');
  const [initialStatus, setInitialStatus] =
    useState<SchemeApplicationStatus>('documents_required');
  const [modalError, setModalError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [schemeList, caseRes, activeAssigns] = await Promise.all([
        ashaApi.listSchemes({
          search: search.trim() || undefined,
          category: categoryFilter || undefined,
        }),
        ashaApi.listSchemeAssistance(),
        ashaApi.listAssignments('active'),
      ]);
      setSchemes(schemeList);
      setCasesData(caseRes);
      setAssignments(activeAssigns);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load government schemes'));
    } finally {
      setLoading(false);
    }
  }, [categoryFilter, search]);

  useEffect(() => {
    const t = setTimeout(() => void load(), 200);
    return () => clearTimeout(t);
  }, [load]);

  const openCreateModal = (preselectedSchemeId?: string) => {
    setSelectedSchemeId(preselectedSchemeId ?? (schemes[0]?.id ?? ''));
    setSelectedReferralId('');
    setAssistanceRequired('');
    setCaseNotes('');
    setInitialStatus('documents_required');
    setModalError(null);
    setModalOpen(true);
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedReferralId) {
      setModalError('Please select an assigned patient.');
      return;
    }
    if (!selectedSchemeId) {
      setModalError('Please select a government scheme.');
      return;
    }
    setSubmitting(true);
    setModalError(null);
    setSuccessMsg(null);
    try {
      const created = await ashaApi.createSchemeAssistance({
        referral_id: selectedReferralId,
        scheme_id: selectedSchemeId,
        assistance_required: assistanceRequired.trim() || undefined,
        notes: caseNotes.trim() || undefined,
        status: initialStatus,
      });
      setModalOpen(false);
      setSuccessMsg(`Created scheme assistance case for ${created.patient_name}.`);
      await load();
    } catch (err) {
      setModalError(extractApiError(err, 'Failed to create assistance case'));
    } finally {
      setSubmitting(false);
    }
  };

  const metrics = casesData?.metrics;
  const cases = casesData?.cases ?? [];
  const categories = Array.from(
    new Set(schemes.map((s) => s.category).filter(Boolean) as string[])
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Government Scheme Assistance
          </h1>
          <p className="text-sm text-slate-500">
            Verified scheme directory, document collection tracking, and patient facilitation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => void load()}>
            <RefreshCw className="h-4 w-4" />
            <span>Refresh</span>
          </Button>
          <Button onClick={() => openCreateModal()} disabled={assignments.length === 0}>
            <Plus className="h-4 w-4" />
            <span>New Assistance Case</span>
          </Button>
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
        <p>
          MediBridge provides verified official scheme information to support ASHA facilitation.
          It does not submit government applications directly or automatically determine patient eligibility.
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
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <DashboardCard
            title="Total Cases"
            value={metrics.total_cases}
            icon={HeartHandshake}
            tone="blue"
          />
          <DashboardCard
            title="Pending Documents"
            value={metrics.pending_documents}
            icon={FileCheck2}
            tone="amber"
          />
          <DashboardCard
            title="In Progress"
            value={metrics.in_progress}
            icon={ClipboardList}
            tone="indigo"
          />
          <DashboardCard
            title="Completed"
            value={metrics.completed}
            icon={CheckCircle2}
            tone="emerald"
          />
        </div>
      )}

      {/* My Assistance Cases */}
      <div className="space-y-3">
        <h2 className="text-base font-semibold text-slate-900">
          My Scheme Assistance Cases ({cases.length})
        </h2>
        {loading ? (
          <LoadingState message="Loading scheme assistance cases..." />
        ) : cases.length === 0 ? (
          <EmptyState
            title="No scheme assistance cases yet"
            description="Select an assigned patient and a verified scheme below to start tracking documents and progress."
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {cases.map((c) => {
              const collected = c.document_checklist.filter((d) => d.collected).length;
              return (
                <div
                  key={c.id}
                  onClick={() => navigate(`/asha/schemes/${c.id}`)}
                  className="cursor-pointer rounded-2xl border border-slate-200 bg-white p-4 shadow-xs transition hover:border-teal-300"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-mono text-xs font-semibold text-teal-700">
                        {c.referral_code} · {c.scheme_code}
                      </p>
                      <h3 className="mt-0.5 text-sm font-bold text-slate-900">
                        {c.patient_name}{' '}
                        <span className="font-mono text-xs font-normal text-slate-500">
                          ({c.patient_code})
                        </span>
                      </h3>
                      <p className="text-xs text-slate-600">{c.scheme_name}</p>
                    </div>
                    <StatusBadge status={c.status} />
                  </div>
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 text-xs text-slate-500">
                    <span>
                      Documents: {collected}/{c.document_checklist.length} collected
                    </span>
                    <span>Updated {new Date(c.updated_at).toLocaleDateString()}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Verified Scheme Directory */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-slate-900">
            Verified Government Scheme Directory ({schemes.length})
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            <SearchInput
              value={search}
              onChange={setSearch}
              placeholder="Search schemes or benefits..."
              className="w-full sm:w-64"
            />
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
            >
              <option value="">All Categories</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {schemes.map((s) => (
            <div
              key={s.id}
              className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
            >
              <div className="space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <span className="inline-block rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-teal-800">
                      {s.category ?? 'Healthcare'} · {s.state_scope ?? 'India'}
                    </span>
                    <h3 className="mt-1 text-base font-bold text-slate-900">
                      {s.name}
                    </h3>
                    {s.authority && (
                      <p className="text-xs text-slate-500">{s.authority}</p>
                    )}
                  </div>
                </div>
                <p className="text-xs text-slate-700">{s.description}</p>
                {s.benefits_summary && (
                  <p className="text-xs text-slate-700">
                    <span className="font-semibold">Benefits:</span> {s.benefits_summary}
                  </p>
                )}
                <p className="text-xs text-slate-600">
                  <span className="font-semibold">General Eligibility:</span>{' '}
                  {s.eligibility_summary}
                </p>
                <div className="flex flex-wrap gap-1">
                  {s.required_documents.map((doc) => (
                    <span
                      key={doc}
                      className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] text-slate-700"
                    >
                      {doc}
                    </span>
                  ))}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs">
                <a
                  href={s.official_source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-medium text-sky-700 hover:underline"
                >
                  <span>{s.official_source_name}</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
                <Button
                  variant="outline"
                  className="px-3 py-1.5 text-xs"
                  disabled={assignments.length === 0}
                  onClick={() => openCreateModal(s.id)}
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Assist Assigned Patient</span>
                </Button>
              </div>
            </div>
          ))}
        </div>
      </div>

      <Modal
        open={modalOpen}
        onClose={() => {
          if (!submitting) setModalOpen(false);
        }}
        title="New Government Scheme Assistance Case"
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
            onChange={setSelectedReferralId}
            options={assignments.map((a) => ({
              value: a.referral_id,
              label: `${a.patient_name} (${a.patient_code})`,
              sublabel: `${a.referral_code} · ${a.hospital_name}`,
              searchText: `${a.patient_name} ${a.patient_code} ${a.referral_code}`,
            }))}
          />
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Government Scheme *
            </label>
            <select
              required
              value={selectedSchemeId}
              onChange={(e) => setSelectedSchemeId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {schemes.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.code})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Initial Status
            </label>
            <select
              value={initialStatus}
              onChange={(e) =>
                setInitialStatus(e.target.value as SchemeApplicationStatus)
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="not_started">Not Started</option>
              <option value="documents_required">Documents Required</option>
              <option value="in_progress">In Progress</option>
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Assistance Required (Optional)
            </label>
            <input
              type="text"
              value={assistanceRequired}
              onChange={(e) => setAssistanceRequired(e.target.value)}
              placeholder="e.g. Help collect ration card and guide family to Ayushman Mitra desk"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Notes (Optional)
            </label>
            <textarea
              rows={2}
              value={caseNotes}
              onChange={(e) => setCaseNotes(e.target.value)}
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
              Create Case
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
