import type { OrganizationType } from '../types/auth';

export interface PortalTheme {
  id: 'clinic' | 'hospital' | 'asha';
  label: string;
  subtitle: string;
  sidebarBg: string;
  sidebarBorder: string;
  activeNavBg: string;
  activeNavText: string;
  brandBadgeBg: string;
  primaryBtn: string;
  accentText: string;
  accentBgSoft: string;
  accentBorder: string;
}

export const PORTAL_THEMES: Record<'clinic' | 'hospital' | 'asha', PortalTheme> = {
  clinic: {
    id: 'clinic',
    label: 'Clinic Portal',
    subtitle: 'Diagnostic Standardization & Referrals',
    sidebarBg: 'bg-slate-900',
    sidebarBorder: 'border-slate-800',
    activeNavBg: 'bg-sky-600/20 border-l-4 border-sky-400',
    activeNavText: 'text-sky-300',
    brandBadgeBg: 'bg-sky-600',
    primaryBtn: 'bg-sky-600 hover:bg-sky-700 focus:ring-sky-500 text-white',
    accentText: 'text-sky-700',
    accentBgSoft: 'bg-sky-50',
    accentBorder: 'border-sky-200',
  },
  hospital: {
    id: 'hospital',
    label: 'Hospital Portal',
    subtitle: 'Referral Triage & ASHA Allocation',
    sidebarBg: 'bg-indigo-950',
    sidebarBorder: 'border-indigo-900',
    activeNavBg: 'bg-violet-500/20 border-l-4 border-violet-400',
    activeNavText: 'text-violet-200',
    brandBadgeBg: 'bg-indigo-600',
    primaryBtn: 'bg-indigo-600 hover:bg-indigo-700 focus:ring-indigo-500 text-white',
    accentText: 'text-indigo-700',
    accentBgSoft: 'bg-indigo-50',
    accentBorder: 'border-indigo-200',
  },
  asha: {
    id: 'asha',
    label: 'ASHA Outreach Portal',
    subtitle: 'Patient Navigation & Accessibility',
    sidebarBg: 'bg-emerald-950',
    sidebarBorder: 'border-emerald-900',
    activeNavBg: 'bg-emerald-500/20 border-l-4 border-emerald-400',
    activeNavText: 'text-emerald-200',
    brandBadgeBg: 'bg-emerald-600',
    primaryBtn: 'bg-emerald-600 hover:bg-emerald-700 focus:ring-emerald-500 text-white',
    accentText: 'text-emerald-700',
    accentBgSoft: 'bg-emerald-50',
    accentBorder: 'border-emerald-200',
  },
};

export function getPortalThemeByOrgType(orgType?: OrganizationType | null): PortalTheme {
  if (orgType === 'hospital') return PORTAL_THEMES.hospital;
  if (orgType === 'community_health_org') return PORTAL_THEMES.asha;
  return PORTAL_THEMES.clinic;
}

export function getPortalHomeRoute(orgType?: OrganizationType | null): string {
  if (orgType === 'hospital') return '/hospital/dashboard';
  if (orgType === 'community_health_org') return '/asha/dashboard';
  return '/clinic/dashboard';
}
