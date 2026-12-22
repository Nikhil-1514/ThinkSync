import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { clinicApi } from '../../api/clinic';
import { extractApiError } from '../../api/client';
import {
  AP_DISTRICTS,
  AP_MANDALS_BY_DISTRICT,
} from '../../constants/apLocations';
import type { Gender } from '../../types/clinic';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';

export const PatientNewPage: React.FC = () => {
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [ageInputMode, setAgeInputMode] = useState<'dob' | 'age'>('dob');
  const [dateOfBirth, setDateOfBirth] = useState('');
  const [ageYears, setAgeYears] = useState('');
  const [gender, setGender] = useState<Gender>('female');
  const [phone, setPhone] = useState('');
  const [alternatePhone, setAlternatePhone] = useState('');
  const [address, setAddress] = useState('');
  const [village, setVillage] = useState('');
  const [mandal, setMandal] = useState('');
  const [district, setDistrict] = useState('Visakhapatnam');
  const [stateName, setStateName] = useState('Andhra Pradesh');
  const [pincode, setPincode] = useState('');
  const [emergencyContactName, setEmergencyContactName] = useState('');
  const [emergencyContactPhone, setEmergencyContactPhone] = useState('');
  const [medicalNotes, setMedicalNotes] = useState('');
  const [consentGranted, setConsentGranted] = useState(true);

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (ageInputMode === 'dob' && !dateOfBirth) {
      setError('Please enter the patient date of birth or switch to Age.');
      return;
    }
    if (ageInputMode === 'age' && (!ageYears || Number(ageYears) < 0)) {
      setError('Please enter a valid age in years.');
      return;
    }

    setSubmitting(true);
    try {
      const created = await clinicApi.registerPatient({
        full_name: fullName.trim(),
        date_of_birth: ageInputMode === 'dob' ? dateOfBirth : undefined,
        age_years: ageInputMode === 'age' ? Number(ageYears) : undefined,
        gender,
        phone: phone.trim(),
        alternate_phone: alternatePhone.trim() || undefined,
        address:
          [address.trim(), mandal.trim() ? `Mandal: ${mandal.trim()}` : '']
            .filter(Boolean)
            .join(', ') || undefined,
        village: village.trim() || undefined,
        district: district.trim(),
        state: stateName.trim() || undefined,
        pincode: pincode.trim() || undefined,
        emergency_contact_name: emergencyContactName.trim() || undefined,
        emergency_contact_phone: emergencyContactPhone.trim() || undefined,
        medical_notes: medicalNotes.trim() || undefined,
        consent_granted: consentGranted,
      });
      navigate(`/clinic/patients/${created.id}`);
    } catch (err) {
      setError(extractApiError(err, 'Failed to register patient'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <Link
          to="/clinic/patients"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-teal-700"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Patients</span>
        </Link>
        <h1 className="mt-2 text-xl font-bold text-slate-900">Register New Patient</h1>
        <p className="text-sm text-slate-500">
          A unique MediBridge Patient ID will be generated automatically by the backend.
        </p>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      <form
        onSubmit={handleSubmit}
        className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Input
              id="fullName"
              label="Full Name *"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g. Sunita Kumari"
            />
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="text-sm font-medium text-slate-700">
                {ageInputMode === 'dob' ? 'Date of Birth *' : 'Age (Years) *'}
              </label>
              <button
                type="button"
                onClick={() =>
                  setAgeInputMode((m) => (m === 'dob' ? 'age' : 'dob'))
                }
                className="text-xs font-semibold text-teal-700 hover:underline"
              >
                {ageInputMode === 'dob' ? 'Enter age instead' : 'Enter DOB instead'}
              </button>
            </div>
            {ageInputMode === 'dob' ? (
              <Input
                id="dob"
                type="date"
                value={dateOfBirth}
                onChange={(e) => setDateOfBirth(e.target.value)}
              />
            ) : (
              <Input
                id="age"
                type="number"
                min={0}
                max={130}
                value={ageYears}
                onChange={(e) => setAgeYears(e.target.value)}
                placeholder="e.g. 34"
              />
            )}
          </div>

          <div>
            <label htmlFor="gender" className="mb-1.5 block text-sm font-medium text-slate-700">
              Gender *
            </label>
            <select
              id="gender"
              value={gender}
              onChange={(e) => setGender(e.target.value as Gender)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
            >
              <option value="female">Female</option>
              <option value="male">Male</option>
              <option value="other">Other</option>
            </select>
          </div>

          <Input
            id="phone"
            label="Phone Number *"
            required
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+91-9876543210"
          />

          <Input
            id="altPhone"
            label="Alternate Contact (Optional)"
            value={alternatePhone}
            onChange={(e) => setAlternatePhone(e.target.value)}
            placeholder="+91-9876500000"
          />
        </div>

        <div className="border-t border-slate-100 pt-5 grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Input
              id="address"
              label="Address"
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder="House / Street / Landmark"
            />
          </div>
          <Input
            id="state"
            label="State"
            value={stateName}
            onChange={(e) => setStateName(e.target.value)}
            placeholder="Andhra Pradesh"
          />
          <div>
            <label htmlFor="district" className="mb-1.5 block text-sm font-medium text-slate-700">
              District *
            </label>
            <select
              id="district"
              required
              value={district}
              onChange={(e) => {
                setDistrict(e.target.value);
                setMandal('');
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
            >
              <option value="">Select District</option>
              {AP_DISTRICTS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="mandal" className="mb-1.5 block text-sm font-medium text-slate-700">
              Mandal
            </label>
            {AP_MANDALS_BY_DISTRICT[district] ? (
              <select
                id="mandal"
                value={mandal}
                onChange={(e) => setMandal(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
              >
                <option value="">Select Mandal (Optional)</option>
                {AP_MANDALS_BY_DISTRICT[district].map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            ) : (
              <Input
                id="mandal"
                value={mandal}
                onChange={(e) => setMandal(e.target.value)}
                placeholder="Enter mandal"
              />
            )}
          </div>
          <Input
            id="village"
            label="Village / Town"
            value={village}
            onChange={(e) => setVillage(e.target.value)}
            placeholder="e.g. Maharanipeta"
          />
          <Input
            id="pincode"
            label="PIN Code"
            value={pincode}
            onChange={(e) => setPincode(e.target.value)}
            placeholder="e.g. 530002"
          />
        </div>

        <div className="border-t border-slate-100 pt-5 grid gap-4 sm:grid-cols-2">
          <Input
            id="emergencyName"
            label="Emergency Contact Name (Optional)"
            value={emergencyContactName}
            onChange={(e) => setEmergencyContactName(e.target.value)}
          />
          <Input
            id="emergencyPhone"
            label="Emergency Contact Phone (Optional)"
            value={emergencyContactPhone}
            onChange={(e) => setEmergencyContactPhone(e.target.value)}
          />
          <div className="sm:col-span-2">
            <label htmlFor="medicalNotes" className="mb-1.5 block text-sm font-medium text-slate-700">
              Basic Medical Notes (Optional)
            </label>
            <textarea
              id="medicalNotes"
              rows={3}
              value={medicalNotes}
              onChange={(e) => setMedicalNotes(e.target.value)}
              placeholder="Known allergies, chronic conditions, or baseline observations..."
              className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
            />
          </div>
        </div>

        <div className="rounded-xl border border-teal-200 bg-teal-50/70 p-4">
          <label className="flex items-start gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={consentGranted}
              onChange={(e) => setConsentGranted(e.target.checked)}
              className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
            />
            <span className="text-xs leading-relaxed text-slate-700">
              <strong className="block text-sm text-slate-900">
                Patient Consent for Diagnostic Sharing & Referral Coordination
              </strong>
              Confirm that the patient has consented to storing diagnostic records and
              sharing them with referred hospitals when a referral is created.
            </span>
          </label>
        </div>

        <div className="flex justify-end gap-3">
          <Button
            type="button"
            variant="outline"
            onClick={() => navigate('/clinic/patients')}
          >
            Cancel
          </Button>
          <Button type="submit" isLoading={submitting}>
            {submitting ? 'Registering...' : 'Register Patient'}
          </Button>
        </div>
      </form>
    </div>
  );
};
