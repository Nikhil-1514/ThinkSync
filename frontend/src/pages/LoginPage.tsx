import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Building2,
  HeartHandshake,
  Lock,
  Mail,
  ShieldCheck,
  Stethoscope,
  Users,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { extractApiError } from '../api/client';
import { getPortalHomeRoute } from '../theme/portalTheme';
import { Alert } from '../components/ui/Alert';

interface DemoTemplate {
  id: string;
  portalName: string;
  roleLabel: string;
  userName: string;
  email: string;
  password: string;
  description: string;
  icon: React.FC<{ className?: string }>;
  cardClass: string;
  badgeClass: string;
  iconClass: string;
}

const DEMO_TEMPLATES: DemoTemplate[] = [
  {
    id: 'clinic',
    portalName: 'Clinic Portal',
    roleLabel: 'Clinic Doctor',
    userName: 'Dr. Ananya Sharma',
    email: 'doctor@clinic.medibridge.demo',
    password: 'DemoUser@123',
    description: 'Register patients, standardize diagnostic reports & send referrals.',
    icon: Stethoscope,
    cardClass: 'border-sky-200 bg-sky-50/70 hover:border-sky-400 hover:bg-sky-50',
    badgeClass: 'bg-sky-100 text-sky-800',
    iconClass: 'bg-sky-600 text-white',
  },
  {
    id: 'hospital',
    portalName: 'Hospital Portal',
    roleLabel: 'Referral Reviewer',
    userName: 'Dr. Vikramaditya Rao',
    email: 'reviewer@hospital.medibridge.demo',
    password: 'DemoUser@123',
    description: 'Review incoming referrals, approve cases & allocate ASHA workers.',
    icon: Building2,
    cardClass: 'border-indigo-200 bg-indigo-50/70 hover:border-indigo-400 hover:bg-indigo-50',
    badgeClass: 'bg-indigo-100 text-indigo-800',
    iconClass: 'bg-indigo-600 text-white',
  },
  {
    id: 'asha',
    portalName: 'ASHA Worker Portal',
    roleLabel: 'ASHA Worker',
    userName: 'Sunita Devi',
    email: 'asha1@community.medibridge.demo',
    password: 'DemoUser@123',
    description: 'Coordinate patient visits, government schemes & transport assistance.',
    icon: HeartHandshake,
    cardClass: 'border-emerald-200 bg-emerald-50/70 hover:border-emerald-400 hover:bg-emerald-50',
    badgeClass: 'bg-emerald-100 text-emerald-800',
    iconClass: 'bg-emerald-600 text-white',
  },
];

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [activeTemplateId, setActiveTemplateId] = useState<string | null>(null);

  const performLogin = async (loginEmail: string, loginPassword: string, templateId?: string) => {
    setError(null);
    setSubmitting(true);
    setActiveTemplateId(templateId ?? null);
    try {
      const user = await login(loginEmail.trim(), loginPassword);
      const target = getPortalHomeRoute(user.active_membership?.organization_type);
      navigate(target, { replace: true });
    } catch (err) {
      setError(extractApiError(err, 'Unable to sign in. Make sure the MediBridge backend is running.'));
    } finally {
      setSubmitting(false);
      setActiveTemplateId(null);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await performLogin(email, password);
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Left Brand / Overview Panel */}
      <div className="hidden lg:flex lg:w-5/12 flex-col justify-between bg-slate-900 p-12 text-white">
        <div>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-600">
              <Activity className="h-6 w-6 text-white" />
            </div>
            <div>
              <span className="text-xl font-bold tracking-tight">MediBridge</span>
              <p className="text-xs text-slate-400">Diagnostic Intelligence & Referral Network</p>
            </div>
          </div>

          <div className="mt-14 max-w-md space-y-5">
            <h1 className="text-3xl font-bold leading-tight tracking-tight">
              Connecting clinics, hospitals, and ASHA workers around every patient.
            </h1>
            <p className="text-sm leading-relaxed text-slate-300">
              Standardize diagnostic reports, coordinate structured hospital referrals, and
              support patients through financial schemes and transportation assistance.
            </p>
          </div>

          <div className="mt-10 grid gap-4 max-w-md">
            <div className="flex items-start gap-3 rounded-xl border border-slate-800 bg-slate-800/50 p-4">
              <Building2 className="mt-0.5 h-5 w-5 text-sky-400 shrink-0" />
              <div>
                <p className="text-sm font-semibold">Clinic & Hospital Portals</p>
                <p className="text-xs text-slate-400">
                  OCR-ready diagnostic standardization, consent-backed referrals, and triage workflows.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3 rounded-xl border border-slate-800 bg-slate-800/50 p-4">
              <Users className="mt-0.5 h-5 w-5 text-emerald-400 shrink-0" />
              <div>
                <p className="text-sm font-semibold">ASHA Worker Outreach</p>
                <p className="text-xs text-slate-400">
                  Mobile-first follow-ups, verified government scheme guidance, and transport coordination.
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-400">
          <ShieldCheck className="h-4 w-4 text-sky-400" />
          <span>Role-based access control & organization-level data isolation</span>
        </div>
      </div>

      {/* Right Login & Quick Demo Portal Templates */}
      <div className="flex flex-1 flex-col justify-center px-6 py-10 sm:px-12 lg:px-14">
        <div className="mx-auto w-full max-w-lg">
          <div className="mb-6 lg:hidden flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-600">
              <Activity className="h-5 w-5 text-white" />
            </div>
            <span className="text-lg font-bold text-slate-900">MediBridge</span>
          </div>

          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            Quick Portal Access (Demo Templates)
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Click any portal template below to sign in directly and explore that workspace.
          </p>

          {error && (
            <div className="mt-4">
              <Alert type="error" message={error} onDismiss={() => setError(null)} />
            </div>
          )}

          {/* 3 Direct 1-Click Portal Login Templates */}
          <div className="mt-5 grid gap-3">
            {DEMO_TEMPLATES.map((tpl) => {
              const Icon = tpl.icon;
              const isBusy = submitting && activeTemplateId === tpl.id;
              return (
                <button
                  key={tpl.id}
                  type="button"
                  disabled={submitting}
                  onClick={() => performLogin(tpl.email, tpl.password, tpl.id)}
                  className={`group flex w-full items-center justify-between gap-4 rounded-xl border p-4 text-left transition-all disabled:opacity-60 ${tpl.cardClass}`}
                >
                  <div className="flex items-start gap-3.5">
                    <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${tpl.iconClass}`}>
                      <Icon className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-slate-900">
                          {tpl.portalName}
                        </span>
                        <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${tpl.badgeClass}`}>
                          {tpl.roleLabel}
                        </span>
                      </div>
                      <p className="mt-0.5 text-xs font-medium text-slate-700">
                        {tpl.userName} • {tpl.email}
                      </p>
                      <p className="mt-1 text-xs text-slate-500">{tpl.description}</p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-1 text-xs font-semibold text-slate-700 group-hover:translate-x-0.5 transition-transform">
                    <span>{isBusy ? 'Entering...' : 'Enter'}</span>
                    <ArrowRight className="h-4 w-4" />
                  </div>
                </button>
              );
            })}
          </div>

          <div className="relative my-6">
            <div className="absolute inset-0 flex items-center">
              <div className="w-full border-t border-slate-200" />
            </div>
            <div className="relative flex justify-center text-xs uppercase">
              <span className="bg-slate-50 px-3 font-medium text-slate-400">
                Or sign in with credentials
              </span>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="email" className="block text-xs font-medium text-slate-700">
                  Work Email
                </label>
                <div className="relative mt-1">
                  <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@organization.org"
                    className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-sky-600 focus:outline-none focus:ring-2 focus:ring-sky-500/20"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="password" className="block text-xs font-medium text-slate-700">
                  Password
                </label>
                <div className="relative mt-1">
                  <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="password"
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter password"
                    className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-sky-600 focus:outline-none focus:ring-2 focus:ring-sky-500/20"
                  />
                </div>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting && !activeTemplateId ? 'Signing in...' : 'Sign in with Email'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
