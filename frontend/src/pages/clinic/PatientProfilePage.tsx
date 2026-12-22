import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Download,
  Edit3,
  FileText,
  FlaskConical,
  Send,
  ShieldCheck,
} from 'lucide-react';
import { clinicApi } from '../../api/clinic';
import { extractApiError } from '../../api/client';
import type {
  ConsentType,
  Gender,
  PatientDetail,
  PatientDiagnostics,
  ReferralSummary,
} from '../../types/clinic';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { Input } from '../../components/ui/Input';
import { LoadingState } from '../../components/ui/LoadingState';
import { Modal } from '../../components/ui/Modal';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const PatientProfilePage: React.FC = () => {
  const { patientId } = useParams<{ patientId: string }>();
  const navigate = useNavigate();

  const [patient, setPatient] = useState<PatientDetail | null>(null);
  const [diagnostics, setDiagnostics] = useState<PatientDiagnostics>({
    reports: [],
    tests: [],
    comparisons: [],
  });
  const [referrals, setReferrals] = useState<ReferralSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [editOpen, setEditOpen] = useState(false);
  const [editName, setEditName] = useState('');
  const [editPhone, setEditPhone] = useState('');
  const [editAltPhone, setEditAltPhone] = useState('');
  const [editGender, setEditGender] = useState<Gender>('female');
  const [editDistrict, setEditDistrict] = useState('');
  const [editVillage, setEditVillage] = useState('');
  const [editAddress, setEditAddress] = useState('');
  const [editNotes, setEditNotes] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);

  const loadAll = useCallback(async () => {
    if (!patientId) return;
    setLoading(true);
    setError(null);
    try {
      const [p, diag, refs] = await Promise.all([
        clinicApi.getPatient(patientId),
        clinicApi.getPatientDiagnostics(patientId),
        clinicApi.listReferrals({ patient_id: patientId, page_size: 50 }),
      ]);
      setPatient(p);
      setDiagnostics(diag);
      setReferrals(refs.items);

      setEditName(p.full_name);
      setEditPhone(p.phone);
      setEditAltPhone(p.alternate_phone ?? '');
      setEditGender(p.gender);
      setEditDistrict(p.district);
      setEditVillage(p.village ?? '');
      setEditAddress(p.address ?? '');
      setEditNotes(p.medical_notes ?? '');
    } catch (err) {
      setError(extractApiError(err, 'Failed to load patient profile'));
    } finally {
      setLoading(false);
    }
  }, [patientId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!patientId) return;
    setSavingEdit(true);
    setError(null);
    try {
      await clinicApi.updatePatient(patientId, {
        full_name: editName.trim(),
        phone: editPhone.trim(),
        alternate_phone: editAltPhone.trim() || undefined,
        gender: editGender,
        district: editDistrict.trim(),
        village: editVillage.trim() || undefined,
        address: editAddress.trim() || undefined,
        medical_notes: editNotes.trim() || undefined,
      });
      setEditOpen(false);
      setActionMsg('Patient details updated.');
      await loadAll();
    } catch (err) {
      setError(extractApiError(err, 'Failed to update patient'));
    } finally {
      setSavingEdit(false);
    }
  };

  const handleToggleConsent = async (consentType: ConsentType, nextGranted: boolean) => {
    if (!patientId) return;
    try {
      await clinicApi.updateConsent(patientId, {
        consent_type: consentType,
        granted: nextGranted,
      });
      setActionMsg('Patient consent updated.');
      await loadAll();
    } catch (err) {
      setError(extractApiError(err, 'Failed to update consent'));
    }
  };

  const handleDownloadReport = async (reportId: string, filename: string) => {
    try {
      const blob = await clinicApi.downloadReportBlob(reportId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(extractApiError(err, 'Failed to download report'));
    }
  };

  if (loading) return <LoadingState message="Loading patient profile..." />;
  if (!patient) {
    return (
      <EmptyState
        title="Patient not found"
        description={error ?? 'This patient record could not be found in your clinic.'}
      />
    );
  }

  const currentConsents = patient.current_consents ?? {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            to="/clinic/patients"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-teal-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Patients</span>
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900">{patient.full_name}</h1>
            <span className="rounded-md bg-sky-50 border border-sky-200 px-2.5 py-0.5 font-mono text-xs font-semibold text-sky-800">
              {patient.patient_code}
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-500 capitalize">
            {patient.gender}
            {patient.age_years !== null && patient.age_years !== undefined
              ? ` • ${patient.age_years} years`
              : ''}
            {patient.date_of_birth ? ` (DOB: ${patient.date_of_birth})` : ''}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => setEditOpen(true)}>
            <Edit3 className="h-4 w-4" />
            <span>Edit Patient</span>
          </Button>
          <Button
            variant="secondary"
            onClick={() => navigate(`/clinic/patients/${patient.id}/records`)}
          >
            <FlaskConical className="h-4 w-4" />
            <span>Add Diagnostics</span>
          </Button>
          <Button
            onClick={() => navigate(`/clinic/referrals/new?patientId=${patient.id}`)}
          >
            <Send className="h-4 w-4" />
            <span>Create Referral</span>
          </Button>
        </div>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}
      {actionMsg && (
        <Alert type="success" message={actionMsg} onDismiss={() => setActionMsg(null)} />
      )}

      {patient.missing_fields && patient.missing_fields.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <strong className="font-semibold">Missing Profile / Consent Information: </strong>
          {patient.missing_fields.join(' • ')}
        </div>
      )}

      {/* Contact, Address & Consent */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
            Contact & Address Details
          </h2>
          <dl className="mt-4 grid gap-4 sm:grid-cols-2 text-sm">
            <div>
              <dt className="text-xs text-slate-500">Phone</dt>
              <dd className="font-medium text-slate-900">{patient.phone}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Alternate Phone</dt>
              <dd className="text-slate-800">{patient.alternate_phone ?? '—'}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Village / Ward</dt>
              <dd className="text-slate-800">{patient.village ?? '—'}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">District / State</dt>
              <dd className="text-slate-800">
                {patient.district}
                {patient.state ? `, ${patient.state}` : ''}
                {patient.pincode ? ` – ${patient.pincode}` : ''}
              </dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-xs text-slate-500">Address</dt>
              <dd className="text-slate-800">{patient.address ?? '—'}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Emergency Contact</dt>
              <dd className="text-slate-800">
                {patient.emergency_contact_name
                  ? `${patient.emergency_contact_name} (${patient.emergency_contact_phone ?? 'No phone'})`
                  : '—'}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Medical Notes</dt>
              <dd className="text-slate-800">{patient.medical_notes ?? '—'}</dd>
            </div>
          </dl>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-teal-600" />
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
              Consent Status
            </h2>
          </div>
          <div className="mt-4 space-y-3">
            {(['diagnostic_sharing', 'referral_coordination'] as ConsentType[]).map(
              (ctype) => {
                const granted = Boolean(currentConsents[ctype]);
                return (
                  <div
                    key={ctype}
                    className="flex items-center justify-between rounded-xl border border-slate-200 p-3"
                  >
                    <div>
                      <p className="text-xs font-semibold capitalize text-slate-800">
                        {ctype.replace(/_/g, ' ')}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        {granted ? 'Active consent recorded' : 'Consent not granted'}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleToggleConsent(ctype, !granted)}
                      className={`rounded-lg px-2.5 py-1 text-xs font-semibold border ${
                        granted
                          ? 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
                          : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                      }`}
                    >
                      {granted ? 'Revoke' : 'Grant'}
                    </button>
                  </div>
                );
              }
            )}

            {patient.consents.length > 0 && (
              <div className="border-t border-slate-100 pt-3">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Consent History ({patient.consents.length})
                </p>
                <div className="mt-2 max-h-36 space-y-2 overflow-y-auto pr-1">
                  {patient.consents.map((c) => (
                    <div key={c.id} className="rounded-lg bg-slate-50 px-2.5 py-1.5 text-[11px]">
                      <div className="flex items-center justify-between font-medium">
                        <span className="capitalize text-slate-800">
                          {c.consent_type.replace(/_/g, ' ')}
                        </span>
                        <span className={c.granted ? 'text-emerald-700' : 'text-rose-700'}>
                          {c.granted ? 'Granted' : 'Revoked'}
                        </span>
                      </div>
                      <p className="text-slate-500">
                        {c.recorded_by_name ?? 'Staff'} •{' '}
                        {new Date(c.created_at).toLocaleString()}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Diagnostic History */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">
              Uploaded Diagnostic Reports ({diagnostics.reports.length})
            </h2>
            <Link
              to={`/clinic/patients/${patient.id}/records`}
              className="text-xs font-semibold text-teal-700 hover:underline"
            >
              Manage Records
            </Link>
          </div>
          {diagnostics.reports.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">No diagnostic reports uploaded yet.</p>
          ) : (
            <div className="mt-4 space-y-3">
              {diagnostics.reports.map((rep) => (
                <div
                  key={rep.id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 p-3.5"
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <div className="rounded-lg bg-sky-50 p-2 text-sky-700">
                      <FileText className="h-4 w-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-slate-900">
                        {rep.title}
                      </p>
                      <p className="text-xs text-slate-500">
                        {rep.diagnostic_centre ?? 'Clinic Upload'}
                        {rep.report_date ? ` • ${rep.report_date}` : ''}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        {rep.original_filename} ({Math.round(rep.file_size_bytes / 1024)} KB)
                      </p>
                    </div>
                  </div>
                  <Button
                    variant="outline"
                    onClick={() => handleDownloadReport(rep.id, rep.original_filename)}
                    className="px-3 py-1.5 text-xs"
                  >
                    <Download className="h-3.5 w-3.5" />
                    <span>Download</span>
                  </Button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">
              Standardized Test Results ({diagnostics.tests.length})
            </h2>
            <Link
              to={`/clinic/patients/${patient.id}/records`}
              className="text-xs font-semibold text-teal-700 hover:underline"
            >
              Add Test Entry
            </Link>
          </div>
          {diagnostics.tests.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">No individual test results entered yet.</p>
          ) : (
            <div className="mt-4 space-y-2.5">
              {diagnostics.tests.map((test) => (
                <div
                  key={test.id}
                  className="rounded-xl border border-slate-200 p-3.5 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-slate-900">
                        {test.standardized_name}
                      </span>
                      {test.raw_test_name.toLowerCase() !==
                        test.standardized_name.toLowerCase() && (
                        <span className="ml-2 text-xs text-slate-500">
                          (entered as “{test.raw_test_name}”)
                        </span>
                      )}
                    </div>
                    <span className="font-semibold text-teal-700">
                      {test.result_value} {test.unit ?? ''}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-3 text-xs text-slate-500">
                    {test.reference_range && <span>Ref: {test.reference_range}</span>}
                    {test.test_date && <span>Date: {test.test_date}</span>}
                    {test.diagnostic_centre && <span>Lab: {test.diagnostic_centre}</span>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Referral History & Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-base font-bold text-slate-900">
            Referral History ({referrals.length})
          </h2>
          {referrals.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">No referrals submitted for this patient yet.</p>
          ) : (
            <div className="mt-4 divide-y divide-slate-100">
              {referrals.map((ref) => (
                <div
                  key={ref.id}
                  onClick={() => navigate(`/clinic/referrals/${ref.id}`)}
                  className="flex cursor-pointer flex-wrap items-center justify-between gap-3 py-3 hover:bg-slate-50 px-2 rounded-lg"
                >
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      <span className="font-mono text-xs text-sky-700 mr-2">
                        {ref.referral_code}
                      </span>
                      {ref.receiving_hospital_name} — {ref.requested_department_name}
                    </p>
                    <p className="text-xs text-slate-500">{ref.referral_reason}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={ref.urgency} />
                    <StatusBadge status={ref.status} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-base font-bold text-slate-900">Recent Patient Activity</h2>
          {patient.recent_activity.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">No activity recorded yet.</p>
          ) : (
            <div className="mt-4 space-y-3">
              {patient.recent_activity.map((act) => (
                <div key={act.id} className="border-l-2 border-teal-500 pl-3 text-xs">
                  <p className="font-semibold text-slate-800">
                    {act.action.replace(/_/g, ' ')}
                  </p>
                  <p className="text-slate-500">
                    {act.actor_name ?? 'System'} •{' '}
                    {new Date(act.created_at).toLocaleString()}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Edit Patient Modal */}
      <Modal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title="Edit Patient Information"
      >
        <form onSubmit={handleSaveEdit} className="space-y-4">
          <Input
            label="Full Name *"
            required
            value={editName}
            onChange={(e) => setEditName(e.target.value)}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Phone *"
              required
              value={editPhone}
              onChange={(e) => setEditPhone(e.target.value)}
            />
            <Input
              label="Alternate Phone"
              value={editAltPhone}
              onChange={(e) => setEditAltPhone(e.target.value)}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">Gender</label>
              <select
                value={editGender}
                onChange={(e) => setEditGender(e.target.value as Gender)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="other">Other</option>
              </select>
            </div>
            <Input
              label="District *"
              required
              value={editDistrict}
              onChange={(e) => setEditDistrict(e.target.value)}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Village / Ward"
              value={editVillage}
              onChange={(e) => setEditVillage(e.target.value)}
            />
            <Input
              label="Address"
              value={editAddress}
              onChange={(e) => setEditAddress(e.target.value)}
            />
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Medical Notes
            </label>
            <textarea
              rows={3}
              value={editNotes}
              onChange={(e) => setEditNotes(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setEditOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={savingEdit}>
              {savingEdit ? 'Saving...' : 'Save Changes'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
