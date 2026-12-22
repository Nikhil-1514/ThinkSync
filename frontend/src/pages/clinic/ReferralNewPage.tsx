import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  Circle,
  Save,
  Send,
  ShieldCheck,
} from 'lucide-react';
import { clinicApi } from '../../api/clinic';
import { extractApiError } from '../../api/client';
import type {
  HospitalDirectoryItem,
  Patient,
  PatientDetail,
  PatientDiagnostics,
  ReferralUrgency,
} from '../../types/clinic';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { LoadingState } from '../../components/ui/LoadingState';
import { Modal } from '../../components/ui/Modal';

export const ReferralNewPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialPatientId = searchParams.get('patientId') ?? '';
  const draftId = searchParams.get('draftId') ?? '';

  const [patients, setPatients] = useState<Patient[]>([]);
  const [hospitals, setHospitals] = useState<HospitalDirectoryItem[]>([]);
  const [loadingInit, setLoadingInit] = useState(true);

  const [patientId, setPatientId] = useState(initialPatientId);
  const [patientDetail, setPatientDetail] = useState<PatientDetail | null>(null);
  const [diagnostics, setDiagnostics] = useState<PatientDiagnostics>({
    reports: [],
    tests: [],
    comparisons: [],
  });

  const [hospitalId, setHospitalId] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [departmentName, setDepartmentName] = useState('');
  const [urgency, setUrgency] = useState<ReferralUrgency>('routine');
  const [reason, setReason] = useState('');
  const [clinicalNotes, setClinicalNotes] = useState('');
  const [selectedReportIds, setSelectedReportIds] = useState<string[]>([]);
  const [selectedTestIds, setSelectedTestIds] = useState<string[]>([]);
  const [consentConfirmed, setConsentConfirmed] = useState(false);

  const [confirmOpen, setConfirmOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const init = async () => {
      try {
        const [patRes, hospRes] = await Promise.all([
          clinicApi.listPatients({ page_size: 100 }),
          clinicApi.listHospitals(),
        ]);
        setPatients(patRes.items);
        setHospitals(hospRes);

        if (draftId) {
          const draft = await clinicApi.getReferral(draftId);
          setPatientId(draft.patient_id);
          setHospitalId(draft.receiving_hospital_id);
          setDepartmentName(draft.requested_department_name);
          setUrgency(draft.urgency);
          setReason(draft.referral_reason);
          setClinicalNotes(draft.clinical_notes ?? '');
          setConsentConfirmed(draft.consent_confirmed);
          setSelectedReportIds(draft.attached_reports.map((r) => r.id));
          setSelectedTestIds(draft.attached_tests.map((t) => t.id));
        } else {
          if (!initialPatientId && patRes.items.length > 0) {
            setPatientId(patRes.items[0].id);
          }
          if (hospRes.length > 0) {
            setHospitalId(hospRes[0].id);
            if (hospRes[0].departments.length > 0) {
              setDepartmentId(hospRes[0].departments[0].id);
              setDepartmentName(hospRes[0].departments[0].name);
            }
          }
        }
      } catch (err) {
        setError(extractApiError(err, 'Failed to load referral form data'));
      } finally {
        setLoadingInit(false);
      }
    };
    void init();
  }, [initialPatientId, draftId]);

  useEffect(() => {
    if (!patientId) return;
    const loadPatientContext = async () => {
      try {
        const [detail, diag] = await Promise.all([
          clinicApi.getPatient(patientId),
          clinicApi.getPatientDiagnostics(patientId),
        ]);
        setPatientDetail(detail);
        setDiagnostics(diag);
        if (!draftId) {
          setSelectedReportIds([]);
          setSelectedTestIds([]);
        }
      } catch (err) {
        setError(extractApiError(err));
      }
    };
    void loadPatientContext();
  }, [patientId, draftId]);

  const selectedHospital = hospitals.find((h) => h.id === hospitalId);
  const selectedPatient = patients.find((p) => p.id === patientId);

  const handleHospitalChange = (newHospitalId: string) => {
    setHospitalId(newHospitalId);
    const hosp = hospitals.find((h) => h.id === newHospitalId);
    if (hosp && hosp.departments.length > 0) {
      setDepartmentId(hosp.departments[0].id);
      setDepartmentName(hosp.departments[0].name);
    } else {
      setDepartmentId('');
      setDepartmentName('');
    }
  };

  const toggleSelection = (
    id: string,
    list: string[],
    setter: React.Dispatch<React.SetStateAction<string[]>>
  ) => {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const hasActiveConsent = Boolean(
    patientDetail?.current_consents?.diagnostic_sharing &&
      patientDetail?.current_consents?.referral_coordination
  );

  const checklist = [
    { label: 'Patient selected', ok: Boolean(patientId) },
    { label: 'Active patient consent recorded', ok: hasActiveConsent && consentConfirmed },
    { label: 'Receiving hospital selected', ok: Boolean(hospitalId) },
    { label: 'Referral reason entered (5+ chars)', ok: reason.trim().length >= 5 },
    {
      label: 'Relevant diagnostic records selected',
      ok: selectedReportIds.length + selectedTestIds.length > 0,
    },
  ];

  const handleSaveDraft = async () => {
    setError(null);
    if (!patientId || !hospitalId) {
      setError('Select a patient and receiving hospital to save a draft.');
      return;
    }
    setSubmitting(true);
    try {
      const saved = draftId
        ? await clinicApi.updateDraftReferral(draftId, {
            receiving_hospital_id: hospitalId,
            department_id: departmentId || undefined,
            requested_department_name: departmentName.trim() || 'General Medicine',
            referral_reason: reason.trim() || 'Draft referral (pending completion)',
            clinical_notes: clinicalNotes.trim() || undefined,
            urgency,
            attached_report_ids: selectedReportIds,
            attached_test_ids: selectedTestIds,
            consent_confirmed: consentConfirmed,
            submit: false,
          })
        : await clinicApi.createReferral({
            patient_id: patientId,
            receiving_hospital_id: hospitalId,
            department_id: departmentId || undefined,
            requested_department_name: departmentName.trim() || 'General Medicine',
            referral_reason: reason.trim() || 'Draft referral (pending completion)',
            clinical_notes: clinicalNotes.trim() || undefined,
            urgency,
            attached_report_ids: selectedReportIds,
            attached_test_ids: selectedTestIds,
            consent_confirmed: consentConfirmed,
            is_draft: true,
          });
      navigate(`/clinic/referrals/${saved.id}`);
    } catch (err) {
      setError(extractApiError(err, 'Failed to save draft'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleOpenConfirm = (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!patientId || !hospitalId || !departmentName.trim()) {
      setError('Please select a patient, receiving hospital, and department.');
      return;
    }
    if (reason.trim().length < 5) {
      setError('Please enter a referral reason (at least 5 characters).');
      return;
    }
    if (!hasActiveConsent) {
      setError('Patient does not have active consent on their profile.');
      return;
    }
    if (!consentConfirmed) {
      setError('Please confirm patient consent before submitting the referral.');
      return;
    }
    setConfirmOpen(true);
  };

  const handleFinalSubmit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const created = draftId
        ? await clinicApi.updateDraftReferral(draftId, {
            receiving_hospital_id: hospitalId,
            department_id: departmentId || undefined,
            requested_department_name: departmentName.trim(),
            referral_reason: reason.trim(),
            clinical_notes: clinicalNotes.trim() || undefined,
            urgency,
            attached_report_ids: selectedReportIds,
            attached_test_ids: selectedTestIds,
            consent_confirmed: consentConfirmed,
            submit: true,
          })
        : await clinicApi.createReferral({
            patient_id: patientId,
            receiving_hospital_id: hospitalId,
            department_id: departmentId || undefined,
            requested_department_name: departmentName.trim(),
            referral_reason: reason.trim(),
            clinical_notes: clinicalNotes.trim() || undefined,
            urgency,
            attached_report_ids: selectedReportIds,
            attached_test_ids: selectedTestIds,
            consent_confirmed: consentConfirmed,
            is_draft: false,
          });
      setConfirmOpen(false);
      navigate(`/clinic/referrals/${created.id}`);
    } catch (err) {
      setConfirmOpen(false);
      setError(extractApiError(err, 'Failed to submit referral'));
    } finally {
      setSubmitting(false);
    }
  };

  if (loadingInit) return <LoadingState message="Loading referral form..." />;

  return (
    <div className="space-y-6">
      <div>
        <Link
          to="/clinic/referrals"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-teal-700"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Referrals</span>
        </Link>
        <h1 className="mt-2 text-xl font-bold text-slate-900">
          {draftId ? 'Resume Draft Referral' : 'Create Hospital Referral'}
        </h1>
        <p className="text-sm text-slate-500">
          Prepare a structured referral, save as draft, or submit directly to the receiving hospital.
        </p>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
        <form
          onSubmit={handleOpenConfirm}
          className="lg:col-span-8 space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Patient *
              </label>
              <select
                required
                disabled={Boolean(draftId)}
                value={patientId}
                onChange={(e) => setPatientId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm disabled:bg-slate-100"
              >
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.full_name} ({p.patient_code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Urgency *
              </label>
              <select
                value={urgency}
                onChange={(e) => setUrgency(e.target.value as ReferralUrgency)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm"
              >
                <option value="routine">Routine</option>
                <option value="urgent">Urgent</option>
                <option value="emergency">Emergency</option>
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Receiving Hospital *
              </label>
              <select
                required
                value={hospitalId}
                onChange={(e) => handleHospitalChange(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm"
              >
                {hospitals.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.name} ({h.district})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Requested Department *
              </label>
              {selectedHospital && selectedHospital.departments.length > 0 ? (
                <select
                  value={departmentId}
                  onChange={(e) => {
                    const id = e.target.value;
                    setDepartmentId(id);
                    const found = selectedHospital.departments.find((d) => d.id === id);
                    setDepartmentName(found?.name ?? '');
                  }}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm"
                >
                  {selectedHospital.departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  type="text"
                  required
                  value={departmentName}
                  onChange={(e) => setDepartmentName(e.target.value)}
                  placeholder="e.g. Cardiology"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
                />
              )}
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Referral Reason *
            </label>
            <textarea
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Primary clinical reason for specialist referral..."
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Clinical Notes (Optional)
            </label>
            <textarea
              rows={3}
              value={clinicalNotes}
              onChange={(e) => setClinicalNotes(e.target.value)}
              placeholder="Symptoms, vital signs, medications, or history..."
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          {/* Diagnostic Attachments */}
          <div className="grid gap-6 border-t border-slate-100 pt-5 sm:grid-cols-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-800">
                Attach Diagnostic Reports ({diagnostics.reports.length})
              </h3>
              {diagnostics.reports.length === 0 ? (
                <p className="mt-2 text-xs text-slate-500">
                  No reports uploaded for this patient.
                </p>
              ) : (
                <div className="mt-2 space-y-2 max-h-48 overflow-y-auto">
                  {diagnostics.reports.map((rep) => (
                    <label
                      key={rep.id}
                      className="flex items-start gap-2.5 rounded-lg border border-slate-200 p-2.5 text-xs cursor-pointer hover:bg-slate-50"
                    >
                      <input
                        type="checkbox"
                        checked={selectedReportIds.includes(rep.id)}
                        onChange={() =>
                          toggleSelection(
                            rep.id,
                            selectedReportIds,
                            setSelectedReportIds
                          )
                        }
                        className="mt-0.5 h-4 w-4 rounded border-slate-300 text-teal-600"
                      />
                      <span>
                        <strong className="block text-slate-800">{rep.title}</strong>
                        <span className="text-slate-500">{rep.original_filename}</span>
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </div>

            <div>
              <h3 className="text-sm font-semibold text-slate-800">
                Attach Standardized Test Results ({diagnostics.tests.length})
              </h3>
              {diagnostics.tests.length === 0 ? (
                <p className="mt-2 text-xs text-slate-500">
                  No test entries recorded for this patient.
                </p>
              ) : (
                <div className="mt-2 space-y-2 max-h-48 overflow-y-auto">
                  {diagnostics.tests.map((test) => (
                    <label
                      key={test.id}
                      className="flex items-start gap-2.5 rounded-lg border border-slate-200 p-2.5 text-xs cursor-pointer hover:bg-slate-50"
                    >
                      <input
                        type="checkbox"
                        checked={selectedTestIds.includes(test.id)}
                        onChange={() =>
                          toggleSelection(test.id, selectedTestIds, setSelectedTestIds)
                        }
                        className="mt-0.5 h-4 w-4 rounded border-slate-300 text-teal-600"
                      />
                      <span>
                        <strong className="block text-slate-800">
                          {test.standardized_name}: {test.result_value} {test.unit ?? ''}
                        </strong>
                        <span className="text-slate-500">
                          {test.test_date ?? 'No date'}
                        </span>
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Consent Verification */}
          <div
            className={`rounded-xl border p-4 ${
              hasActiveConsent
                ? 'border-teal-200 bg-teal-50/70'
                : 'border-amber-200 bg-amber-50'
            }`}
          >
            {!hasActiveConsent && (
              <p className="mb-2 text-xs font-semibold text-amber-800">
                Warning: Patient does not have active Diagnostic Sharing & Referral Coordination consent recorded on their profile.
              </p>
            )}
            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={consentConfirmed}
                onChange={(e) => setConsentConfirmed(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
              />
              <span className="text-xs leading-relaxed text-slate-700">
                <strong className="flex items-center gap-1.5 text-sm text-slate-900">
                  <ShieldCheck className="h-4 w-4 text-teal-600" />
                  Confirm Patient Consent for Hospital Referral
                </strong>
                I confirm the patient has consented to sharing these diagnostic records and
                referral details with {selectedHospital?.name ?? 'the receiving hospital'}.
              </span>
            </label>
          </div>

          <div className="flex flex-wrap justify-end gap-3">
            <Button
              type="button"
              variant="outline"
              onClick={() => navigate('/clinic/referrals')}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="secondary"
              disabled={submitting}
              onClick={() => void handleSaveDraft()}
            >
              <Save className="h-4 w-4" />
              <span>Save as Draft</span>
            </Button>
            <Button type="submit" disabled={submitting}>
              <Send className="h-4 w-4" />
              <span>Review & Submit</span>
            </Button>
          </div>
        </form>

        {/* Referral Readiness Checklist */}
        <aside className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500">
            Referral Readiness Checklist
          </h2>
          <ul className="space-y-3 text-sm">
            {checklist.map((item) => (
              <li key={item.label} className="flex items-center gap-2.5">
                {item.ok ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                ) : (
                  <Circle className="h-4 w-4 text-slate-300 shrink-0" />
                )}
                <span className={item.ok ? 'text-slate-900 font-medium' : 'text-slate-500'}>
                  {item.label}
                </span>
              </li>
            ))}
          </ul>
          <p className="border-t border-slate-100 pt-3 text-xs text-slate-500">
            Draft referrals stay private in your clinic until submitted. Only submitted referrals enter the receiving hospital&apos;s inbox.
          </p>
        </aside>
      </div>

      {/* Confirmation Modal */}
      <Modal
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Confirm Referral Submission"
        description="Review the summary below before sending this referral to the hospital."
      >
        <div className="space-y-3 text-sm">
          <div>
            <p className="text-xs text-slate-500">Patient</p>
            <p className="font-semibold text-slate-900">
              {selectedPatient?.full_name} ({selectedPatient?.patient_code})
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Receiving Hospital & Department</p>
            <p className="font-semibold text-slate-900">
              {selectedHospital?.name} — {departmentName}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Urgency</p>
            <p className="capitalize font-medium text-slate-800">{urgency}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Referral Reason</p>
            <p className="text-slate-800">{reason}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Attachments</p>
            <p className="text-slate-800">
              {selectedReportIds.length} report(s), {selectedTestIds.length} test result(s)
            </p>
          </div>
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => setConfirmOpen(false)}>
              Back to Edit
            </Button>
            <Button onClick={() => void handleFinalSubmit()} isLoading={submitting}>
              {submitting ? 'Submitting...' : 'Confirm & Submit'}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
