import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Calendar,
  CheckCircle2,
  Download,
  FileQuestion,
  FileText,
  PlayCircle,
  ShieldAlert,
  UserCheck,
  Users,
  XCircle,
} from 'lucide-react';
import { hospitalApi } from '../../api/hospital';
import {
  directoryApi,
  type DirectoryDepartmentItem,
  type DirectoryDoctorItem,
} from '../../api/directory';
import { extractApiError } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import type {
  AshaWorkerDirectoryItem,
  HospitalReferralDetail,
} from '../../types/hospital';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { Input } from '../../components/ui/Input';
import { LoadingState } from '../../components/ui/LoadingState';
import { Modal } from '../../components/ui/Modal';
import { SearchableSelect } from '../../components/ui/SearchableSelect';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const HospitalReferralDetailPage: React.FC = () => {
  const { referralId } = useParams<{ referralId: string }>();
  const { user } = useAuth();

  const [referral, setReferral] = useState<HospitalReferralDetail | null>(null);
  const [ashaWorkers, setAshaWorkers] = useState<AshaWorkerDirectoryItem[]>([]);
  const [departments, setDepartments] = useState<DirectoryDepartmentItem[]>([]);
  const [doctors, setDoctors] = useState<DirectoryDoctorItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalError, setModalError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Action Modals
  const [modalType, setModalType] = useState<
    | null
    | 'approve'
    | 'reject'
    | 'request_info'
    | 'appointment'
    | 'asha'
    | 'asha_request'
    | 'asha_reassign'
    | 'asha_cancel'
    | 'attendance'
  >(null);
  const [actionNotes, setActionNotes] = useState('');
  const [apptDate, setApptDate] = useState('');
  const [apptTime, setApptTime] = useState('10:00');
  const [apptDeptId, setApptDeptId] = useState('');
  const [apptDeptName, setApptDeptName] = useState('');
  const [apptDoctor, setApptDoctor] = useState('');
  const [apptInstructions, setApptInstructions] = useState('');
  const [selectedAshaId, setSelectedAshaId] = useState('');
  const [ashaCategories, setAshaCategories] = useState<string[]>(['Patient contact']);
  const [ashaDescription, setAshaDescription] = useState('');
  const [ashaPriority, setAshaPriority] = useState('ROUTINE');
  const [ashaSearch, setAshaSearch] = useState('');
  const [ashaActionReason, setAshaActionReason] = useState('');
  const [ashaWorkersLoading, setAshaWorkersLoading] = useState(false);
  const [ashaWorkersError, setAshaWorkersError] = useState<string | null>(null);
  const [markCompleted, setMarkCompleted] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const role = user?.active_membership?.role;
  const isReviewer =
    user?.is_platform_admin ||
    role === 'hospital_admin' ||
    role === 'hospital_reviewer';

  const loadDetail = useCallback(async () => {
    if (!referralId) return;
    setLoading(true);
    setError(null);
    try {
      const [detail, workers] = await Promise.all([
        hospitalApi.getReferral(referralId),
        hospitalApi.listAshaWorkers({ referral_id: referralId }),
      ]);
      setReferral(detail);
      setAshaWorkers(workers);
      const firstEligible = workers.find((w) => w.is_eligible);
      if (firstEligible) setSelectedAshaId(firstEligible.user_id);

      const hospId = user?.active_membership?.organization_id;
      if (hospId) {
        const [depts, docs] = await Promise.all([
          directoryApi.listDepartments(hospId),
          directoryApi.listDoctors({ hospital_id: hospId }),
        ]);
        setDepartments(depts);
        setDoctors(docs);
        const matchingDept = depts.find(
          (d) => d.name.toLowerCase() === detail.requested_department_name.toLowerCase()
        );
        setApptDeptId(matchingDept?.id ?? '');
        setApptDeptName(matchingDept?.name ?? detail.requested_department_name);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load referral details'));
    } finally {
      setLoading(false);
    }
  }, [referralId, user?.active_membership?.organization_id]);

  const fetchAshaWorkers = useCallback(async () => {
    if (!referralId) return;
    setAshaWorkersLoading(true);
    setAshaWorkersError(null);
    try {
      const workers = await hospitalApi.listAshaWorkers({ referral_id: referralId });
      setAshaWorkers(workers);
    } catch (err) {
      setAshaWorkersError(extractApiError(err, 'Failed to load ASHA workers'));
    } finally {
      setAshaWorkersLoading(false);
    }
  }, [referralId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleDownload = async (reportId: string, filename: string) => {
    try {
      const blob = await hospitalApi.downloadReportBlob(reportId);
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

  const handleStartReview = async () => {
    if (!referralId) return;
    setSubmitting(true);
    setError(null);
    try {
      const updated = await hospitalApi.startReview(referralId);
      setReferral(updated);
      setSuccessMsg('Referral moved to Under Review.');
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleModalSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!referralId || !modalType) return;
    setSubmitting(true);
    setModalError(null);
    setSuccessMsg(null);
    try {
      if (modalType === 'approve') {
        const updated = await hospitalApi.approveReferral(referralId, actionNotes);
        setReferral(updated);
        setSuccessMsg('Referral approved.');
      } else if (modalType === 'reject') {
        const updated = await hospitalApi.rejectReferral(referralId, actionNotes);
        setReferral(updated);
        setSuccessMsg('Referral rejected.');
      } else if (modalType === 'request_info') {
        const updated = await hospitalApi.requestMoreInfo(referralId, actionNotes);
        setReferral(updated);
        setSuccessMsg('More information requested from clinic.');
      } else if (modalType === 'appointment') {
        await hospitalApi.scheduleAppointment(referralId, {
          appointment_date: apptDate,
          appointment_time: apptTime,
          department_id: apptDeptId || undefined,
          department_name: apptDeptName || undefined,
          assigned_doctor_name: apptDoctor.trim() || undefined,
          instructions: apptInstructions.trim() || undefined,
        });
        await loadDetail();
        setSuccessMsg('Appointment scheduled and clinic notified.');
      } else if (modalType === 'asha') {
        await hospitalApi.assignAsha(referralId, selectedAshaId, actionNotes);
        await loadDetail();
        setSuccessMsg('ASHA worker assigned and notified.');
      } else if (modalType === 'asha_request') {
        if (ashaCategories.length === 0) {
          setModalError('Select at least one assistance category.');
          setSubmitting(false);
          return;
        }
        if (ashaDescription.trim().length < 3) {
          setModalError('Please describe the assistance required.');
          setSubmitting(false);
          return;
        }
        await hospitalApi.createAshaRequest(referralId, {
          assistance_categories: ashaCategories,
          assistance_description: ashaDescription.trim(),
          priority: ashaPriority,
          service_district: referral?.patient_overview.district,
          service_village: referral?.patient_overview.village ?? undefined,
          asha_user_id: selectedAshaId || undefined,
          notes: actionNotes.trim() || undefined,
        });
        await loadDetail();
        setSuccessMsg(
          selectedAshaId
            ? 'ASHA assistance request created and worker assigned.'
            : 'ASHA assistance request created and queued for allocation.'
        );
      } else if (modalType === 'asha_reassign') {
        if (!referral?.asha_assignment) return;
        if (ashaActionReason.trim().length < 3) {
          setModalError('Please provide a reason for reassignment.');
          setSubmitting(false);
          return;
        }
        await hospitalApi.reassignAsha(referral.asha_assignment.id, {
          new_asha_user_id: selectedAshaId,
          reason: ashaActionReason.trim(),
          notes: actionNotes.trim() || undefined,
        });
        await loadDetail();
        setSuccessMsg('ASHA worker reassigned and notified.');
      } else if (modalType === 'asha_cancel') {
        if (!referral?.asha_assignment) return;
        if (ashaActionReason.trim().length < 3) {
          setModalError('Please provide a reason for cancellation.');
          setSubmitting(false);
          return;
        }
        await hospitalApi.cancelAshaAssignment(
          referral.asha_assignment.id,
          ashaActionReason.trim()
        );
        await loadDetail();
        setSuccessMsg('ASHA assignment cancelled.');
      } else if (modalType === 'attendance') {
        const updated = await hospitalApi.confirmAttendance(
          referralId,
          actionNotes,
          markCompleted
        );
        setReferral(updated);
        setSuccessMsg(
          markCompleted
            ? 'Hospital attendance confirmed and referral completed.'
            : 'Hospital attendance confirmed.'
        );
      }
      setModalType(null);
      setActionNotes('');
    } catch (err) {
      setModalError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState message="Loading referral review..." />;
  if (!referral) {
    return (
      <EmptyState
        title="Referral not found"
        description={error ?? 'This referral could not be found for your hospital.'}
      />
    );
  }

  const closedForHospital =
    Boolean(
      referral.accepted_hospital_id && !referral.accepted_by_current_hospital
    ) ||
    referral.recipient_status === 'rejected' ||
    referral.recipient_status === 'withdrawn' ||
    referral.status === 'withdrawn';

  const canDecide =
    isReviewer &&
    !closedForHospital &&
    (referral.status === 'submitted' || referral.status === 'under_review');
  const hasActiveAppt = referral.appointments.some(
    (a) => a.status === 'scheduled' || a.status === 'rescheduled'
  );
  const canScheduleAppt =
    !closedForHospital &&
    !hasActiveAppt &&
    ['approved', 'awaiting_asha_allocation', 'asha_assigned', 'patient_contacted', 'visit_scheduled'].includes(
      referral.status
    );
  const canAssignAsha =
    !referral.asha_assignment &&
    ['approved', 'awaiting_asha_allocation', 'visit_scheduled'].includes(
      referral.status
    );
  const canConfirmAttendance = ![
    'submitted',
    'under_review',
    'more_info_requested',
    'rejected',
    'completed',
  ].includes(referral.status);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            to="/hospital/inbox"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-teal-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Referral Inbox</span>
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900">
              {referral.referral_code}
            </h1>
            <StatusBadge status={referral.urgency} />
            <StatusBadge status={referral.status} />
          </div>
          <p className="mt-1 text-sm text-slate-500">
            From {referral.referring_clinic_name} • Requested:{' '}
            {referral.requested_department_name}
          </p>
        </div>

        {/* Action Toolbar */}
        <div className="flex flex-wrap items-center gap-2">
          {isReviewer && referral.status === 'submitted' && (
            <Button
              variant="outline"
              disabled={submitting}
              onClick={() => void handleStartReview()}
            >
              <PlayCircle className="h-4 w-4" />
              <span>Start Review</span>
            </Button>
          )}
          {canDecide && (
            <>
              <Button
                onClick={() => {
                  setActionNotes('');
                  setModalType('approve');
                }}
              >
                <CheckCircle2 className="h-4 w-4" />
                <span>Approve</span>
              </Button>
              <Button
                variant="secondary"
                onClick={() => {
                  setActionNotes('');
                  setModalType('request_info');
                }}
              >
                <FileQuestion className="h-4 w-4" />
                <span>Request Info</span>
              </Button>
              <Button
                variant="outline"
                className="text-rose-700 border-rose-200 hover:bg-rose-50"
                onClick={() => {
                  setActionNotes('');
                  setModalType('reject');
                }}
              >
                <XCircle className="h-4 w-4" />
                <span>Reject</span>
              </Button>
            </>
          )}
          {canScheduleAppt && (
            <Button
              variant="secondary"
              onClick={() => {
                setApptDate(new Date().toISOString().slice(0, 10));
                setModalType('appointment');
              }}
            >
              <Calendar className="h-4 w-4" />
              <span>Schedule Appointment</span>
            </Button>
          )}
          {canAssignAsha && (
            <Button
              variant="outline"
              onClick={() => {
                setActionNotes('');
                setAshaCategories(['Patient contact']);
                setAshaDescription('');
                setAshaPriority('ROUTINE');
                setSelectedAshaId('');
                setModalError(null);
                setModalType('asha_request');
                void fetchAshaWorkers();
              }}
            >
              <Users className="h-4 w-4" />
              <span>Request ASHA Assistance</span>
            </Button>
          )}
          {canConfirmAttendance && (
            <Button
              onClick={() => {
                setActionNotes('');
                setModalType('attendance');
              }}
            >
              <UserCheck className="h-4 w-4" />
              <span>Confirm Attendance</span>
            </Button>
          )}
        </div>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}
      {successMsg && (
        <Alert type="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}

      {!referral.consent_active && (
        <div className="flex items-center gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>
            Patient consent is currently inactive/revoked. Diagnostic records and contact details are restricted.
          </span>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          {/* Patient Overview & Referring Clinic */}
          <div className="grid gap-6 sm:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Patient Overview
              </h2>
              <dl className="mt-3 space-y-2 text-sm">
                <div>
                  <dt className="text-xs text-slate-500">Name & ID</dt>
                  <dd className="font-semibold text-slate-900">
                    {referral.patient_overview.full_name}{' '}
                    <span className="font-mono text-xs text-indigo-700">
                      ({referral.patient_overview.patient_code})
                    </span>
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Age / Gender</dt>
                  <dd className="capitalize text-slate-800">
                    {referral.patient_overview.age_years ?? '—'} yrs •{' '}
                    {referral.patient_overview.gender}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Phone</dt>
                  <dd className="text-slate-800">{referral.patient_overview.phone}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Location</dt>
                  <dd className="text-slate-800">
                    {referral.patient_overview.village
                      ? `${referral.patient_overview.village}, `
                      : ''}
                    {referral.patient_overview.district}
                  </dd>
                </div>
              </dl>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Referring Clinic
              </h2>
              <dl className="mt-3 space-y-2 text-sm">
                <div>
                  <dt className="text-xs text-slate-500">Clinic Name</dt>
                  <dd className="font-semibold text-slate-900">
                    {referral.referring_clinic_details.name}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Contact</dt>
                  <dd className="text-slate-800">
                    {referral.referring_clinic_details.phone ?? '—'}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">District</dt>
                  <dd className="text-slate-800">
                    {referral.referring_clinic_details.district}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Submitted</dt>
                  <dd className="text-slate-800">
                    {new Date(referral.created_at).toLocaleString()}
                  </dd>
                </div>
              </dl>
            </div>
          </div>

          {/* Referral Details */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-3">
            <h2 className="text-base font-bold text-slate-900">Clinical Referral Details</h2>
            <div>
              <p className="text-xs text-slate-500">Referral Reason</p>
              <p className="mt-0.5 text-sm text-slate-900">{referral.referral_reason}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Clinical Notes</p>
              <p className="mt-0.5 text-sm text-slate-700">
                {referral.clinical_notes ?? '—'}
              </p>
            </div>
          </div>

          {/* Attached Diagnostic Records */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
            <h2 className="text-base font-bold text-slate-900">
              Authorized Diagnostic Records (Read-Only)
            </h2>
            {referral.attached_reports.length === 0 &&
            referral.attached_tests.length === 0 ? (
              <p className="text-sm text-slate-500">
                No diagnostic reports or tests attached to this referral.
              </p>
            ) : (
              <div className="space-y-3">
                {referral.attached_reports.map((rep) => (
                  <div
                    key={rep.id}
                    className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 p-3.5"
                  >
                    <div className="flex items-center gap-3">
                      <FileText className="h-4 w-4 text-indigo-600" />
                      <div>
                        <p className="text-sm font-semibold text-slate-900">
                          {rep.title}
                        </p>
                        <p className="text-xs text-slate-500">
                          {rep.original_filename}
                          {rep.diagnostic_centre ? ` • ${rep.diagnostic_centre}` : ''}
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
                        {t.standardized_name}{' '}
                        <span className="text-xs font-normal text-slate-500">
                          (Original: {t.raw_test_name})
                        </span>
                      </p>
                      <p className="text-xs text-slate-500">
                        {t.diagnostic_centre ? `${t.diagnostic_centre} • ` : ''}
                        {t.reference_range ? `Ref: ${t.reference_range} • ` : ''}
                        {t.test_date ?? 'No date'}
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

        {/* Monitoring & Activity Timeline */}
        <div className="space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Coordination & Monitoring
            </h2>

            <div>
              <p className="text-xs text-slate-500">Appointments</p>
              {referral.appointments.length === 0 ? (
                <p className="text-sm text-slate-600">Not scheduled yet</p>
              ) : (
                referral.appointments.map((a) => (
                  <div
                    key={a.id}
                    className="mt-1.5 rounded-lg border border-slate-200 p-2.5 text-xs"
                  >
                    <div className="flex items-center justify-between font-semibold">
                      <span>
                        {a.appointment_date} at {a.appointment_time.slice(0, 5)}
                      </span>
                      <StatusBadge status={a.status} />
                    </div>
                    <p className="mt-0.5 text-slate-500">
                      {a.department_name}
                      {a.assigned_doctor_name ? ` • ${a.assigned_doctor_name}` : ''}
                    </p>
                  </div>
                ))
              )}
            </div>

            <div>
              <p className="text-xs text-slate-500">ASHA Coordination</p>
              {referral.asha_assignment ? (
                <div className="mt-1 space-y-2 rounded-lg border border-slate-200 p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-semibold text-slate-900">
                      {referral.asha_assignment.asha_name ?? 'Unassigned (Pending Allocation)'}
                    </p>
                    <StatusBadge status={referral.asha_assignment.assignment_status} />
                  </div>
                  {referral.asha_assignment.asha_phone && (
                    <p className="text-slate-600">
                      Phone: {referral.asha_assignment.asha_phone}
                    </p>
                  )}
                  {referral.asha_assignment.assistance_categories?.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {referral.asha_assignment.assistance_categories.map((cat) => (
                        <span
                          key={cat}
                          className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800"
                        >
                          {cat}
                        </span>
                      ))}
                    </div>
                  )}
                  {referral.asha_assignment.assistance_description && (
                    <p className="text-slate-600">
                      {referral.asha_assignment.assistance_description}
                    </p>
                  )}
                  <p className="text-[11px] text-slate-500">
                    Priority: {referral.asha_assignment.priority}
                    {referral.asha_assignment.service_district
                      ? ` · Area: ${referral.asha_assignment.service_district}${
                          referral.asha_assignment.service_village
                            ? `, ${referral.asha_assignment.service_village}`
                            : ''
                        }`
                      : ''}
                  </p>
                  {referral.asha_assignment.is_active && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {!referral.asha_assignment.asha_user_id ? (
                        <Button
                          type="button"
                          variant="outline"
                          className="px-2 py-1 text-xs"
                          onClick={() => {
                            setActionNotes('');
                            setAshaSearch('');
                            setModalType('asha');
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
                            setActionNotes('');
                            setAshaActionReason('');
                            setAshaSearch('');
                            const alt = ashaWorkers.find(
                              (w) =>
                                w.is_eligible &&
                                w.user_id !== referral.asha_assignment?.asha_user_id
                            );
                            if (alt) setSelectedAshaId(alt.user_id);
                            setModalType('asha_reassign');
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
                          setAshaActionReason('');
                          setModalType('asha_cancel');
                        }}
                      >
                        Cancel
                      </Button>
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-sm text-slate-600">No ASHA assistance requested</p>
              )}

              {(referral.asha_assignment_history?.length ?? 0) > 1 && (
                <div className="mt-2 space-y-1.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Previous ASHA Records
                  </p>
                  {referral.asha_assignment_history
                    ?.filter((h) => h.id !== referral.asha_assignment?.id)
                    .map((h) => (
                      <div
                        key={h.id}
                        className="rounded-md border border-slate-100 bg-slate-50 px-2.5 py-1.5 text-[11px] text-slate-600"
                      >
                        <span className="font-medium text-slate-800">
                          {h.asha_name ?? 'Unassigned'}
                        </span>{' '}
                        — {h.assignment_status}
                        {(h.reassignment_reason || h.cancellation_reason) && (
                          <p className="text-slate-500">
                            Reason: {h.reassignment_reason ?? h.cancellation_reason}
                          </p>
                        )}
                      </div>
                    ))}
                </div>
              )}
            </div>

            {referral.attendance_confirmed_at && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-900">
                <p className="font-semibold">Attendance Confirmed</p>
                <p>
                  By {referral.attendance_confirmed_by_name ?? 'Hospital Staff'} on{' '}
                  {new Date(referral.attendance_confirmed_at).toLocaleString()}
                </p>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Activity History
            </h2>
            <ol className="mt-4 space-y-4 border-l-2 border-slate-200 pl-4">
              {referral.status_history.map((item) => (
                <li key={item.id} className="relative">
                  <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-indigo-600 ring-4 ring-white" />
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

      {/* Action Confirmation Modal */}
      <Modal
        open={modalType !== null}
        onClose={() => {
          setModalType(null);
          setModalError(null);
        }}
        title={
          modalType === 'approve'
            ? 'Approve Referral'
            : modalType === 'reject'
            ? 'Reject Referral'
            : modalType === 'request_info'
            ? 'Request Additional Information'
            : modalType === 'appointment'
            ? 'Schedule Hospital Appointment'
            : modalType === 'asha'
            ? 'Assign ASHA Worker'
            : modalType === 'asha_request'
            ? 'Request ASHA Community Assistance'
            : modalType === 'asha_reassign'
            ? 'Reassign ASHA Worker'
            : modalType === 'asha_cancel'
            ? 'Cancel ASHA Assignment'
            : 'Confirm Patient Attendance'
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
          {(modalType === 'approve' ||
            modalType === 'reject' ||
            modalType === 'request_info' ||
            modalType === 'attendance') && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                {modalType === 'reject'
                  ? 'Rejection Reason *'
                  : modalType === 'request_info'
                  ? 'Information Request Message *'
                  : 'Notes (Optional)'}
              </label>
              <textarea
                required={modalType === 'reject' || modalType === 'request_info'}
                minLength={modalType === 'reject' || modalType === 'request_info' ? 5 : 0}
                rows={3}
                value={actionNotes}
                onChange={(e) => setActionNotes(e.target.value)}
                placeholder="Enter details..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              {modalType === 'attendance' && (
                <label className="mt-3 flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={markCompleted}
                    onChange={(e) => setMarkCompleted(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-teal-600"
                  />
                  <span>Mark referral as Completed after confirming attendance</span>
                </label>
              )}
            </div>
          )}

          {modalType === 'appointment' && (
            <>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Department *
                </label>
                {departments.length > 0 ? (
                  <select
                    value={apptDeptId}
                    onChange={(e) => {
                      const id = e.target.value;
                      setApptDeptId(id);
                      const found = departments.find((d) => d.id === id);
                      setApptDeptName(found?.name ?? '');
                    }}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </select>
                ) : (
                  <Input
                    required
                    value={apptDeptName}
                    onChange={(e) => setApptDeptName(e.target.value)}
                  />
                )}
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  label="Appointment Date *"
                  type="date"
                  required
                  value={apptDate}
                  onChange={(e) => setApptDate(e.target.value)}
                />
                <Input
                  label="Appointment Time *"
                  type="time"
                  required
                  value={apptTime}
                  onChange={(e) => setApptTime(e.target.value)}
                />
              </div>
              {doctors.length > 0 ? (
                <div>
                  <label className="mb-1.5 block text-sm font-medium text-slate-700">
                    Assigned Doctor / Contact (Optional)
                  </label>
                  <select
                    value={apptDoctor}
                    onChange={(e) => setApptDoctor(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Any available specialist</option>
                    {doctors.map((doc) => (
                      <option key={doc.id} value={doc.full_name}>
                        {doc.full_name} ({doc.specialization})
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <Input
                  label="Assigned Doctor / Contact"
                  value={apptDoctor}
                  onChange={(e) => setApptDoctor(e.target.value)}
                  placeholder="e.g. Dr. Vikramaditya Rao"
                />
              )}
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Patient Instructions
                </label>
                <textarea
                  rows={2}
                  value={apptInstructions}
                  onChange={(e) => setApptInstructions(e.target.value)}
                  placeholder="Fasting requirements, OPD room, documents to bring..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </>
          )}

          {(modalType === 'asha' || modalType === 'asha_reassign') && (
            <>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Search ASHA Workers
                </label>
                <Input
                  value={ashaSearch}
                  onChange={(e) => setAshaSearch(e.target.value)}
                  placeholder="Filter by name, district, or village..."
                />
              </div>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Select Eligible ASHA Worker *
                </label>
                <select
                  required
                  value={selectedAshaId}
                  onChange={(e) => setSelectedAshaId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {ashaWorkers
                    .filter((w) => {
                      if (
                        modalType === 'asha_reassign' &&
                        w.user_id === referral.asha_assignment?.asha_user_id
                      ) {
                        return false;
                      }
                      const q = ashaSearch.trim().toLowerCase();
                      if (!q) return true;
                      return (
                        w.full_name.toLowerCase().includes(q) ||
                        (w.district ?? '').toLowerCase().includes(q) ||
                        (w.village ?? '').toLowerCase().includes(q) ||
                        (w.service_area_name ?? '').toLowerCase().includes(q)
                      );
                    })
                    .map((w) => (
                      <option
                        key={w.user_id}
                        value={w.user_id}
                        disabled={!w.is_eligible}
                      >
                        {w.matches_patient_location ? '[Location Match] ' : ''}
                        {w.full_name} ({w.service_area_name ?? w.district}) —{' '}
                        {w.active_assignments}/{w.max_active_assignments} active
                        {!w.is_eligible ? ' [Unavailable]' : ''}
                      </option>
                    ))}
                </select>
              </div>
              {modalType === 'asha_reassign' && (
                <div>
                  <label className="mb-1.5 block text-sm font-medium text-slate-700">
                    Reassignment Reason *
                  </label>
                  <textarea
                    required
                    rows={2}
                    value={ashaActionReason}
                    onChange={(e) => setAshaActionReason(e.target.value)}
                    placeholder="Explain why this assignment is being transferred..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              )}
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Outreach Instructions (Optional)
                </label>
                <textarea
                  rows={2}
                  value={actionNotes}
                  onChange={(e) => setActionNotes(e.target.value)}
                  placeholder="Instructions for patient contact or visit support..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </>
          )}

          {modalType === 'asha_request' && (
            <>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Assistance Categories *
                </label>
                <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                  {[
                    'Patient contact',
                    'Appointment reminders',
                    'Transportation coordination',
                    'Government health scheme guidance',
                    'Follow-up coordination',
                    'General patient support',
                  ].map((cat) => {
                    const checked = ashaCategories.includes(cat);
                    return (
                      <label
                        key={cat}
                        className={`flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs ${
                          checked
                            ? 'border-indigo-400 bg-indigo-50 text-indigo-900'
                            : 'border-slate-200 bg-white text-slate-700'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setAshaCategories((prev) => [...prev, cat]);
                            } else {
                              setAshaCategories((prev) => prev.filter((c) => c !== cat));
                            }
                          }}
                          className="h-3.5 w-3.5 rounded border-slate-300 text-indigo-600"
                        />
                        <span>{cat}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Priority
                  </label>
                  <select
                    value={ashaPriority}
                    onChange={(e) => setAshaPriority(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="ROUTINE">Routine</option>
                    <option value="URGENT">Urgent</option>
                    <option value="HIGH">High</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Patient Service Area
                  </label>
                  <p className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
                    {referral.patient_overview.district}
                    {referral.patient_overview.village
                      ? ` · ${referral.patient_overview.village}`
                      : ''}
                  </p>
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Description of Assistance Required *
                </label>
                <textarea
                  required
                  rows={2}
                  value={ashaDescription}
                  onChange={(e) => setAshaDescription(e.target.value)}
                  placeholder="Describe non-clinical coordination support needed..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                {ashaWorkersError ? (
                  <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                    <p className="font-medium">{ashaWorkersError}</p>
                    <button
                      type="button"
                      onClick={() => void fetchAshaWorkers()}
                      className="mt-1.5 font-semibold text-rose-700 underline hover:text-rose-900"
                    >
                      Retry loading ASHA workers
                    </button>
                  </div>
                ) : (
                  <SearchableSelect
                    label="Assign an ASHA worker immediately (Optional)"
                    placeholder="Search and select an ASHA worker"
                    searchPlaceholder="Search by name, district, mandal, or village..."
                    emptyText="No eligible ASHA workers found."
                    isLoading={ashaWorkersLoading}
                    value={selectedAshaId}
                    onChange={setSelectedAshaId}
                    options={ashaWorkers.map((w) => {
                      const locationParts = [
                        w.district,
                        w.mandal,
                        w.village ?? w.service_area_name,
                      ]
                        .filter(Boolean)
                        .join(' · ');
                      const metaParts = [
                        w.matches_patient_location ? 'Location Match' : null,
                        `Current workload: ${w.active_assignments}/${w.max_active_assignments}`,
                        w.is_eligible ? 'Eligible' : 'Unavailable',
                      ]
                        .filter(Boolean)
                        .join(' | ');
                      return {
                        value: w.user_id,
                        label: w.full_name,
                        badge: w.matches_patient_location ? 'Location Match' : undefined,
                        sublabel: locationParts || w.organization_name,
                        meta: metaParts,
                        disabled: !w.is_eligible,
                        searchText: `${w.full_name} ${w.district ?? ''} ${w.mandal ?? ''} ${w.village ?? ''} ${w.service_area_name ?? ''}`,
                      };
                    })}
                  />
                )}
              </div>
            </>
          )}

          {modalType === 'asha_cancel' && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Cancellation Reason *
              </label>
              <textarea
                required
                rows={3}
                value={ashaActionReason}
                onChange={(e) => setAshaActionReason(e.target.value)}
                placeholder="Explain why this ASHA assignment is being cancelled..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModalType(null)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={submitting}>
              {submitting ? 'Processing...' : 'Confirm'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
