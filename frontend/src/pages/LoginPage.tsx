import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Activity, ArrowLeft, Eye, EyeOff, Lock, Mail } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { extractApiError } from '../api/client';
import { getPortalHomeRoute } from '../theme/portalTheme';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { PageContainer } from '../components/ui/PageContainer';
import {
  STAKEHOLDER_OPTIONS,
  StakeholderCard,
  type StakeholderOption,
} from '../components/auth/StakeholderCard';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [activeDemoId, setActiveDemoId] = useState<string | null>(null);

  const performLogin = async (
    loginEmail: string,
    loginPassword: string,
    demoId?: string
  ) => {
    setError(null);
    setValidationError(null);

    if (!loginEmail.trim() || !loginEmail.includes('@')) {
      setValidationError('Please enter a valid work email address.');
      return;
    }
    if (loginPassword.length < 6) {
      setValidationError('Password must be at least 6 characters.');
      return;
    }

    setSubmitting(true);
    setActiveDemoId(demoId ?? null);
    try {
      const user = await login(loginEmail.trim(), loginPassword);
      const target = getPortalHomeRoute(user.active_membership?.organization_type);
      navigate(target, { replace: true });
    } catch (err) {
      setError(
        extractApiError(
          err,
          'Unable to sign in. Please verify your credentials and ensure the backend is running.'
        )
      );
    } finally {
      setSubmitting(false);
      setActiveDemoId(null);
    }
  };

  const handleDemoLogin = async (option: StakeholderOption) => {
    setEmail(option.email);
    setPassword(option.password);
    await performLogin(option.email, option.password, option.id);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await performLogin(email, password);
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <PageContainer className="flex h-16 items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-600 text-white">
              <Activity className="h-5 w-5" />
            </div>
            <span className="text-base font-bold tracking-tight text-slate-900">
              MediBridge
            </span>
          </Link>

          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-teal-700"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Back to landing page</span>
          </Link>
        </PageContainer>
      </header>

      <PageContainer className="py-10 sm:py-12">
        <div className="grid gap-8 lg:grid-cols-12 lg:items-start">
          {/* Manual Login Form */}
          <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Sign in to MediBridge
            </h1>
            <p className="mt-1.5 text-sm text-slate-500">
              Enter your credentials or select a stakeholder demo card.
            </p>

            {(error || validationError) && (
              <div className="mt-5">
                <Alert
                  type="error"
                  message={validationError ?? error ?? ''}
                  onDismiss={() => {
                    setError(null);
                    setValidationError(null);
                  }}
                />
              </div>
            )}

            <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
              <Input
                id="email"
                type="email"
                label="Email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="clinic@medibridge.demo"
                leftIcon={<Mail className="h-4 w-4" />}
              />

              <Input
                id="password"
                type={showPassword ? 'text' : 'password'}
                label="Password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                leftIcon={<Lock className="h-4 w-4" />}
                rightElement={
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="rounded p-1 text-slate-400 hover:text-slate-600"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                }
              />

              <Button
                type="submit"
                variant="primary"
                isLoading={submitting && !activeDemoId}
                disabled={submitting}
                className="w-full"
              >
                {submitting && !activeDemoId ? 'Signing in...' : 'Sign In'}
              </Button>
            </form>
          </div>

          {/* Three Stakeholder Demo Login Cards */}
          <div className="lg:col-span-7 space-y-4">
            <div>
              <h2 className="text-lg font-bold text-slate-900">
                Stakeholder Demo Login
              </h2>
              <p className="text-sm text-slate-500">
                Each button authenticates with the backend API and redirects to its portal.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-1 xl:grid-cols-3">
              {STAKEHOLDER_OPTIONS.map((option) => (
                <StakeholderCard
                  key={option.id}
                  option={option}
                  onDemoLogin={handleDemoLogin}
                  isLoading={submitting && activeDemoId === option.id}
                  disabled={submitting}
                />
              ))}
            </div>
          </div>
        </div>
      </PageContainer>
    </div>
  );
};
