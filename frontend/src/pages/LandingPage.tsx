import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  FileSearch,
  HeartHandshake,
  ShieldCheck,
} from 'lucide-react';
import { extractApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { getPortalHomeRoute } from '../theme/portalTheme';
import { PublicNavbar } from '../components/layout/PublicNavbar';
import { Footer } from '../components/layout/Footer';
import { PageContainer } from '../components/ui/PageContainer';
import { Alert } from '../components/ui/Alert';
import {
  STAKEHOLDER_OPTIONS,
  StakeholderCard,
  type StakeholderOption,
} from '../components/auth/StakeholderCard';

const HOW_IT_WORKS_STEPS = [
  {
    step: '01',
    title: 'Clinic Standardizes Records',
    description:
      'Local clinics register patients, upload diagnostic reports, and create structured hospital referrals.',
  },
  {
    step: '02',
    title: 'Hospital Reviews & Approves',
    description:
      'Hospital reviewers inspect standardized diagnostic history, approve referrals, and assign ASHA support.',
  },
  {
    step: '03',
    title: 'ASHA Coordinates Care',
    description:
      'Community ASHA workers follow up with patients, assist with government health schemes, and coordinate visits.',
  },
];

const KEY_FEATURES = [
  {
    icon: FileSearch,
    title: 'Diagnostic Intelligence',
    description:
      'Preserve original lab reports alongside standardized test names, dates, and units for fast hospital review.',
  },
  {
    icon: ClipboardCheck,
    title: 'Structured Referrals',
    description:
      'Clear department routing, urgency levels, clinical notes, and auditable status transitions.',
  },
  {
    icon: HeartHandshake,
    title: 'ASHA & Scheme Support',
    description:
      'Connect referred patients with community workers for scheme guidance and transportation coordination.',
  },
  {
    icon: ShieldCheck,
    title: 'Role-Based Security',
    description:
      'Backend-enforced JWT authentication, role permissions, and organization-level data isolation.',
  },
];

export const LandingPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleDemoLogin = async (option: StakeholderOption) => {
    setError(null);
    setLoadingId(option.id);
    try {
      const user = await login(option.email, option.password);
      navigate(getPortalHomeRoute(user.active_membership?.organization_type), {
        replace: true,
      });
    } catch (err) {
      setError(
        extractApiError(err, 'Unable to sign in. Please ensure the backend server is running.')
      );
    } finally {
      setLoadingId(null);
    }
  };

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <PublicNavbar />

      {/* Hero Section */}
      <section className="border-b border-slate-200 bg-slate-50/70 py-14 sm:py-20">
        <PageContainer>
          <div className="mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Unified Healthcare Coordination Platform
            </span>
            <h1 className="mt-5 text-3xl font-bold tracking-tight text-slate-900 sm:text-5xl">
              Connecting Healthcare. Simplifying Referrals.
            </h1>
            <p className="mt-5 text-base leading-relaxed text-slate-600 sm:text-lg">
              MediBridge connects clinics, hospitals and ASHA workers through a unified
              healthcare coordination platform, making patient records, hospital referrals and
              community assistance more accessible.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <a
                href="#stakeholders"
                className="inline-flex items-center gap-2 rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-teal-700"
              >
                <span>Try Stakeholder Portals</span>
                <ArrowRight className="h-4 w-4" />
              </a>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
              >
                Manual Sign In
              </Link>
            </div>
          </div>
        </PageContainer>
      </section>

      {/* Three Stakeholder Access Cards */}
      <section id="stakeholders" className="py-14 sm:py-16">
        <PageContainer>
          <div className="mx-auto max-w-2xl text-center">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Three Dedicated Stakeholder Portals
            </h2>
            <p className="mt-2 text-sm text-slate-600 sm:text-base">
              Select a stakeholder role below to authenticate with the backend and open that portal.
            </p>
          </div>

          {error && (
            <div className="mx-auto mt-6 max-w-2xl">
              <Alert type="error" message={error} onDismiss={() => setError(null)} />
            </div>
          )}

          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {STAKEHOLDER_OPTIONS.map((option) => (
              <StakeholderCard
                key={option.id}
                option={option}
                onDemoLogin={handleDemoLogin}
                isLoading={loadingId === option.id}
                disabled={Boolean(loadingId)}
              />
            ))}
          </div>
        </PageContainer>
      </section>

      {/* How MediBridge Works */}
      <section id="how-it-works" className="border-y border-slate-200 bg-slate-50/70 py-14 sm:py-16">
        <PageContainer>
          <div className="mx-auto max-w-2xl text-center">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              How MediBridge Works
            </h2>
            <p className="mt-2 text-sm text-slate-600 sm:text-base">
              A connected workflow from primary clinic diagnosis to confirmed hospital care.
            </p>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {HOW_IT_WORKS_STEPS.map((item) => (
              <div
                key={item.step}
                className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
              >
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-sky-50 text-xs font-bold text-sky-700 border border-sky-200">
                  {item.step}
                </span>
                <h3 className="mt-4 text-base font-bold text-slate-900">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{item.description}</p>
              </div>
            ))}
          </div>
        </PageContainer>
      </section>

      {/* Key Platform Features */}
      <section id="features" className="py-14 sm:py-16">
        <PageContainer>
          <div className="mx-auto max-w-2xl text-center">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Key Platform Features
            </h2>
            <p className="mt-2 text-sm text-slate-600 sm:text-base">
              Built for clinical clarity, patient accessibility, and strict organizational privacy.
            </p>
          </div>

          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {KEY_FEATURES.map((feat) => {
              const Icon = feat.icon;
              return (
                <div
                  key={feat.title}
                  className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
                >
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-teal-50 text-teal-700 border border-teal-200">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="mt-4 text-base font-semibold text-slate-900">{feat.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
                    {feat.description}
                  </p>
                </div>
              );
            })}
          </div>
        </PageContainer>
      </section>

      {/* About MediBridge */}
      <section id="about" className="border-t border-slate-200 bg-slate-50/70 py-14 sm:py-16">
        <PageContainer>
          <div className="mx-auto max-w-3xl rounded-2xl border border-slate-200 bg-white p-8 shadow-xs sm:p-10">
            <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">About MediBridge</h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-600 sm:text-base">
              Patients often face two major barriers when referred from a local clinic to a
              specialist hospital: fragmented diagnostic records that have to be repeated, and
              financial, transport, or awareness gaps that prevent them from completing their
              visit. MediBridge bridges this gap by standardizing diagnostic data at the clinic
              and connecting hospitals directly with community ASHA workers.
            </p>
            <div className="mt-6">
              <Link
                to="/login"
                className="inline-flex items-center gap-2 text-sm font-semibold text-teal-700 hover:text-teal-800"
              >
                <span>Go to Portal Sign In</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </PageContainer>
      </section>

      <Footer />
    </div>
  );
};
