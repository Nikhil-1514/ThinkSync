import React from 'react';

type BadgeVariant = 'neutral' | 'info' | 'success' | 'warning' | 'danger' | 'indigo';

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  neutral: 'bg-slate-100 text-slate-700 border-slate-200',
  info: 'bg-sky-50 text-sky-700 border-sky-200',
  success: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  warning: 'bg-amber-50 text-amber-700 border-amber-200',
  danger: 'bg-rose-50 text-rose-700 border-rose-200',
  indigo: 'bg-indigo-50 text-indigo-700 border-indigo-200',
};

const STATUS_VARIANT_MAP: Record<string, BadgeVariant> = {
  submitted: 'info',
  under_review: 'indigo',
  more_info_requested: 'warning',
  approved: 'success',
  rejected: 'danger',
  awaiting_asha_allocation: 'warning',
  asha_assigned: 'indigo',
  patient_contacted: 'info',
  visit_scheduled: 'info',
  attended: 'success',
  completed: 'success',
  verified: 'success',
  needs_review: 'warning',
  pending: 'neutral',
  failed: 'danger',
  routine: 'neutral',
  urgent: 'warning',
  emergency: 'danger',
  active: 'success',
  inactive: 'neutral',
};

export const StatusBadge: React.FC<{
  status: string;
  variant?: BadgeVariant;
}> = ({ status, variant }) => {
  const resolvedVariant = variant ?? STATUS_VARIANT_MAP[status.toLowerCase()] ?? 'neutral';
  const label = status.replace(/_/g, ' ');
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${VARIANT_CLASSES[resolvedVariant]}`}
    >
      {label}
    </span>
  );
};
