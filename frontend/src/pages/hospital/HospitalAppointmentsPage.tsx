import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Calendar, PlusCircle, XCircle } from 'lucide-react';
import { hospitalApi } from '../../api/hospital';
import {
  directoryApi,
  type DirectoryDepartmentItem,
} from '../../api/directory';
import { extractApiError } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import type {
  AppointmentStatus,
  HospitalAppointment,
  HospitalReferralSummary,
} from '../../types/hospital';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DataTable, type Column } from '../../components/ui/DataTable';
import { Input } from '../../components/ui/Input';
import { Modal } from '../../components/ui/Modal';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const HospitalAppointmentsPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [appointments, setAppointments] = useState<HospitalAppointment[]>([]);
  const [eligibleReferrals, setEligibleReferrals] = useState<HospitalReferralSummary[]>([]);
  const [departments, setDepartments] = useState<DirectoryDepartmentItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<'' | AppointmentStatus>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalError, setModalError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [selected, setSelected] = useState<HospitalAppointment | null>(null);
  const [mode, setMode] = useState<'schedule' | 'reschedule' | 'cancel' | null>(null);

  // Schedule state
  const [schedRefId, setSchedRefId] = useState('');
  const [schedDeptId, setSchedDeptId] = useState('');
  const [schedDeptName, setSchedDeptName] = useState('');
  const [schedDoctor, setSchedDoctor] = useState('');
  const [schedInstructions, setSchedInstructions] = useState('');

  // Date/Time & Reason state
  const [newDate, setNewDate] = useState('');
  const [newTime, setNewTime] = useState('10:00');
  const [rescheduleReason, setRescheduleReason] = useState('');
  const [cancelReason, setCancelReason] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [list, approvedRefs] = await Promise.all([
        hospitalApi.listAppointments(statusFilter || undefined),
        hospitalApi.listReferrals({ status: 'approved', page_size: 50 }),
      ]);
      setAppointments(list);
      const activeRefIds = new Set(
        list
          .filter((a) => a.status === 'scheduled' || a.status === 'rescheduled')
          .map((a) => a.referral_id)
      );
      const available = approvedRefs.items.filter((r) => !activeRefIds.has(r.id));
      setEligibleReferrals(available);
      if (available.length > 0 && !schedRefId) {
        setSchedRefId(available[0].id);
        setSchedDeptName(available[0].requested_department_name);
      }

      const hospId = user?.active_membership?.organization_id;
      if (hospId) {
        const depts = await directoryApi.listDepartments(hospId);
        setDepartments(depts);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load appointments'));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, schedRefId, user?.active_membership?.organization_id]);

  useEffect(() => {
    void load();
  }, [load]);

  const openScheduleModal = () => {
    setModalError(null);
    setNewDate(new Date().toISOString().slice(0, 10));
    setNewTime('10:00');
    setSchedDoctor('');
    setSchedInstructions('');
    if (eligibleReferrals.length > 0) {
      const first = eligibleReferrals[0];
      setSchedRefId(first.id);
      const matchedDept = departments.find(
        (d) => d.name.toLowerCase() === first.requested_department_name.toLowerCase()
      );
      setSchedDeptId(matchedDept?.id ?? '');
      setSchedDeptName(matchedDept?.name ?? first.requested_department_name);
    }
    setMode('schedule');
  };

  const handleSubmitModal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mode) return;
    setSubmitting(true);
    setModalError(null);
    setSuccessMsg(null);
    try {
      if (mode === 'schedule') {
        await hospitalApi.scheduleAppointment(schedRefId, {
          appointment_date: newDate,
          appointment_time: newTime,
          department_id: schedDeptId || undefined,
          department_name: schedDeptName || undefined,
          assigned_doctor_name: schedDoctor.trim() || undefined,
          instructions: schedInstructions.trim() || undefined,
        });
        setSuccessMsg('Appointment scheduled and clinic notified.');
      } else if (mode === 'reschedule' && selected) {
        await hospitalApi.updateAppointment(selected.id, {
          appointment_date: newDate,
          appointment_time: newTime,
          reschedule_reason: rescheduleReason.trim() || undefined,
        });
        setSuccessMsg('Appointment rescheduled and clinic notified.');
      } else if (mode === 'cancel' && selected) {
        await hospitalApi.updateAppointment(selected.id, {
          status: 'cancelled',
          cancellation_reason: cancelReason,
        });
        setSuccessMsg('Appointment cancelled and clinic notified.');
      }
      setMode(null);
      setSelected(null);
      setRescheduleReason('');
      setCancelReason('');
      await load();
    } catch (err) {
      setModalError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const columns: Column<HospitalAppointment>[] = [
    {
      key: 'referral',
      header: 'Referral',
      render: (a) => (
        <button
          type="button"
          onClick={() => navigate(`/hospital/referrals/${a.referral_id}`)}
          className="font-mono text-xs font-semibold text-indigo-700 hover:underline"
        >
          {a.referral_code ?? a.referral_id}
        </button>
      ),
    },
    {
      key: 'patient',
      header: 'Patient',
      render: (a) => (
        <div>
          <p className="font-medium text-slate-900">{a.patient_name ?? '—'}</p>
          <p className="font-mono text-xs text-slate-500">{a.patient_code ?? ''}</p>
        </div>
      ),
    },
    { key: 'dept', header: 'Department', render: (a) => a.department_name },
    {
      key: 'slot',
      header: 'Date & Time',
      render: (a) => `${a.appointment_date} • ${a.appointment_time.slice(0, 5)}`,
    },
    {
      key: 'doctor',
      header: 'Doctor / Contact',
      render: (a) => a.assigned_doctor_name ?? '—',
    },
    {
      key: 'status',
      header: 'Status',
      render: (a) => <StatusBadge status={a.status} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (a) =>
        a.status === 'scheduled' || a.status === 'rescheduled' ? (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setModalError(null);
                setSelected(a);
                setNewDate(a.appointment_date);
                setNewTime(a.appointment_time.slice(0, 5));
                setRescheduleReason('');
                setMode('reschedule');
              }}
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:underline"
            >
              <Calendar className="h-3.5 w-3.5" />
              <span>Reschedule</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setModalError(null);
                setSelected(a);
                setCancelReason('');
                setMode('cancel');
              }}
              className="inline-flex items-center gap-1 text-xs font-semibold text-rose-700 hover:underline"
            >
              <XCircle className="h-3.5 w-3.5" />
              <span>Cancel</span>
            </button>
          </div>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Hospital Appointments</h1>
          <p className="text-sm text-slate-500">
            Schedule approved referrals, reschedule visits, or cancel with reason.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as '' | AppointmentStatus)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          >
            <option value="">All Statuses</option>
            <option value="scheduled">Scheduled</option>
            <option value="rescheduled">Rescheduled</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
            <option value="missed">Missed</option>
          </select>

          <Button
            onClick={openScheduleModal}
            disabled={eligibleReferrals.length === 0}
            title={
              eligibleReferrals.length === 0
                ? 'No approved referrals awaiting appointment'
                : 'Schedule appointment'
            }
          >
            <PlusCircle className="h-4 w-4" />
            <span>Schedule Appointment</span>
          </Button>
        </div>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}
      {successMsg && (
        <Alert type="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}

      <DataTable
        columns={columns}
        data={appointments}
        rowKey={(a) => a.id}
        isLoading={loading}
        emptyTitle="No appointments scheduled"
        emptyDescription="Approve a referral and schedule an appointment to see it here."
      />

      <Modal
        open={mode !== null}
        onClose={() => {
          setMode(null);
          setModalError(null);
        }}
        title={
          mode === 'schedule'
            ? 'Schedule Appointment'
            : mode === 'reschedule'
            ? 'Reschedule Appointment'
            : 'Cancel Appointment'
        }
      >
        <form onSubmit={handleSubmitModal} className="space-y-4">
          {modalError && (
            <Alert
              type="error"
              message={modalError}
              onDismiss={() => setModalError(null)}
            />
          )}

          {mode === 'schedule' && (
            <>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Approved Referral *
                </label>
                <select
                  required
                  value={schedRefId}
                  onChange={(e) => {
                    const id = e.target.value;
                    setSchedRefId(id);
                    const ref = eligibleReferrals.find((r) => r.id === id);
                    if (ref) {
                      const d = departments.find(
                        (dept) =>
                          dept.name.toLowerCase() ===
                          ref.requested_department_name.toLowerCase()
                      );
                      setSchedDeptId(d?.id ?? '');
                      setSchedDeptName(d?.name ?? ref.requested_department_name);
                    }
                  }}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {eligibleReferrals.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.referral_code} — {r.patient_name} ({r.requested_department_name})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Department *
                </label>
                {departments.length > 0 ? (
                  <select
                    value={schedDeptId}
                    onChange={(e) => {
                      setSchedDeptId(e.target.value);
                      const d = departments.find((x) => x.id === e.target.value);
                      setSchedDeptName(d?.name ?? '');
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
                    value={schedDeptName}
                    onChange={(e) => setSchedDeptName(e.target.value)}
                  />
                )}
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  label="Appointment Date *"
                  type="date"
                  required
                  value={newDate}
                  onChange={(e) => setNewDate(e.target.value)}
                />
                <Input
                  label="Appointment Time *"
                  type="time"
                  required
                  value={newTime}
                  onChange={(e) => setNewTime(e.target.value)}
                />
              </div>
              <Input
                label="Doctor Name (Optional)"
                value={schedDoctor}
                onChange={(e) => setSchedDoctor(e.target.value)}
                placeholder="e.g. Dr. Vikramaditya Rao"
              />
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Preparation Instructions (Optional)
                </label>
                <textarea
                  rows={2}
                  value={schedInstructions}
                  onChange={(e) => setSchedInstructions(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </>
          )}

          {mode === 'reschedule' && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  label="New Date *"
                  type="date"
                  required
                  value={newDate}
                  onChange={(e) => setNewDate(e.target.value)}
                />
                <Input
                  label="New Time *"
                  type="time"
                  required
                  value={newTime}
                  onChange={(e) => setNewTime(e.target.value)}
                />
              </div>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Rescheduling Reason
                </label>
                <textarea
                  rows={2}
                  value={rescheduleReason}
                  onChange={(e) => setRescheduleReason(e.target.value)}
                  placeholder="Reason for rescheduling..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </>
          )}

          {mode === 'cancel' && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Cancellation Reason *
              </label>
              <textarea
                required
                minLength={3}
                rows={3}
                value={cancelReason}
                onChange={(e) => setCancelReason(e.target.value)}
                placeholder="Reason for cancelling this appointment..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setMode(null)}>
              Close
            </Button>
            <Button type="submit" isLoading={submitting}>
              {submitting ? 'Updating...' : 'Confirm'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
