import React from 'react';
import { Link } from 'react-router-dom';
import { Activity, LogIn } from 'lucide-react';
import { PageContainer } from '../ui/PageContainer';

export const PublicNavbar: React.FC = () => {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-xs">
      <PageContainer className="flex h-16 items-center justify-between">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-600 text-white">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <span className="text-base font-bold tracking-tight text-slate-900">MediBridge</span>
            <span className="hidden sm:block text-[11px] text-slate-500">
              Healthcare Coordination Platform
            </span>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600">
          <a href="#stakeholders" className="hover:text-teal-700 transition-colors">
            Portals
          </a>
          <a href="#how-it-works" className="hover:text-teal-700 transition-colors">
            How It Works
          </a>
          <a href="#features" className="hover:text-teal-700 transition-colors">
            Features
          </a>
          <a href="#about" className="hover:text-teal-700 transition-colors">
            About
          </a>
        </nav>

        <Link
          to="/login"
          className="inline-flex items-center gap-2 rounded-lg bg-teal-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-teal-700"
        >
          <LogIn className="h-4 w-4" />
          <span>Sign In</span>
        </Link>
      </PageContainer>
    </header>
  );
};
