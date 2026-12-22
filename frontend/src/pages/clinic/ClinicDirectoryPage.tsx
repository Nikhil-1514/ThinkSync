import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Building2,
  FlaskConical,
  MapPin,
  Send,
  Stethoscope,
} from 'lucide-react';
import {
  directoryApi,
  type DiagnosticCentreItem,
  type DirectoryDoctorItem,
  type DirectoryHospitalItem,
} from '../../api/directory';
import { extractApiError } from '../../api/client';
import { AP_DISTRICTS } from '../../constants/apLocations';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';
import { SearchInput } from '../../components/ui/SearchInput';
import { StatusBadge } from '../../components/ui/StatusBadge';

type DirectoryTab = 'hospitals' | 'centres' | 'doctors';

export const ClinicDirectoryPage: React.FC = () => {
  const navigate = useNavigate();

  const [tab, setTab] = useState<DirectoryTab>('hospitals');
  const [search, setSearch] = useState('');
  const [district, setDistrict] = useState('');
  const [facilityType, setFacilityType] = useState('');

  const [hospitals, setHospitals] = useState<DirectoryHospitalItem[]>([]);
  const [centres, setCentres] = useState<DiagnosticCentreItem[]>([]);
  const [doctors, setDoctors] = useState<DirectoryDoctorItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDirectory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, c, d] = await Promise.all([
        directoryApi.listHospitals({
          district: district || undefined,
          facility_type: facilityType || undefined,
          search: search.trim() || undefined,
        }),
        directoryApi.listDiagnosticCentres({
          district: district || undefined,
          search: search.trim() || undefined,
        }),
        directoryApi.listDoctors({
          district: district || undefined,
        }),
      ]);
      setHospitals(h);
      setCentres(c);
      setDoctors(
        search.trim()
          ? d.filter((doc) =>
              `${doc.full_name} ${doc.specialization} ${doc.hospital_name ?? ''} ${doc.district}`
                .toLowerCase()
                .includes(search.trim().toLowerCase())
            )
          : d
      );
    } catch (err) {
      setError(extractApiError(err, 'Failed to load Andhra Pradesh healthcare directory'));
    } finally {
      setLoading(false);
    }
  }, [district, facilityType, search]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadDirectory();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadDirectory]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          Andhra Pradesh Healthcare Directory
        </h1>
        <p className="text-sm text-slate-500">
          Browse registered hospitals, diagnostic centres, and specialists used in clinic referrals and diagnostics.
        </p>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        <button
          type="button"
          onClick={() => setTab('hospitals')}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors ${
            tab === 'hospitals'
              ? 'bg-teal-600 text-white'
              : 'bg-white text-slate-700 border border-slate-200 hover:bg-slate-50'
          }`}
        >
          <Building2 className="h-4 w-4" />
          <span>Hospitals ({hospitals.length})</span>
        </button>
        <button
          type="button"
          onClick={() => setTab('centres')}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors ${
            tab === 'centres'
              ? 'bg-teal-600 text-white'
              : 'bg-white text-slate-700 border border-slate-200 hover:bg-slate-50'
          }`}
        >
          <FlaskConical className="h-4 w-4" />
          <span>Diagnostic Centres ({centres.length})</span>
        </button>
        <button
          type="button"
          onClick={() => setTab('doctors')}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors ${
            tab === 'doctors'
              ? 'bg-teal-600 text-white'
              : 'bg-white text-slate-700 border border-slate-200 hover:bg-slate-50'
          }`}
        >
          <Stethoscope className="h-4 w-4" />
          <span>Doctors ({doctors.length})</span>
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder={`Search ${tab}...`}
          className="w-full sm:max-w-xs"
        />

        <select
          value={district}
          onChange={(e) => setDistrict(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="">All Districts</option>
          {AP_DISTRICTS.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>

        {tab === 'hospitals' && (
          <select
            value={facilityType}
            onChange={(e) => setFacilityType(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          >
            <option value="">All Facility Types</option>
            <option value="Government Hospital">Government Hospital</option>
            <option value="District Hospital">District Hospital</option>
            <option value="Area Hospital">Area Hospital</option>
            <option value="Community Health Centre">Community Health Centre (CHC)</option>
            <option value="Multi-speciality Hospital">Multi-speciality Hospital</option>
          </select>
        )}
      </div>

      {/* Directory Content */}
      {loading ? (
        <LoadingState message="Loading directory records..." />
      ) : tab === 'hospitals' ? (
        hospitals.length === 0 ? (
          <EmptyState
            icon={Building2}
            title="No matching hospitals"
            description="Try clearing your district or search filter."
          />
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {hospitals.map((h) => (
              <div
                key={h.id}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <div>
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h3 className="text-base font-bold text-slate-900">{h.name}</h3>
                      <p className="mt-0.5 flex items-center gap-1 text-xs text-slate-500">
                        <MapPin className="h-3.5 w-3.5 text-teal-600" />
                        <span>
                          {h.town ? `${h.town}, ` : ''}
                          {h.mandal ? `${h.mandal}, ` : ''}
                          {h.district}
                          {h.state ? `, ${h.state}` : ''}
                        </span>
                      </p>
                    </div>
                    <StatusBadge
                      status={h.facility_type ?? 'Hospital'}
                      variant="info"
                    />
                  </div>

                  {h.address && (
                    <p className="mt-2 text-xs text-slate-600">{h.address}</p>
                  )}

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {h.departments.map((dept) => (
                      <span
                        key={dept.id}
                        className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-700"
                      >
                        {dept.name}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="mt-4 flex justify-end border-t border-slate-100 pt-3">
                  <Button
                    variant="outline"
                    onClick={() => navigate(`/clinic/referrals/new?hospitalId=${h.id}`)}
                    className="px-3 py-1.5 text-xs"
                  >
                    <Send className="h-3.5 w-3.5" />
                    <span>Refer Patient Here</span>
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )
      ) : tab === 'centres' ? (
        centres.length === 0 ? (
          <EmptyState
            icon={FlaskConical}
            title="No matching diagnostic centres"
            description="Try clearing your district or search filter."
          />
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {centres.map((c) => (
              <div
                key={c.id}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-2"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">{c.name}</h3>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {c.district}
                      {c.mandal ? ` • ${c.mandal}` : ''}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <StatusBadge status={c.centre_type} variant="info" />
                    {c.is_demo && <StatusBadge status="Demo" variant="warning" />}
                  </div>
                </div>
                {c.location && (
                  <p className="text-xs text-slate-600">{c.location}</p>
                )}
              </div>
            ))}
          </div>
        )
      ) : doctors.length === 0 ? (
        <EmptyState
          icon={Stethoscope}
          title="No matching doctors"
          description="Try clearing your district or search filter."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {doctors.map((doc) => (
            <div
              key={doc.id}
              className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs space-y-1.5"
            >
              <div className="flex items-start justify-between gap-2">
                <h3 className="text-sm font-bold text-slate-900">{doc.full_name}</h3>
                {doc.is_demo && <StatusBadge status="Demo" variant="warning" />}
              </div>
              <p className="text-xs font-medium text-teal-700">
                {doc.specialization}
              </p>
              <p className="text-xs text-slate-600">{doc.hospital_name}</p>
              <p className="text-[11px] text-slate-400">{doc.district}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
