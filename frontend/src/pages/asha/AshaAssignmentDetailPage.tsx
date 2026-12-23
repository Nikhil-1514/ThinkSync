import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  ExternalLink,
  HeartHandshake,
  MapPin,
  Phone,
  PhoneCall,
  PlayCircle,
  Plus,
  RefreshCw,
  XCircle,
} from 'lucide-react';
import { ashaApi } from '../../api/asha';
import { extractApiError } from '../../api/client';
import type {
  AshaAssignmentDetail,
  PatientEligibilityInfo,
  SuggestedSchemeItem,
} from '../../types/asha';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { Modal } from '../../components/ui/Modal';
import { StatusBadge } from '../../components/ui/StatusBadge';

type ActionModal = null | 'decline' | 'contacted' | 'start' | 'followup' | 'complete';

export const AshaAssignmentDetailPage: React.FC = () => {
  const { assignmentId } = useParams<{ assignmentId: string }>();
  const navigate = useNavigate();

  const [assignment, setAssignment] = useState<AshaAssignmentDetail | null>(null);
  const [suggestedSchemes, setSuggestedSchemes] = useState<SuggestedSchemeItem[]>([]);
  const [schemeFilter, setSchemeFilter] = useState<
    'all' | 'central' | 'ap' | 'health' | 'maternal_child' | 'social' | 'needs_info'
  >('all');
  const [eligibilityModalOpen, setEligibilityModalOpen] = useState(false);
  const [eligInfo, setEligInfo] = useState<PatientEligibilityInfo>({
    has_ration_card: null,
    ration_card_type: '',
    is_bpl: null,
    bpl_verified: false,
    is_pregnant_or_lactating: null,
    pregnancy_registered: null,
    has_disability: null,
    disability_certificate_available: null,
    is_tb_notified: null,
    has_chronic_severe_condition: null,
    residence_type: 'Rural',
    consent_confirmed: false,
    notes: '',
  });
  const [eligError, setEligError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [modal, setModal] = useState<ActionModal>(null);
  const [modalError, setModalError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [reasonOrSummary, setReasonOrSummary] = useState('');
  const [patientResponse, setPatientResponse] = useState('');
  const [notes, setNotes] = useState('');
  const [nextFollowupDate, setNextFollowupDate] = useState('');

  const load = useCallback(async () => {
    if (!assignmentId) return;
    setLoading(true);
    setError(null);
    try {
      const [res, schemesRes, eligRes] = await Promise.all([
        ashaApi.getAssignment(assignmentId),
        ashaApi.getSuggestedSchemes(assignmentId),
        ashaApi.getEligibilityInfo(assignmentId),
      ]);
      setAssignment(res);
      setSuggestedSchemes(schemesRes);
      setEligInfo(eligRes);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load assignment details'));
    } finally {
      setLoading(false);
    }
  }, [assignmentId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleAccept = async () => {
    if (!assignmentId) return;
    setSubmitting(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await ashaApi.acceptAssignment(assignmentId);
      setAssignment(updated);
      setSuccessMsg('Assignment accepted. You can now contact the patient.');
    } catch (err) {
      setError(extractApiError(err, 'Failed to accept assignment'));
    } finally {
      setSubmitting(false);
    }
  };

  const openModal = (type: ActionModal) => {
    setModal(type);
    setModalError(null);
    setReasonOrSummary('');
    setPatientResponse('');
    setNotes('');
    setNextFollowupDate('');
  };

  const handleModalSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignmentId || !modal) return;
    setModalError(null);
    setSuccessMsg(null);

    if (
      (modal === 'decline' || modal === 'followup' || modal === 'complete') &&
      reasonOrSummary.trim().length < 5
    ) {
      setModalError('Please enter at least 5 characters.');
      return;
    }

    setSubmitting(true);
    try {
      let updated: AshaAssignmentDetail;
      if (modal === 'decline') {
        updated = await ashaApi.declineAssignment(
          assignmentId,
          reasonOrSummary.trim()
        );
        setSuccessMsg('Assignment declined. The hospital has been notified to reassign.');
      } else if (modal === 'contacted') {
        updated = await ashaApi.markContacted(assignmentId, {
          patient_response: patientResponse.trim() || undefined,
          notes: notes.trim() || undefined,
        });
        setSuccessMsg('Marked patient as contacted.');
      } else if (modal === 'start') {
        updated = await ashaApi.startCoordination(assignmentId, notes.trim());
        setSuccessMsg('Coordination marked as in progress.');
      } else if (modal === 'followup') {
        updated = await ashaApi.requestFollowup(assignmentId, {
          description: reasonOrSummary.trim(),
          next_followup_at: nextFollowupDate
            ? new Date(nextFollowupDate).toISOString()
            : undefined,
        });
        setSuccessMsg('Follow-up recorded and hospital notified.');
      } else {
        updated = await ashaApi.completeAssignment(
          assignmentId,
          reasonOrSummary.trim()
        );
        setSuccessMsg('Assignment completed and hospital notified.');
      }
      setAssignment(updated);
      setModal(null);
    } catch (err) {
      setModalError(extractApiError(err, 'Failed to update assignment'));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState message="Loading assignment details..." />;
  if (!assignment) {
    return (
      <EmptyState
        title="Assignment not found"
        description={error ?? 'This assignment is unavailable or not assigned to you.'}
      />
    );
  }

  const st = assignment.assignment_status;
  const active = assignment.is_active;
  const canAcceptOrDecline = active && st === 'assigned';
  const canMarkContacted =
    active && ['accepted', 'in_progress', 'follow_up_required'].includes(st);
  const canStart =
    active && ['accepted', 'patient_contacted', 'follow_up_required'].includes(st);
  const canFollowup =
    active && ['accepted', 'patient_contacted', 'in_progress'].includes(st);
  const canComplete =
    active &&
    ['accepted', 'patient_contacted', 'in_progress', 'follow_up_required'].includes(
      st
    );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            onClick={() => navigate('/asha/assignments')}
            className="px-3 py-2"
          >
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-semibold text-teal-700">
                {assignment.referral_code}
              </span>
              <StatusBadge status={assignment.assignment_status} />
              <StatusBadge status={assignment.priority.toLowerCase()} />
            </div>
            <h1 className="text-xl font-bold text-slate-900">
              {assignment.patient_name} ({assignment.patient_code})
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

      {/* Action Bar */}
      {active && (
        <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          {canAcceptOrDecline && (
            <>
              <Button disabled={submitting} onClick={() => void handleAccept()}>
                <CheckCircle2 className="h-4 w-4" />
                <span>Accept Assignment</span>
              </Button>
              <Button
                variant="outline"
                className="border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100"
                disabled={submitting}
                onClick={() => openModal('decline')}
              >
                <XCircle className="h-4 w-4" />
                <span>Decline Assignment</span>
              </Button>
            </>
          )}
          {canMarkContacted && (
            <Button
              variant="secondary"
              disabled={submitting}
              onClick={() => openModal('contacted')}
            >
              <PhoneCall className="h-4 w-4" />
              <span>Mark Patient Contacted</span>
            </Button>
          )}
          {canStart && (
            <Button
              variant="outline"
              disabled={submitting}
              onClick={() => openModal('start')}
            >
              <PlayCircle className="h-4 w-4 text-teal-600" />
              <span>Start Coordination</span>
            </Button>
          )}
          {canFollowup && (
            <Button
              variant="outline"
              disabled={submitting}
              onClick={() => openModal('followup')}
            >
              <ClipboardCheck className="h-4 w-4 text-amber-600" />
              <span>Request Follow-up</span>
            </Button>
          )}
          {canComplete && (
            <Button disabled={submitting} onClick={() => openModal('complete')}>
              <CheckCircle2 className="h-4 w-4" />
              <span>Complete Assignment</span>
            </Button>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          {/* Assistance Task Card */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Requested Community Assistance
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {assignment.assistance_categories.map((cat) => (
                <span
                  key={cat}
                  className="rounded-full bg-teal-50 px-2.5 py-1 text-xs font-medium text-teal-800"
                >
                  {cat}
                </span>
              ))}
            </div>
            {assignment.assistance_description && (
              <div>
                <p className="text-xs font-medium text-slate-500">Description</p>
                <p className="mt-1 text-sm text-slate-800">
                  {assignment.assistance_description}
                </p>
              </div>
            )}
            {assignment.notes && (
              <div className="rounded-xl border border-teal-100 bg-teal-50/50 p-3">
                <p className="text-xs font-semibold text-teal-900">
                  Hospital Instructions
                </p>
                <p className="mt-1 text-sm text-teal-800">{assignment.notes}</p>
              </div>
            )}
            {assignment.cancellation_reason && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                <p className="font-semibold">Decline / Cancellation Reason</p>
                <p className="mt-0.5">{assignment.cancellation_reason}</p>
              </div>
            )}
          </div>

          {/* Patient & Location Card (Minimum Necessary Info) */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Permitted Patient & Location Details
            </h2>
            <div className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
              <div>
                <p className="text-xs text-slate-500">Patient</p>
                <p className="font-semibold text-slate-900">
                  {assignment.patient_name} ({assignment.patient_code})
                </p>
                <p className="text-xs text-slate-600">
                  {assignment.patient_age_years
                    ? `${assignment.patient_age_years} yrs`
                    : ''}
                  {assignment.patient_gender ? ` · ${assignment.patient_gender}` : ''}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Phone</p>
                <p className="inline-flex items-center gap-1.5 font-medium text-slate-900">
                  <Phone className="h-3.5 w-3.5 text-teal-600" />
                  {assignment.patient_phone ?? 'Not provided'}
                </p>
              </div>
              <div className="sm:col-span-2">
                <p className="text-xs text-slate-500">Service Area / Address</p>
                <p className="inline-flex items-center gap-1.5 text-slate-800">
                  <MapPin className="h-3.5 w-3.5 text-teal-600 shrink-0" />
                  {[
                    assignment.patient_address,
                    assignment.service_village,
                    assignment.service_mandal,
                    assignment.service_district,
                  ]
                    .filter(Boolean)
                    .join(', ') || 'Not specified'}
                </p>
              </div>
            </div>
          </div>

          {/* Follow-up & Outreach Log */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Outreach & Follow-up Log
            </h2>
            {assignment.followups.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">
                No outreach or follow-up entries recorded yet.
              </p>
            ) : (
              <div className="mt-3 space-y-3">
                {assignment.followups.map((f) => (
                  <div
                    key={f.id}
                    className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <StatusBadge status={f.contact_status} />
                      <span className="text-slate-400">
                        {new Date(f.contacted_at).toLocaleString()}
                      </span>
                    </div>
                    {f.patient_response && (
                      <p className="mt-1.5 text-slate-700">
                        <span className="font-semibold">Patient Response:</span>{' '}
                        {f.patient_response}
                      </p>
                    )}
                    {f.notes && <p className="mt-1 text-slate-700">{f.notes}</p>}
                    {f.next_followup_at && (
                      <p className="mt-1 font-medium text-teal-700">
                        Next follow-up:{' '}
                        {new Date(f.next_followup_at).toLocaleDateString()}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Suggested Government Schemes (Advisory Intelligence) */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <HeartHandshake className="h-4 w-4 text-teal-600" />
                <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
                  Government Scheme Intelligence (Advisory)
                </h2>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  className="px-2.5 py-1 text-xs"
                  onClick={() => {
                    setEligError(null);
                    setEligibilityModalOpen(true);
                  }}
                >
                  Record Eligibility Info
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  className="px-2.5 py-1 text-xs"
                  disabled={submitting}
                  onClick={async () => {
                    if (!assignmentId) return;
                    setSubmitting(true);
                    try {
                      setSuggestedSchemes(
                        await ashaApi.refreshSchemeMatches(assignmentId)
                      );
                    } finally {
                      setSubmitting(false);
                    }
                  }}
                >
                  <RefreshCw className="h-3 w-3" />
                  <span>Refresh Matches</span>
                </Button>
              </div>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  { id: 'all', label: 'All Schemes' },
                  { id: 'central', label: 'Central' },
                  { id: 'ap', label: 'Andhra Pradesh' },
                  { id: 'health', label: 'Health Insurance' },
                  { id: 'maternal_child', label: 'Maternal & Child' },
                  { id: 'social', label: 'Social Welfare' },
                  { id: 'needs_info', label: 'Needs Info / Verification' },
                ] as const
              ).map((tab) => (
                <Button
                  key={tab.id}
                  type="button"
                  variant={schemeFilter === tab.id ? 'primary' : 'outline'}
                  className="px-2.5 py-1 text-xs"
                  onClick={() => setSchemeFilter(tab.id)}
                >
                  {tab.label}
                </Button>
              ))}
            </div>

            {(() => {
              const filtered = suggestedSchemes.filter((item) => {
                const j = (item.scheme.jurisdiction ?? '').toLowerCase();
                const cat = (item.scheme.category ?? '').toLowerCase();
                if (schemeFilter === 'central') return j === 'central';
                if (schemeFilter === 'ap') return j === 'andhra pradesh';
                if (schemeFilter === 'health') return cat.includes('insurance');
                if (schemeFilter === 'maternal_child')
                  return cat.includes('maternal') || cat.includes('child');
                if (schemeFilter === 'social')
                  return (
                    cat.includes('senior') ||
                    cat.includes('disability') ||
                    cat.includes('financial')
                  );
                if (schemeFilter === 'needs_info')
                  return item.eligibility_status === 'needs_information';
                return true;
              });

              if (filtered.length === 0) {
                return (
                  <p className="text-xs text-slate-500">
                    No schemes match the selected filter.
                  </p>
                );
              }

              return (
                <div className="space-y-3">
                  {filtered.map((item) => (
                    <div
                      key={item.scheme.id}
                      className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs space-y-2"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="font-semibold text-slate-900">
                              {item.scheme.name}{' '}
                              <span className="font-mono text-[11px] text-teal-700">
                                ({item.scheme.code})
                              </span>
                            </p>
                            <StatusBadge status={item.eligibility_status} />
                          </div>
                          <p className="mt-0.5 text-[11px] text-slate-500">
                            {item.scheme.jurisdiction ?? 'India'} ·{' '}
                            {item.scheme.category} · Verified:{' '}
                            {item.scheme.source_verified_at} ·{' '}
                            <a
                              href={item.scheme.official_source_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-0.5 text-sky-700 hover:underline"
                            >
                              <span>Official Source</span>
                              <ExternalLink className="h-3 w-3" />
                            </a>
                            {item.scheme.official_application_url && (
                              <>
                                {' · '}
                                <a
                                  href={item.scheme.official_application_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-0.5 text-teal-700 hover:underline"
                                >
                                  <span>Official Portal</span>
                                  <ExternalLink className="h-3 w-3" />
                                </a>
                              </>
                            )}
                          </p>
                        </div>
                        <Button
                          type="button"
                          variant="outline"
                          className="px-2.5 py-1 text-xs"
                          disabled={submitting || !assignment.is_active}
                          onClick={async () => {
                            setSubmitting(true);
                            setError(null);
                            try {
                              const created = await ashaApi.createSchemeAssistance({
                                referral_id: assignment.referral_id,
                                scheme_id: item.scheme.id,
                                assistance_required:
                                  item.reasons[0] ?? 'Scheme eligibility & document guidance',
                                status: 'recommended',
                              });
                              navigate(`/asha/schemes/${created.id}`);
                            } catch (err) {
                              setError(
                                extractApiError(err, 'Failed to start scheme assistance')
                              );
                            } finally {
                              setSubmitting(false);
                            }
                          }}
                        >
                          <Plus className="h-3.5 w-3.5" />
                          <span>Start Assistance</span>
                        </Button>
                      </div>

                      {item.is_stale && item.stale_warning && (
                        <div className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-800">
                          {item.stale_warning}
                        </div>
                      )}

                      {item.satisfied_conditions.length > 0 && (
                        <div>
                          <p className="font-semibold text-emerald-800">
                            Conditions Satisfied:
                          </p>
                          <ul className="list-disc pl-4 text-slate-700">
                            {item.satisfied_conditions.map((m) => (
                              <li key={m}>{m}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {item.missing_information.length > 0 && (
                        <div>
                          <p className="font-semibold text-amber-800">
                            Missing Information:
                          </p>
                          <ul className="list-disc pl-4 text-slate-600">
                            {item.missing_information.map((u) => (
                              <li key={u}>{u}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {item.verification_required.length > 0 && (
                        <div>
                          <p className="font-semibold text-sky-800">
                            Requires Official Verification:
                          </p>
                          <ul className="list-disc pl-4 text-slate-600">
                            {item.verification_required.map((v) => (
                              <li key={v}>{v}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {item.unmet_mandatory_conditions.length > 0 && (
                        <div>
                          <p className="font-semibold text-rose-800">
                            Unmet Mandatory Conditions:
                          </p>
                          <ul className="list-disc pl-4 text-rose-700">
                            {item.unmet_mandatory_conditions.map((u) => (
                              <li key={u}>{u}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {item.required_documents.length > 0 && (
                        <div className="flex flex-wrap gap-1 pt-0.5">
                          {item.required_documents.map((d) => (
                            <span
                              key={d}
                              className="rounded bg-white px-2 py-0.5 text-[11px] text-slate-600 border border-slate-200"
                            >
                              {d}
                            </span>
                          ))}
                        </div>
                      )}
                      <p className="text-[11px] italic text-slate-500">
                        {item.advisory_note}
                      </p>
                    </div>
                  ))}
                </div>
              );
            })()}
          </div>

          <Modal
            open={eligibilityModalOpen}
            onClose={() => {
              if (!submitting) setEligibilityModalOpen(false);
            }}
            title="Record Patient Eligibility Information"
          >
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!assignmentId) return;
                if (!eligInfo.consent_confirmed) {
                  setEligError(
                    'Patient consent must be confirmed before recording beneficiary eligibility details.'
                  );
                  return;
                }
                setSubmitting(true);
                setEligError(null);
                try {
                  const saved = await ashaApi.saveEligibilityInfo(
                    assignmentId,
                    eligInfo
                  );
                  setEligInfo(saved);
                  setSuggestedSchemes(
                    await ashaApi.refreshSchemeMatches(assignmentId)
                  );
                  setEligibilityModalOpen(false);
                  setSuccessMsg(
                    'Patient eligibility details saved and scheme matches refreshed.'
                  );
                } catch (err) {
                  setEligError(
                    extractApiError(err, 'Failed to save eligibility details')
                  );
                } finally {
                  setSubmitting(false);
                }
              }}
              className="space-y-3 text-xs"
            >
              {eligError && (
                <Alert
                  type="error"
                  message={eligError}
                  onDismiss={() => setEligError(null)}
                />
              )}
              <p className="rounded-lg border border-sky-200 bg-sky-50 p-2.5 text-sky-900">
                Record only patient-provided eligibility attributes needed for scheme matching.
                Do not enter Aadhaar numbers or bank account numbers here.
              </p>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block font-medium text-slate-700">
                    Ration Card Available
                  </label>
                  <select
                    value={
                      eligInfo.has_ration_card === null ||
                      eligInfo.has_ration_card === undefined
                        ? ''
                        : eligInfo.has_ration_card
                        ? 'yes'
                        : 'no'
                    }
                    onChange={(e) =>
                      setEligInfo((prev) => ({
                        ...prev,
                        has_ration_card:
                          e.target.value === '' ? null : e.target.value === 'yes',
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2"
                  >
                    <option value="">Unknown / Not Recorded</option>
                    <option value="yes">Yes</option>
                    <option value="no">No</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-700">
                    Ration Card Type
                  </label>
                  <select
                    value={eligInfo.ration_card_type ?? ''}
                    onChange={(e) =>
                      setEligInfo((prev) => ({
                        ...prev,
                        ration_card_type: e.target.value || null,
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2"
                  >
                    <option value="">Not Specified</option>
                    <option value="White">White / Rice Card (AP)</option>
                    <option value="Antyodaya">Antyodaya (AAY)</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-700">
                    BPL Household Status
                  </label>
                  <select
                    value={
                      eligInfo.is_bpl === null || eligInfo.is_bpl === undefined
                        ? ''
                        : eligInfo.is_bpl
                        ? 'yes'
                        : 'no'
                    }
                    onChange={(e) =>
                      setEligInfo((prev) => ({
                        ...prev,
                        is_bpl:
                          e.target.value === '' ? null : e.target.value === 'yes',
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2"
                  >
                    <option value="">Unknown / Not Recorded</option>
                    <option value="yes">Yes (Self-reported / Card)</option>
                    <option value="no">No</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-700">
                    Pregnant / Lactating
                  </label>
                  <select
                    value={
                      eligInfo.is_pregnant_or_lactating === null ||
                      eligInfo.is_pregnant_or_lactating === undefined
                        ? ''
                        : eligInfo.is_pregnant_or_lactating
                        ? 'yes'
                        : 'no'
                    }
                    onChange={(e) =>
                      setEligInfo((prev) => ({
                        ...prev,
                        is_pregnant_or_lactating:
                          e.target.value === '' ? null : e.target.value === 'yes',
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2"
                  >
                    <option value="">Unknown / Not Applicable</option>
                    <option value="yes">Yes</option>
                    <option value="no">No</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-700">
                    Disability Status
                  </label>
                  <select
                    value={
                      eligInfo.has_disability === null ||
                      eligInfo.has_disability === undefined
                        ? ''
                        : eligInfo.has_disability
                        ? 'yes'
                        : 'no'
                    }
                    onChange={(e) =>
                      setEligInfo((prev) => ({
                        ...prev,
                        has_disability:
                          e.target.value === '' ? null : e.target.value === 'yes',
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2"
                  >
                    <option value="">Unknown / Not Recorded</option>
                    <option value="yes">Yes</option>
                    <option value="no">No</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-700">
                    TB Ni-kshay Notified
                  </label>
                  <select
                    value={
                      eligInfo.is_tb_notified === null ||
                      eligInfo.is_tb_notified === undefined
                        ? ''
                        : eligInfo.is_tb_notified
                        ? 'yes'
                        : 'no'
                    }
                    onChange={(e) =>
                      setEligInfo((prev) => ({
                        ...prev,
                        is_tb_notified:
                          e.target.value === '' ? null : e.target.value === 'yes',
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2"
                  >
                    <option value="">Unknown / Not Recorded</option>
                    <option value="yes">Yes</option>
                    <option value="no">No</option>
                  </select>
                </div>
              </div>
              <label className="flex items-center gap-2 font-medium text-slate-800">
                <input
                  type="checkbox"
                  checked={eligInfo.bpl_verified}
                  onChange={(e) =>
                    setEligInfo((prev) => ({
                      ...prev,
                      bpl_verified: e.target.checked,
                    }))
                  }
                  className="h-4 w-4 rounded border-slate-300 text-teal-600"
                />
                <span>BPL / Ration Card verified by official document</span>
              </label>
              <label className="flex items-center gap-2 font-medium text-slate-800">
                <input
                  type="checkbox"
                  required
                  checked={eligInfo.consent_confirmed}
                  onChange={(e) =>
                    setEligInfo((prev) => ({
                      ...prev,
                      consent_confirmed: e.target.checked,
                    }))
                  }
                  className="h-4 w-4 rounded border-slate-300 text-teal-600"
                />
                <span>
                  Patient consented to recording this beneficiary eligibility information *
                </span>
              </label>
              <div className="flex justify-end gap-2 pt-2">
                <Button
                  type="button"
                  variant="outline"
                  disabled={submitting}
                  onClick={() => setEligibilityModalOpen(false)}
                >
                  Cancel
                </Button>
                <Button type="submit" isLoading={submitting}>
                  Save & Refresh Matches
                </Button>
              </div>
            </form>
          </Modal>
        </div>

        {/* Right Column: Hospital, Appointment, Timeline */}
        <div className="space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Hospital & Appointment
            </h2>
            <div>
              <p className="text-xs text-slate-500">Receiving Hospital</p>
              <p className="font-semibold text-slate-900">
                {assignment.hospital_name}
              </p>
              <p className="text-xs text-slate-600">
                Department: {assignment.requested_department_name}
              </p>
            </div>
            {assignment.upcoming_appointment ? (
              <div className="rounded-xl border border-teal-100 bg-teal-50 p-3 text-xs">
                <div className="flex items-center gap-1.5 font-semibold text-teal-900">
                  <Calendar className="h-3.5 w-3.5" />
                  <span>Scheduled Appointment</span>
                </div>
                <p className="mt-1 text-teal-800">
                  {assignment.upcoming_appointment.appointment_date} at{' '}
                  {assignment.upcoming_appointment.appointment_time.slice(0, 5)}
                </p>
                {assignment.upcoming_appointment.assigned_doctor_name && (
                  <p className="text-teal-700">
                    Dr. {assignment.upcoming_appointment.assigned_doctor_name}
                  </p>
                )}
                {assignment.upcoming_appointment.instructions && (
                  <p className="mt-1 text-teal-700">
                    {assignment.upcoming_appointment.instructions}
                  </p>
                )}
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                No upcoming appointment scheduled yet.
              </p>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Coordination Timeline
            </h2>
            <ol className="mt-4 space-y-4 border-l-2 border-slate-200 pl-4">
              {assignment.status_history.map((h) => (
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

      <Modal
        open={modal !== null}
        onClose={() => {
          if (!submitting) setModal(null);
        }}
        title={
          modal === 'decline'
            ? 'Decline Assignment'
            : modal === 'contacted'
            ? 'Mark Patient Contacted'
            : modal === 'start'
            ? 'Start Coordination'
            : modal === 'followup'
            ? 'Request Follow-up'
            : 'Complete Assignment'
        }
      >
        <form onSubmit={handleModalSubmit} className="space-y-4">
          {modalError && (
            <Alert
              type="error"
              message={modalError}
              onDismiss={() => setModalError(null)}
            />
          )}

          {modal === 'decline' && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Reason for Declining *
              </label>
              <textarea
                required
                rows={3}
                value={reasonOrSummary}
                onChange={(e) => setReasonOrSummary(e.target.value)}
                placeholder="Explain why you cannot take this assignment so the hospital can reassign..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          {modal === 'contacted' && (
            <>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Patient Response (Optional)
                </label>
                <input
                  type="text"
                  value={patientResponse}
                  onChange={(e) => setPatientResponse(e.target.value)}
                  placeholder="e.g. Agreed to visit, needs transport assistance"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Outreach Notes (Optional)
                </label>
                <textarea
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Summary of call or home visit..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </>
          )}

          {modal === 'start' && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Coordination Notes (Optional)
              </label>
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Initial coordination plan..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          {modal === 'followup' && (
            <>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Follow-up Description *
                </label>
                <textarea
                  required
                  rows={3}
                  value={reasonOrSummary}
                  onChange={(e) => setReasonOrSummary(e.target.value)}
                  placeholder="Describe what follow-up is needed (e.g. unreachable, transport pending)..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Next Follow-up Date (Optional)
                </label>
                <input
                  type="date"
                  value={nextFollowupDate}
                  onChange={(e) => setNextFollowupDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </>
          )}

          {modal === 'complete' && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Completion Summary *
              </label>
              <textarea
                required
                rows={3}
                value={reasonOrSummary}
                onChange={(e) => setReasonOrSummary(e.target.value)}
                placeholder="Summarize the community assistance provided..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="outline"
              disabled={submitting}
              onClick={() => setModal(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant={modal === 'decline' ? 'outline' : 'primary'}
              className={
                modal === 'decline'
                  ? 'border-rose-300 bg-rose-600 text-white hover:bg-rose-700'
                  : ''
              }
              isLoading={submitting}
            >
              {modal === 'decline'
                ? 'Confirm Decline'
                : modal === 'complete'
                ? 'Confirm Completion'
                : 'Save'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
