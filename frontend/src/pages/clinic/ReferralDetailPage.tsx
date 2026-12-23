import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Calendar,
  Download,
  Edit3,
  FileText,
  Printer,
  Send,
  Users,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { clinicApi } from '../../api/clinic';
import { extractApiError } from '../../api/client';
import type { PatientDiagnostics, ReferralDetail } from '../../types/clinic';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const ReferralDetailPage: React.FC = () => {
  const { referralId } = useParams<{ referralId: string }>();
  const navigate = useNavigate();

  const [referral, setReferral] = useState<ReferralDetail | null>(null);
  const [patientDiagnostics, setPatientDiagnostics] =
    useState<PatientDiagnostics>({ reports: [], tests: [], comparisons: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // More-info response state
  const [responseNotes, setResponseNotes] = useState('');
  const [extraReportIds, setExtraReportIds] = useState<string[]>([]);
  const [extraTestIds, setExtraTestIds] = useState<string[]>([]);
  const [submittingResponse, setSubmittingResponse] = useState(false);

  const loadReferral = useCallback(async () => {
    if (!referralId) return;
    setLoading(true);
    setError(null);
    try {
      const ref = await clinicApi.getReferral(referralId);
      setReferral(ref);
      if (ref.status === 'more_info_requested') {
        const diag = await clinicApi.getPatientDiagnostics(ref.patient_id);
        setPatientDiagnostics(diag);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load referral details'));
    } finally {
      setLoading(false);
    }
  }, [referralId]);

  useEffect(() => {
    void loadReferral();
  }, [loadReferral]);

  const handleDownload = async (reportId: string, filename: string) => {
    try {
      const blob = await clinicApi.downloadReportBlob(reportId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(extractApiError(err, 'Failed to download report'));
    }
  };

  const handleMoreInfoSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!referralId || !responseNotes.trim()) return;
    setSubmittingResponse(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await clinicApi.respondToMoreInfo(referralId, {
        response_notes: responseNotes.trim(),
        attached_report_ids: extraReportIds,
        attached_test_ids: extraTestIds,
      });
      setReferral(updated);
      setResponseNotes('');
      setExtraReportIds([]);
      setExtraTestIds([]);
      setSuccessMsg('Response submitted to the hospital and referral history updated.');
    } catch (err) {
      setError(extractApiError(err, 'Failed to submit response'));
    } finally {
      setSubmittingResponse(false);
    }
  };

  if (loading) return <LoadingState message="Loading referral details..." />;
  if (!referral) {
    return (
      <EmptyState
        title="Referral not found"
        description={error ?? 'This referral could not be found in your clinic.'}
      />
    );
  }

  const latestMoreInfoRequest = [...referral.status_history]
    .reverse()
    .find((h) => h.to_status === 'more_info_requested');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 print:hidden">
        <div>
          <Link
            to="/clinic/referrals"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-teal-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Referrals</span>
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900">
              {referral.referral_code}
            </h1>
            <StatusBadge status={referral.urgency} />
            <StatusBadge status={referral.status} />
          </div>
          <p className="mt-1 text-sm text-slate-500">
            Patient:{' '}
            <Link
              to={`/clinic/patients/${referral.patient_id}`}
              className="font-semibold text-teal-700 hover:underline"
            >
              {referral.patient_name} ({referral.patient_code})
            </Link>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {referral.status === 'draft' && (
            <Button
              variant="secondary"
              onClick={() => navigate(`/clinic/referrals/new?draftId=${referral.id}`)}
            >
              <Edit3 className="h-4 w-4" />
              <span>Resume & Edit Draft</span>
            </Button>
          )}
          {!referral.accepted_hospital_id &&
            ['submitted', 'under_review', 'more_info_requested'].includes(
              referral.status
            ) && (
              <Button
                variant="outline"
                className="border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100"
                disabled={submittingResponse}
                onClick={async () => {
                  if (
                    !window.confirm(
                      'Withdraw this referral request? Recipient hospitals will be notified.'
                    )
                  ) {
                    return;
                  }
                  setSubmittingResponse(true);
                  setError(null);
                  try {
                    const updated = await clinicApi.withdrawReferral(referral.id);
                    setReferral(updated);
                    setSuccessMsg('Referral withdrawn.');
                  } catch (err) {
                    setError(extractApiError(err, 'Failed to withdraw referral'));
                  } finally {
                    setSubmittingResponse(false);
                  }
                }}
              >
                Withdraw Referral
              </Button>
            )}
          <Button variant="outline" onClick={() => window.print()}>
            <Printer className="h-4 w-4" />
            <span>Print Summary</span>
          </Button>
        </div>
      </div>

      {/* Printable Referral Summary Header (Visible in Print) */}
      <div className="hidden print:block border-b-2 border-slate-800 pb-4 mb-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Activity className="h-6 w-6 text-teal-700" />
            <div>
              <h1 className="text-xl font-bold text-slate-900">
                MediBridge — Clinical Referral Summary
              </h1>
              <p className="text-xs text-slate-600">
                {referral.referring_clinic?.name} • {referral.referring_clinic?.district}
                {referral.referring_clinic?.phone ? ` • ${referral.referring_clinic.phone}` : ''}
              </p>
            </div>
          </div>
          <div className="text-right text-xs">
            <p className="font-mono font-bold text-slate-900">{referral.referral_code}</p>
            <p className="text-slate-600">
              Submitted: {new Date(referral.created_at).toLocaleDateString()}
            </p>
          </div>
        </div>
        {referral.patient_summary && (
          <div className="mt-4 grid grid-cols-3 gap-2 rounded-lg border border-slate-300 p-3 text-xs">
            <div>
              <strong>Patient:</strong> {referral.patient_summary.full_name} (
              {referral.patient_summary.patient_code})
            </div>
            <div>
              <strong>Age / Gender:</strong> {referral.patient_summary.age_years ?? '—'} yrs /{' '}
              {referral.patient_summary.gender}
            </div>
            <div>
              <strong>Phone:</strong> {referral.patient_summary.phone}
            </div>
          </div>
        )}
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}
      {successMsg && (
        <Alert type="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}

      {/* More Info Requested Banner & Response Form */}
      {referral.status === 'more_info_requested' && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50 p-6 space-y-4">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 text-amber-700 shrink-0" />
            <div>
              <h2 className="text-base font-bold text-amber-900">
                Hospital Requested Additional Information
              </h2>
              <p className="mt-1 text-sm text-amber-800">
                {latestMoreInfoRequest?.notes ||
                  referral.review_notes ||
                  'Please provide additional clinical details or diagnostic records.'}
              </p>
            </div>
          </div>

          <form
            onSubmit={handleMoreInfoSubmit}
            className="space-y-4 rounded-xl border border-amber-200 bg-white p-4"
          >
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Clinic Response *
              </label>
              <textarea
                required
                rows={3}
                value={responseNotes}
                onChange={(e) => setResponseNotes(e.target.value)}
                placeholder="Provide the requested clinical clarification..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            {patientDiagnostics.reports.length > 0 && (
              <div>
                <p className="mb-1.5 text-xs font-semibold text-slate-700">
                  Attach Additional Diagnostic Reports (Optional)
                </p>
                <div className="grid gap-2 sm:grid-cols-2">
                  {patientDiagnostics.reports.map((rep) => (
                    <label
                      key={rep.id}
                      className="flex items-center gap-2 rounded-lg border border-slate-200 p-2 text-xs cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={extraReportIds.includes(rep.id)}
                        onChange={() =>
                          setExtraReportIds((prev) =>
                            prev.includes(rep.id)
                              ? prev.filter((x) => x !== rep.id)
                              : [...prev, rep.id]
                          )
                        }
                      />
                      <span className="truncate">{rep.title}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}

            <Button type="submit" isLoading={submittingResponse}>
              <Send className="h-4 w-4" />
              <span>
                {submittingResponse ? 'Submitting Response...' : 'Submit Response to Hospital'}
              </span>
            </Button>
          </form>
        </div>
      )}

      {/* Referral Clinical Summary & Hospital Decisions */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
            <h2 className="text-base font-bold text-slate-900">Referral Details</h2>
            <dl className="grid gap-4 sm:grid-cols-2 text-sm">
              <div>
                <dt className="text-xs text-slate-500">Receiving Hospital</dt>
                <dd className="font-semibold text-slate-900">
                  {referral.receiving_hospital_name}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Requested Department</dt>
                <dd className="font-medium text-slate-800">
                  {referral.requested_department_name}
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-xs text-slate-500">Referral Reason</dt>
                <dd className="mt-0.5 text-slate-800">{referral.referral_reason}</dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-xs text-slate-500">Clinical Notes</dt>
                <dd className="mt-0.5 text-slate-700">
                  {referral.clinical_notes ?? '—'}
                </dd>
              </div>
            </dl>
          </div>

          {/* Broadcast & Hospital Response Tracking */}
          {referral.recipient_summary && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-bold text-slate-900">
                  Hospital Response Tracking
                </h2>
                {referral.recipient_summary.accepted_hospital_name ? (
                  <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">
                    Accepted by {referral.recipient_summary.accepted_hospital_name}
                  </span>
                ) : (
                  <span className="rounded-full bg-sky-100 px-3 py-1 text-xs font-semibold text-sky-800">
                    {referral.is_broadcast ? 'Broadcast Active' : 'Single Hospital'}
                  </span>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5 text-center text-xs">
                <div className="rounded-xl bg-slate-50 p-2.5">
                  <p className="font-bold text-slate-900 text-base">
                    {referral.recipient_summary.total_notified}
                  </p>
                  <p className="text-slate-500">Notified</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-2.5">
                  <p className="font-bold text-slate-900 text-base">
                    {referral.recipient_summary.received_count}
                  </p>
                  <p className="text-slate-500">Received</p>
                </div>
                <div className="rounded-xl bg-sky-50 p-2.5">
                  <p className="font-bold text-sky-800 text-base">
                    {referral.recipient_summary.under_review_count}
                  </p>
                  <p className="text-sky-700">Reviewing</p>
                </div>
                <div className="rounded-xl bg-amber-50 p-2.5">
                  <p className="font-bold text-amber-800 text-base">
                    {referral.recipient_summary.more_info_requested_count}
                  </p>
                  <p className="text-amber-700">More Info</p>
                </div>
                <div className="rounded-xl bg-rose-50 p-2.5">
                  <p className="font-bold text-rose-800 text-base">
                    {referral.recipient_summary.rejected_count}
                  </p>
                  <p className="text-rose-700">Declined</p>
                </div>
              </div>

              {referral.recipients && referral.recipients.length > 0 && (
                <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                  {referral.recipients.map((rec) => (
                    <div
                      key={rec.id}
                      className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-slate-900">
                          {rec.hospital_name}
                        </p>
                        {rec.hospital_district && (
                          <p className="text-slate-500">{rec.hospital_district}</p>
                        )}
                        {rec.response_reason && (
                          <p className="mt-0.5 text-slate-600">
                            Note: {rec.response_reason}
                          </p>
                        )}
                      </div>
                      <StatusBadge status={rec.status} />
                    </div>
                  ))}
                </div>
              )}

              {referral.appointments && referral.appointments.length > 0 && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-900">
                  <p className="font-semibold">Confirmed Hospital Appointment</p>
                  {referral.appointments.map((a) => (
                    <p key={a.id} className="mt-1">
                      {a.department_name} — {a.appointment_date} at{' '}
                      {a.appointment_time.slice(0, 5)}
                      {a.assigned_doctor_name ? ` (Dr. ${a.assigned_doctor_name})` : ''}
                      {' · '}
                      <span className="uppercase font-semibold">{a.status}</span>
                    </p>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Attached Diagnostics */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
            <h2 className="text-base font-bold text-slate-900">
              Attached Diagnostic Records
            </h2>

            {referral.attached_reports.length === 0 &&
            referral.attached_tests.length === 0 ? (
              <p className="text-sm text-slate-500">No diagnostic records attached.</p>
            ) : (
              <div className="space-y-4">
                {referral.attached_reports.map((rep) => (
                  <div
                    key={rep.id}
                    className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 p-3.5"
                  >
                    <div className="flex items-center gap-3">
                      <FileText className="h-4 w-4 text-sky-600" />
                      <div>
                        <p className="text-sm font-semibold text-slate-900">
                          {rep.title}
                        </p>
                        <p className="text-xs text-slate-500">
                          {rep.original_filename}
                        </p>
                      </div>
                    </div>
                    <Button
                      variant="outline"
                      onClick={() => handleDownload(rep.id, rep.original_filename)}
                      className="px-3 py-1.5 text-xs"
                    >
                      <Download className="h-3.5 w-3.5" />
                      <span>Download</span>
                    </Button>
                  </div>
                ))}

                {referral.attached_tests.map((t) => (
                  <div
                    key={t.id}
                    className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 text-sm"
                  >
                    <div>
                      <p className="font-semibold text-slate-900">
                        {t.standardized_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        Original: {t.raw_test_name}
                        {t.diagnostic_centre ? ` • ${t.diagnostic_centre}` : ''}
                        {t.test_date ? ` • ${t.test_date}` : ''}
                      </p>
                    </div>
                    <span className="font-semibold text-teal-700">
                      {t.result_value} {t.unit ?? ''}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Status Timeline & Coordination Info */}
        <div className="space-y-6">
          {(referral.review_notes ||
            referral.rejection_reason ||
            referral.scheduled_visit_at ||
            referral.asha_assignment) && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-3">
              <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
                Hospital & Coordination Updates
              </h2>
              {referral.review_notes && (
                <div className="text-sm">
                  <p className="text-xs text-slate-500">Hospital Review Notes</p>
                  <p className="text-slate-800">{referral.review_notes}</p>
                </div>
              )}
              {referral.rejection_reason && (
                <div className="text-sm text-rose-700">
                  <p className="text-xs font-semibold">Rejection Reason</p>
                  <p>{referral.rejection_reason}</p>
                </div>
              )}
              {referral.scheduled_visit_at && (
                <div className="flex items-center gap-2 text-sm text-slate-800">
                  <Calendar className="h-4 w-4 text-teal-600" />
                  <span>
                    Appointment:{' '}
                    {new Date(referral.scheduled_visit_at).toLocaleString()}
                  </span>
                </div>
              )}
              {referral.asha_assignment && (
                <div className="flex items-center gap-2 text-sm text-slate-800">
                  <Users className="h-4 w-4 text-emerald-600" />
                  <span>
                    ASHA: {referral.asha_assignment.asha_name} (
                    {referral.asha_assignment.contact_status.replace(/_/g, ' ')})
                  </span>
                </div>
              )}
            </div>
          )}

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs print:hidden">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
              Referral Activity Timeline
            </h2>
            <ol className="mt-4 space-y-4 border-l-2 border-slate-200 pl-4">
              {referral.status_history.map((item) => (
                <li key={item.id} className="relative">
                  <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-teal-600 ring-4 ring-white" />
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={item.to_status} />
                    <span className="text-[11px] text-slate-400">
                      {new Date(item.created_at).toLocaleString()}
                    </span>
                  </div>
                  {(item.actor_name || item.organization_name) && (
                    <p className="mt-0.5 text-[11px] font-medium text-slate-500">
                      {item.actor_name ?? 'System'}
                      {item.organization_name ? ` • ${item.organization_name}` : ''}
                    </p>
                  )}
                  {item.notes && (
                    <p className="mt-1 text-xs text-slate-600">{item.notes}</p>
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
