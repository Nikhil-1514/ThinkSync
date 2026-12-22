import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronLeft, ChevronRight, UserPlus } from 'lucide-react';
import { clinicApi } from '../../api/clinic';
import { extractApiError } from '../../api/client';
import type { Patient } from '../../types/clinic';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { DataTable, type Column } from '../../components/ui/DataTable';
import { SearchInput } from '../../components/ui/SearchInput';
import { StatusBadge } from '../../components/ui/StatusBadge';

export const PatientsPage: React.FC = () => {
  const navigate = useNavigate();
  const [patients, setPatients] = useState<Patient[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadPatients = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await clinicApi.listPatients({
        search: search.trim() || undefined,
        page,
        page_size: pageSize,
      });
      setPatients(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load patients'));
    } finally {
      setLoading(false);
    }
  }, [page, search]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadPatients();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadPatients]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const columns: Column<Patient>[] = [
    {
      key: 'code',
      header: 'Patient ID',
      render: (p) => (
        <span className="font-mono text-xs font-semibold text-sky-700">
          {p.patient_code}
        </span>
      ),
    },
    {
      key: 'name',
      header: 'Full Name',
      render: (p) => (
        <div>
          <p className="font-medium text-slate-900">{p.full_name}</p>
          <p className="text-xs text-slate-500 capitalize">
            {p.gender}
            {p.age_years !== null && p.age_years !== undefined ? ` • ${p.age_years} yrs` : ''}
          </p>
        </div>
      ),
    },
    { key: 'phone', header: 'Phone', render: (p) => p.phone },
    {
      key: 'location',
      header: 'Location',
      render: (p) => (
        <span className="text-slate-600">
          {p.village ? `${p.village}, ` : ''}
          {p.district}
        </span>
      ),
    },
    {
      key: 'registered',
      header: 'Registered',
      render: (p) => new Date(p.created_at).toLocaleDateString(),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (p) => (
        <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            onClick={() => navigate(`/clinic/patients/${p.id}`)}
            className="text-xs font-semibold text-teal-700 hover:underline"
          >
            View Profile
          </button>
          <span className="text-slate-300">|</span>
          <button
            type="button"
            onClick={() => navigate(`/clinic/patients/${p.id}/records`)}
            className="text-xs font-semibold text-sky-700 hover:underline"
          >
            Diagnostics
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Patients</h1>
          <p className="text-sm text-slate-500">
            Search, register, and manage patients in your clinic.
          </p>
        </div>
        <Button onClick={() => navigate('/clinic/patients/new')}>
          <UserPlus className="h-4 w-4" />
          <span>Register Patient</span>
        </Button>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <SearchInput
          value={search}
          onChange={(val) => {
            setPage(1);
            setSearch(val);
          }}
          placeholder="Search by Patient ID, full name, or phone..."
          className="w-full sm:max-w-sm"
        />
        <div className="text-xs text-slate-500">
          <StatusBadge status={`${total} registered`} variant="info" />
        </div>
      </div>

      <DataTable
        columns={columns}
        data={patients}
        rowKey={(p) => p.id}
        isLoading={loading}
        emptyTitle="No patients found"
        emptyDescription="Register your first patient or adjust your search query."
        onRowClick={(p) => navigate(`/clinic/patients/${p.id}`)}
      />

      {total > pageSize && (
        <div className="flex items-center justify-between border-t border-slate-200 pt-4 text-sm text-slate-600">
          <span>
            Page {page} of {totalPages}
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft className="h-4 w-4" />
              <span>Previous</span>
            </Button>
            <Button
              variant="outline"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              <span>Next</span>
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};
