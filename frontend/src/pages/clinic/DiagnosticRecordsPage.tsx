import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Download,
  FileText,
  FlaskConical,
  Plus,
  Trash2,
  Upload,
} from 'lucide-react';
import { clinicApi } from '../../api/clinic';
import { directoryApi, type DiagnosticCentreItem } from '../../api/directory';
import { extractApiError } from '../../api/client';
import { AP_DISTRICTS } from '../../constants/apLocations';
import type {
  DiagnosticTestInput,
  Patient,
  PatientDiagnostics,
} from '../../types/clinic';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { Input } from '../../components/ui/Input';
import { LoadingState } from '../../components/ui/LoadingState';
import {
  OTHER_OPTION_VALUE,
  SearchableSelect,
} from '../../components/ui/SearchableSelect';

const EMPTY_TEST_ROW = (): DiagnosticTestInput => ({
  raw_test_name: '',
  test_category: '',
  result_value: '',
  unit: '',
  reference_range: '',
  test_date: new Date().toISOString().slice(0, 10),
  diagnostic_centre: '',
  notes: '',
});

const ALLOWED_TYPES = ['application/pdf', 'image/jpeg', 'image/png'];
const MAX_MB = 15;

export const DiagnosticRecordsPage: React.FC = () => {
  const { patientId: routePatientId } = useParams<{ patientId: string }>();

  const [patients, setPatients] = useState<Patient[]>([]);
  const [centres, setCentres] = useState<DiagnosticCentreItem[]>([]);
  const [centreDistrictFilter, setCentreDistrictFilter] = useState('');
  const [loadingCentres, setLoadingCentres] = useState(true);
  const [selectedPatientId, setSelectedPatientId] = useState<string>(
    routePatientId ?? ''
  );
  const [diagnostics, setDiagnostics] = useState<PatientDiagnostics>({
    reports: [],
    tests: [],
    comparisons: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [dupWarning, setDupWarning] = useState<string | null>(null);

  // Report upload state
  const [reportTitle, setReportTitle] = useState('');
  const [reportRefNumber, setReportRefNumber] = useState('');
  const [reportCentreSelect, setReportCentreSelect] = useState('');
  const [reportCentre, setReportCentre] = useState('');
  const [reportCentreLocation, setReportCentreLocation] = useState('');
  const [reportDate, setReportDate] = useState('');
  const [reportFile, setReportFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  // Manual test entries state
  const [testCentreSelect, setTestCentreSelect] = useState('');
  const [testCentreManual, setTestCentreManual] = useState('');
  const [testCentreLocation, setTestCentreLocation] = useState('');
  const [testRows, setTestRows] = useState<DiagnosticTestInput[]>([
    EMPTY_TEST_ROW(),
  ]);
  const [linkedReportId, setLinkedReportId] = useState('');
  const [savingTests, setSavingTests] = useState(false);

  useEffect(() => {
    const loadPatientList = async () => {
      try {
        const [res, dcRes] = await Promise.all([
          clinicApi.listPatients({ page_size: 100 }),
          directoryApi.listDiagnosticCentres(),
        ]);
        setPatients(res.items);
        setCentres(dcRes);
        if (!routePatientId && res.items.length > 0 && !selectedPatientId) {
          setSelectedPatientId(res.items[0].id);
        }
      } catch (err) {
        setError(extractApiError(err, 'Failed to load patients'));
      } finally {
        setLoading(false);
        setLoadingCentres(false);
      }
    };
    void loadPatientList();
  }, [routePatientId, selectedPatientId]);

  const loadDiagnostics = useCallback(async () => {
    if (!selectedPatientId) {
      setDiagnostics({ reports: [], tests: [], comparisons: [] });
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await clinicApi.getPatientDiagnostics(selectedPatientId);
      setDiagnostics(data);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load diagnostic records'));
    } finally {
      setLoading(false);
    }
  }, [selectedPatientId]);

  useEffect(() => {
    void loadDiagnostics();
  }, [loadDiagnostics]);

  const handleUploadReport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPatientId || !reportFile) {
      setError('Please select a patient and a PDF, JPG, or PNG file.');
      return;
    }
    if (!ALLOWED_TYPES.includes(reportFile.type)) {
      setError('Unsupported file type. Only PDF, JPG/JPEG, and PNG files are allowed.');
      return;
    }
    if (reportFile.size > MAX_MB * 1024 * 1024) {
      setError(`File exceeds maximum allowed size of ${MAX_MB} MB.`);
      return;
    }

    if (reportCentreSelect === OTHER_OPTION_VALUE && !reportCentre.trim()) {
      setError('Please enter the manual diagnostic centre name.');
      return;
    }

    setUploading(true);
    setError(null);
    setSuccessMsg(null);
    setDupWarning(null);
    try {
      const fd = new FormData();
      fd.append('file', reportFile);
      fd.append('title', reportTitle.trim());
      if (reportRefNumber.trim()) fd.append('report_reference_number', reportRefNumber.trim());
      if (reportCentreSelect && reportCentreSelect !== OTHER_OPTION_VALUE) {
        fd.append('diagnostic_centre_id', reportCentreSelect);
      } else if (reportCentre.trim()) {
        const combined = reportCentreLocation.trim()
          ? `${reportCentre.trim()} (${reportCentreLocation.trim()})`
          : reportCentre.trim();
        fd.append('diagnostic_centre', combined);
      }
      if (reportDate) fd.append('report_date', reportDate);

      const createdReport = await clinicApi.uploadReport(selectedPatientId, fd);
      setReportTitle('');
      setReportRefNumber('');
      setReportCentreSelect('');
      setReportCentre('');
      setReportCentreLocation('');
      setReportDate('');
      setReportFile(null);
      if (createdReport.duplicate_warning) {
        setDupWarning(createdReport.duplicate_warning);
      }
      setSuccessMsg('Diagnostic report uploaded securely.');
      await loadDiagnostics();
    } catch (err) {
      setError(extractApiError(err, 'Failed to upload diagnostic report'));
    } finally {
      setUploading(false);
    }
  };

  const handleSaveTests = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPatientId) return;

    const validRows = testRows.filter(
      (r) => r.raw_test_name.trim() && r.result_value.trim()
    );
    if (validRows.length === 0) {
      setError('Enter at least one test name and result value.');
      return;
    }

    if (testCentreSelect === OTHER_OPTION_VALUE && !testCentreManual.trim()) {
      setError('Please enter the manual diagnostic centre name for these test results.');
      return;
    }

    setSavingTests(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const resolvedManualCentre =
        testCentreSelect === OTHER_OPTION_VALUE && testCentreManual.trim()
          ? testCentreLocation.trim()
            ? `${testCentreManual.trim()} (${testCentreLocation.trim()})`
            : testCentreManual.trim()
          : undefined;

      await clinicApi.addDiagnosticTests(
        selectedPatientId,
        validRows.map((r) => ({
          ...r,
          raw_test_name: r.raw_test_name.trim(),
          result_value: r.result_value.trim(),
          test_category: r.test_category?.trim() || undefined,
          unit: r.unit?.trim() || undefined,
          reference_range: r.reference_range?.trim() || undefined,
          test_date: r.test_date || undefined,
          diagnostic_centre_id:
            testCentreSelect && testCentreSelect !== OTHER_OPTION_VALUE
              ? testCentreSelect
              : undefined,
          diagnostic_centre: resolvedManualCentre,
          notes: r.notes?.trim() || undefined,
          report_id: linkedReportId || undefined,
        }))
      );
      setTestRows([EMPTY_TEST_ROW()]);
      setTestCentreSelect('');
      setTestCentreManual('');
      setTestCentreLocation('');
      setLinkedReportId('');
      setSuccessMsg('Diagnostic test results standardized and saved.');
      await loadDiagnostics();
    } catch (err) {
      setError(extractApiError(err, 'Failed to save diagnostic tests'));
    } finally {
      setSavingTests(false);
    }
  };

  const handleVerificationChange = async (
    reportId: string,
    status: 'pending' | 'verified' | 'needs_review'
  ) => {
    try {
      await clinicApi.updateReportVerification(reportId, status);
      setSuccessMsg('Document verification status updated.');
      await loadDiagnostics();
    } catch (err) {
      setError(extractApiError(err, 'Failed to update verification status'));
    }
  };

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

  const updateRow = (idx: number, patch: Partial<DiagnosticTestInput>) => {
    setTestRows((prev) =>
      prev.map((row, i) => (i === idx ? { ...row, ...patch } : row))
    );
  };

  const selectedPatient = patients.find((p) => p.id === selectedPatientId);
  const filteredCentres = centreDistrictFilter
    ? centres.filter((c) => c.district.toLowerCase() === centreDistrictFilter.toLowerCase())
    : centres;
  const centreOptions = filteredCentres.map((c) => ({
    value: c.id,
    label: c.name,
    sublabel: `${c.centre_type} • ${c.district}${c.mandal ? `, ${c.mandal}` : ''}`,
    searchText: `${c.location ?? ''} ${c.centre_code}`,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          {routePatientId && (
            <Link
              to={`/clinic/patients/${routePatientId}`}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-teal-700"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Back to Patient Profile</span>
            </Link>
          )}
          <h1 className="mt-1 text-xl font-bold text-slate-900">
            Diagnostic Records
          </h1>
          <p className="text-sm text-slate-500">
            Upload original lab reports (PDF/Image) and record standardized diagnostic test results.
          </p>
        </div>

        {!routePatientId && patients.length > 0 && (
          <div className="w-full sm:w-72">
            <label className="mb-1 block text-xs font-medium text-slate-600">
              Select Patient
            </label>
            <select
              value={selectedPatientId}
              onChange={(e) => setSelectedPatientId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
            >
              {patients.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.full_name} ({p.patient_code})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}
      {dupWarning && (
        <Alert type="info" message={`Duplicate Warning: ${dupWarning}`} onDismiss={() => setDupWarning(null)} />
      )}
      {successMsg && (
        <Alert type="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}

      {!selectedPatientId && !loading ? (
        <EmptyState
          title="No patients available"
          description="Register a patient first before uploading diagnostic reports or recording test results."
        />
      ) : (
        <>
          {selectedPatient && (
            <div className="rounded-xl border border-sky-200 bg-sky-50/60 px-4 py-3 text-sm text-slate-800">
              Viewing diagnostics for{' '}
              <strong className="text-slate-900">{selectedPatient.full_name}</strong>{' '}
              <span className="font-mono text-xs text-sky-700">
                ({selectedPatient.patient_code})
              </span>
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-2">
            {/* A. Upload Original Report */}
            <form
              onSubmit={handleUploadReport}
              className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
            >
              <div className="flex items-center gap-2">
                <Upload className="h-4 w-4 text-sky-600" />
                <h2 className="text-base font-bold text-slate-900">
                  Upload Diagnostic Report
                </h2>
              </div>
              <p className="text-xs text-slate-500">
                Accepted formats: PDF, JPG/JPEG, PNG (max {MAX_MB} MB). Files are stored privately.
              </p>

              <Input
                label="Report Title *"
                required
                value={reportTitle}
                onChange={(e) => setReportTitle(e.target.value)}
                placeholder="e.g. Complete Blood Count & Sugar Panel"
              />
              <Input
                label="Report Reference Number (Optional)"
                value={reportRefNumber}
                onChange={(e) => setReportRefNumber(e.target.value)}
                placeholder="e.g. LAB-2026-4412"
              />
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-600">
                  Filter Centres by District (Optional)
                </label>
                <select
                  value={centreDistrictFilter}
                  onChange={(e) => setCentreDistrictFilter(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-700"
                >
                  <option value="">All Andhra Pradesh Districts ({centres.length} centres)</option>
                  {AP_DISTRICTS.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </div>

              <SearchableSelect
                label="Diagnostic Centre"
                placeholder="Search AP diagnostic centre..."
                options={centreOptions}
                value={reportCentreSelect}
                onChange={setReportCentreSelect}
                includeOtherOption
                isLoading={loadingCentres}
              />

              {reportCentreSelect === OTHER_OPTION_VALUE && (
                <div className="grid gap-3 sm:grid-cols-2 rounded-xl border border-sky-200 bg-sky-50/50 p-3">
                  <Input
                    label="Centre Name *"
                    required
                    value={reportCentre}
                    onChange={(e) => setReportCentre(e.target.value)}
                    placeholder="e.g. Sri Sai Diagnostics"
                  />
                  <Input
                    label="Location / District"
                    value={reportCentreLocation}
                    onChange={(e) => setReportCentreLocation(e.target.value)}
                    placeholder="e.g. Anakapalli"
                  />
                </div>
              )}

              <Input
                label="Report Date"
                type="date"
                value={reportDate}
                onChange={(e) => setReportDate(e.target.value)}
              />
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700">
                  Report File *
                </label>
                <input
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png"
                  onChange={(e) => setReportFile(e.target.files?.[0] ?? null)}
                  className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border file:border-slate-300 file:bg-slate-50 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-slate-700 hover:file:bg-slate-100"
                />
              </div>

              <Button type="submit" variant="secondary" isLoading={uploading}>
                <Upload className="h-4 w-4" />
                <span>{uploading ? 'Uploading...' : 'Upload Report'}</span>
              </Button>
            </form>

            {/* B. Manual Standardized Test Entry */}
            <form
              onSubmit={handleSaveTests}
              className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <FlaskConical className="h-4 w-4 text-teal-600" />
                  <h2 className="text-base font-bold text-slate-900">
                    Enter Test Results
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => setTestRows((prev) => [...prev, EMPTY_TEST_ROW()])}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Add Row</span>
                </button>
              </div>
              <p className="text-xs text-slate-500">
                Common abbreviations (e.g. CBC, Hb, FBS, RBS, BP) are automatically mapped to standardized names while preserving your original entry.
              </p>

              <SearchableSelect
                label="Diagnostic Centre (Optional)"
                placeholder="Search AP diagnostic centre..."
                options={centreOptions}
                value={testCentreSelect}
                onChange={setTestCentreSelect}
                includeOtherOption
                isLoading={loadingCentres}
              />

              {testCentreSelect === OTHER_OPTION_VALUE && (
                <div className="grid gap-3 sm:grid-cols-2 rounded-xl border border-sky-200 bg-sky-50/50 p-3">
                  <Input
                    label="Centre Name *"
                    required
                    value={testCentreManual}
                    onChange={(e) => setTestCentreManual(e.target.value)}
                    placeholder="e.g. Local Lab"
                  />
                  <Input
                    label="Location / District"
                    value={testCentreLocation}
                    onChange={(e) => setTestCentreLocation(e.target.value)}
                    placeholder="e.g. Guntur"
                  />
                </div>
              )}

              {diagnostics.reports.length > 0 && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Associate with Uploaded Report (Optional)
                  </label>
                  <select
                    value={linkedReportId}
                    onChange={(e) => setLinkedReportId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Standalone manual entry</option>
                    {diagnostics.reports.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.title} ({r.original_filename})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="space-y-4 max-h-80 overflow-y-auto pr-1">
                {testRows.map((row, idx) => (
                  <div
                    key={idx}
                    className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-3"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-600">
                        Test #{idx + 1}
                      </span>
                      {testRows.length > 1 && (
                        <button
                          type="button"
                          onClick={() =>
                            setTestRows((prev) => prev.filter((_, i) => i !== idx))
                          }
                          className="text-rose-600 hover:text-rose-700"
                          aria-label="Remove test row"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      <Input
                        placeholder="Test name (e.g. Hb, FBS) *"
                        value={row.raw_test_name}
                        onChange={(e) =>
                          updateRow(idx, { raw_test_name: e.target.value })
                        }
                      />
                      <Input
                        placeholder="Category (optional)"
                        value={row.test_category ?? ''}
                        onChange={(e) =>
                          updateRow(idx, { test_category: e.target.value })
                        }
                      />
                      <Input
                        placeholder="Result value (e.g. 9.4) *"
                        value={row.result_value}
                        onChange={(e) =>
                          updateRow(idx, { result_value: e.target.value })
                        }
                      />
                      <Input
                        placeholder="Unit (e.g. g/dL, mg/dL)"
                        value={row.unit ?? ''}
                        onChange={(e) => updateRow(idx, { unit: e.target.value })}
                      />
                      <Input
                        placeholder="Reference range (e.g. 12.0-15.5)"
                        value={row.reference_range ?? ''}
                        onChange={(e) =>
                          updateRow(idx, { reference_range: e.target.value })
                        }
                      />
                      <Input
                        type="date"
                        value={row.test_date ?? ''}
                        onChange={(e) =>
                          updateRow(idx, { test_date: e.target.value })
                        }
                      />
                    </div>
                  </div>
                ))}
              </div>

              <Button type="submit" isLoading={savingTests}>
                {savingTests ? 'Saving...' : 'Save Test Results'}
              </Button>
            </form>
          </div>

          {/* Diagnostic Comparison View */}
          {!loading && diagnostics.comparisons.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <h2 className="text-base font-bold text-slate-900">
                Diagnostic Comparison View (Latest vs. Previous)
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Side-by-side comparison of standardized tests over time. Original values and units are preserved verbatim.
              </p>
              <div className="mt-4 overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-2.5 text-left">Standardized Test</th>
                      <th className="px-4 py-2.5 text-left">Original Entry</th>
                      <th className="px-4 py-2.5 text-left">Latest Result</th>
                      <th className="px-4 py-2.5 text-left">Previous Result</th>
                      <th className="px-4 py-2.5 text-left">Entries</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {diagnostics.comparisons.map((cmp) => (
                      <tr key={cmp.standardized_name}>
                        <td className="px-4 py-3 font-semibold text-slate-900">
                          {cmp.standardized_name}
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          {cmp.latest.raw_test_name}
                        </td>
                        <td className="px-4 py-3">
                          <span className="font-semibold text-teal-700">
                            {cmp.latest.result_value} {cmp.latest.unit ?? ''}
                          </span>
                          <span className="block text-xs text-slate-400">
                            {cmp.latest.test_date ?? 'No date'}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          {cmp.previous ? (
                            <>
                              <span className="font-medium text-slate-700">
                                {cmp.previous.result_value} {cmp.previous.unit ?? ''}
                              </span>
                              <span className="block text-xs text-slate-400">
                                {cmp.previous.test_date ?? 'No date'}
                              </span>
                            </>
                          ) : (
                            <span className="text-xs text-slate-400">Single entry</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {cmp.history.length}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
          {loading ? (
            <LoadingState message="Loading diagnostic history..." />
          ) : (
            <div className="grid gap-6 lg:grid-cols-2">
              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
                <h2 className="text-base font-bold text-slate-900">
                  Uploaded Documents ({diagnostics.reports.length})
                </h2>
                {diagnostics.reports.length === 0 ? (
                  <p className="mt-3 text-sm text-slate-500">
                    No uploaded documents for this patient.
                  </p>
                ) : (
                  <div className="mt-4 space-y-3">
                    {diagnostics.reports.map((rep) => (
                      <div
                        key={rep.id}
                        className="rounded-xl border border-slate-200 p-3.5 space-y-2.5"
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex items-start gap-3 min-w-0">
                            <FileText className="mt-0.5 h-4 w-4 text-sky-600 shrink-0" />
                            <div className="min-w-0">
                              <p className="truncate text-sm font-semibold text-slate-900">
                                {rep.title}
                              </p>
                              <p className="text-xs text-slate-500">
                                {rep.diagnostic_centre ?? 'Clinic Upload'}
                                {rep.report_reference_number ? ` • Ref: ${rep.report_reference_number}` : ''}
                                {rep.report_date ? ` • ${rep.report_date}` : ''}
                              </p>
                              <p className="text-[11px] text-slate-400">
                                Uploaded by {rep.uploaded_by_name ?? 'Staff'} on{' '}
                                {new Date(rep.created_at).toLocaleDateString()}
                              </p>
                            </div>
                          </div>
                          <Button
                            variant="outline"
                            onClick={() =>
                              handleDownload(rep.id, rep.original_filename)
                            }
                            className="px-3 py-1.5 text-xs shrink-0"
                          >
                            <Download className="h-3.5 w-3.5" />
                            <span>Download</span>
                          </Button>
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2 text-xs">
                          <span className="text-slate-500">
                            Verification:{' '}
                            {rep.verified_by_name
                              ? `Verified by ${rep.verified_by_name}`
                              : 'Awaiting verification'}
                          </span>
                          <select
                            value={rep.extraction_status}
                            onChange={(e) =>
                              void handleVerificationChange(
                                rep.id,
                                e.target.value as 'pending' | 'verified' | 'needs_review'
                              )
                            }
                            className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-700"
                          >
                            <option value="pending">Pending</option>
                            <option value="verified">Verified</option>
                            <option value="needs_review">Needs Review</option>
                          </select>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
                <h2 className="text-base font-bold text-slate-900">
                  Individual Test Entries ({diagnostics.tests.length})
                </h2>
                {diagnostics.tests.length === 0 ? (
                  <p className="mt-3 text-sm text-slate-500">
                    No diagnostic test entries recorded yet.
                  </p>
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
                            {test.standardized_code && (
                              <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">
                                {test.standardized_code}
                              </span>
                            )}
                          </div>
                          <span className="font-semibold text-teal-700">
                            {test.result_value} {test.unit ?? ''}
                          </span>
                        </div>
                        <div className="mt-1 flex flex-wrap gap-3 text-xs text-slate-500">
                          <span>Original: {test.raw_test_name}</span>
                          {test.diagnostic_centre && (
                            <span>Centre: {test.diagnostic_centre}</span>
                          )}
                          {test.reference_range && (
                            <span>Ref: {test.reference_range}</span>
                          )}
                          {test.test_date && <span>Date: {test.test_date}</span>}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
