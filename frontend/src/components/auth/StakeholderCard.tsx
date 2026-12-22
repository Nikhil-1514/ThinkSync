import React from 'react';
import { ArrowRight, Hospital, Stethoscope, Users } from 'lucide-react';
import { Button } from '../ui/Button';

export interface StakeholderOption {
  id: 'clinic' | 'hospital' | 'asha';
  title: string;
  description: string;
  email: string;
  password: string;
  icon: 'stethoscope' | 'hospital' | 'users';
  accentBadge: string;
  iconBg: string;
}

export const STAKEHOLDER_OPTIONS: StakeholderOption[] = [
  {
    id: 'clinic',
    title: 'General Clinic',
    description:
      'Manage patient health records, upload diagnostic reports and create hospital referrals.',
    email: 'clinic@medibridge.demo',
    password: 'Clinic@123',
    icon: 'stethoscope',
    accentBadge: 'bg-sky-50 text-sky-700 border-sky-200',
    iconBg: 'bg-sky-600 text-white',
  },
  {
    id: 'hospital',
    title: 'Hospital',
    description:
      'Review patient referrals, access diagnostic records, schedule appointments and coordinate with ASHA workers.',
    email: 'hospital@medibridge.demo',
    password: 'Hospital@123',
    icon: 'hospital',
    accentBadge: 'bg-teal-50 text-teal-700 border-teal-200',
    iconBg: 'bg-teal-600 text-white',
  },
  {
    id: 'asha',
    title: 'ASHA Worker',
    description:
      'Manage assigned patients, assist with government healthcare schemes and coordinate hospital visits.',
    email: 'asha@medibridge.demo',
    password: 'Asha@123',
    icon: 'users',
    accentBadge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    iconBg: 'bg-emerald-600 text-white',
  },
];

const ICON_MAP = {
  stethoscope: Stethoscope,
  hospital: Hospital,
  users: Users,
};

interface StakeholderCardProps {
  option: StakeholderOption;
  onDemoLogin: (option: StakeholderOption) => void;
  isLoading?: boolean;
  disabled?: boolean;
}

export const StakeholderCard: React.FC<StakeholderCardProps> = ({
  option,
  onDemoLogin,
  isLoading = false,
  disabled = false,
}) => {
  const Icon = ICON_MAP[option.icon];

  return (
    <div className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-xs transition-shadow hover:shadow-md">
      <div>
        <div className="flex items-center justify-between gap-3">
          <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${option.iconBg}`}>
            <Icon className="h-5 w-5" />
          </div>
          <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${option.accentBadge}`}>
            Demo Portal
          </span>
        </div>

        <h3 className="mt-4 text-lg font-bold text-slate-900">{option.title}</h3>
        <p className="mt-2 text-sm leading-relaxed text-slate-600">{option.description}</p>

        <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs">
          <p className="font-semibold text-slate-500 uppercase tracking-wider text-[10px]">
            Demo Credentials
          </p>
          <p className="mt-1 text-slate-700">
            <span className="font-medium">Email:</span> {option.email}
          </p>
          <p className="text-slate-700">
            <span className="font-medium">Password:</span> {option.password}
          </p>
        </div>
      </div>

      <Button
        type="button"
        variant={option.id === 'clinic' ? 'secondary' : 'primary'}
        disabled={disabled}
        isLoading={isLoading}
        onClick={() => onDemoLogin(option)}
        className="mt-5 w-full"
      >
        <span>{isLoading ? 'Signing in...' : `Demo Login as ${option.title}`}</span>
        <ArrowRight className="h-4 w-4" />
      </Button>
    </div>
  );
};
