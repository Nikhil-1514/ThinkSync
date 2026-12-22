import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Download, FileText, ShieldCheck } from 'lucide-react';
import { hospitalApi } from '../../api/hospital';
import { extractApiError } from '../../api/client';
import type {
  HospitalReferralDetail,
  HospitalReferralSummary,
} from '../../types/hospital';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DataTable, type Column } from '../../components/ui/DataTable';
import { LoadingState } from '../../components/ui/LoadingState';
import { Modal } from '../../components/ui/Modal';
import { SearchInput } from '../../components/ui/SearchInput';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const HospitalPatientRecordsPage: React.FC = () => {
  const navigate = useNavigate();
  const [referrals, setReferrals] = useState<HospitalReferralSummary[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedDetail, setSelectedDetail] = useState<HospitalReferralDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await hospitalApi.listReferrals({
          search: search.trim() || undefined,
          page_size: 50,
        });
        setReferrals(res.items);
      } catch (err) {
        setError(extractApiError(err, 'Failed to load authorized patient records'));
      } finally {
        setLoading(false);
      }
    };
    const t = setTimeout(() => void load(), 200);
    return () => clearTimeout(t);
  }, [search]);

  const openPatientRecords = async (referralId: string) => {
    setLoadingDetail(true);
    setError(null);
    try {
      const detail = await hospitalApi.getReferral(referralId);
      setSelectedDetail(detail);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load authorized records'));
    } finally {
      setLoadingDetail(false);
    }
  };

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

  const columns: Column<HospitalReferralSummary>[] = [
    {
      key: 'patient',
      header: 'Patient',
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.patient_name}</p>
          <p className="font-mono text-xs text-indigo-700">{r.patient_code}</p>
        </div>
      ),
    },
    {
      key: 'referral',
      header: 'Authorized Via Referral',
      render: (r) => (
        <span className="font-mono text-xs text-slate-700">{r.referral_code}</span>
      ),
    },
    {
      key: 'clinic',
      header: 'Referring Clinic',
      render: (r) => r.referring_clinic_name,
    },
    {
      key: 'status',
      header: 'Referral Status',
      render: (r) => <StatusBadge status={r.status} />,
    },
    {
      key: 'action',
      header: 'Records',
      render: (r) => (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            void openPatientRecords(r.id);
          }}
          className="text-xs font-semibold text-teal-700 hover:underline"
        >
          Open Patient Records
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          Authorized Patient Records
        </h1>
        <p className="text-sm text-slate-500">
          Access is strictly scoped to patients with active consent and submitted referrals to your hospital.
        </p>
      </div>

      <div className="flex items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-3 text-xs text-indigo-900">
        <ShieldCheck className="h-4 w-4 text-indigo-700 shrink-0" />
        <span>
          Diagnostic reports and test results are read-only and enforced by backend consent checks.
        </span>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      <SearchInput
        value={search}
        onChange={setSearch}
        placeholder="Search by patient name, Patient ID, or Referral ID..."
        className="max-w-sm"
      />

      <DataTable
        columns={columns}
        data={referrals}
        rowKey={(r) => r.id}
        isLoading={loading}
        emptyTitle="No authorized patient records"
        emptyDescription="Patients referred to your hospital will appear here."
        onRowClick={(r) => void openPatientRecords(r.id)}
      />

      <Modal
        open={loadingDetail || selectedDetail !== null}
        onClose={() => setSelectedDetail(null)}
        title={
          selectedDetail
            ? `${selectedDetail.patient_overview.full_name} (${selectedDetail.patient_overview.patient_code})`
            : 'Loading Patient Records...'
        }
        maxWidthClass="max-w-2xl"
      >
        {loadingDetail || !selectedDetail ? (
          <LoadingState message="Fetching authorized diagnostic records..." />
        ) : (
          <div className="space-y-5 text-sm">
            <div className="grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-2">
              <div>
                <p className="text-xs text-slate-500">Age / Gender</p>
                <p className="capitalize font-medium text-slate-900">
                  {selectedDetail.patient_overview.age_years ?? '—'} yrs •{' '}
                  {selectedDetail.patient_overview.gender}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Phone</p>
                <p className="font-medium text-slate-900">
                  {selectedDetail.patient_overview.phone}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Referring Clinic</p>
                <p className="font-medium text-slate-900">
                  {selectedDetail.referring_clinic_details.name}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Referral Status</p>
                <div className="mt-0.5">
                  <StatusBadge status={selectedDetail.status} />
                </div>
              </div>
            </div>

            {!selectedDetail.consent_active ? (
              <Alert
                type="error"
                message="Patient consent is currently inactive; diagnostic records are hidden."
              />
            ) : (
              <>
                <div>
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Attached Reports ({selectedDetail.attached_reports.length})
                  </h3>
                  {selectedDetail.attached_reports.length === 0 ? (
                    <p className="mt-1 text-xs text-slate-500">No attached reports.</p>
                  ) : (
                    <div className="mt-2 space-y-2">
                      {selectedDetail.attached_reports.map((rep) => (
                        <div
                          key={rep.id}
                          className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-3"
                        >
                          <div className="flex items-center gap-2.5">
                            <FileText className="h-4 w-4 text-indigo-600" />
                            <div>
                              <p className="font-semibold text-slate-900">{rep.title}</p>
                              <p className="text-xs text-slate-500">
                                {rep.diagnostic_centre ?? rep.original_filename}
                              </p>
                            </div>
                          </div>
                          <Button
                            variant="outline"
                            onClick={() =>
                              void handleDownload(rep.id, rep.original_filename)
                            }
                            className="px-2.5 py-1 text-xs"
                          >
                            <Download className="h-3.5 w-3.5" />
                            <span>Download</span>
                          </Button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Standardized Test History ({selectedDetail.attached_tests.length})
                  </h3>
                  {selectedDetail.attached_tests.length === 0 ? (
                    <p className="mt-1 text-xs text-slate-500">No attached test results.</p>
                  ) : (
                    <div className="mt-2 space-y-2">
                      {selectedDetail.attached_tests.map((t) => (
                        <div
                          key={t.id}
                          className="flex items-center justify-between rounded-lg border border-slate-200 p-3"
                        >
                          <div>
                            <p className="font-semibold text-slate-900">
                              {t.standardized_name}
                            </p>
                            <p className="text-xs text-slate-500">
                              {t.diagnostic_centre ?? t.raw_test_name}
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
              </>
            )}

            <div className="flex justify-end gap-2 border-t border-slate-100 pt-3">
              <Button variant="outline" onClick={() => setSelectedDetail(null)}>
                Close
              </Button>
              <Button
                onClick={() => {
                  const id = selectedDetail.id;
                  setSelectedDetail(null);
                  navigate(`/hospital/referrals/${id}`);
                }}
              >
                Open Full Referral Review
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
