import React from 'react';
import { Link } from 'react-router-dom';
import { Activity } from 'lucide-react';
import { PageContainer } from '../ui/PageContainer';

export const Footer: React.FC = () => {
  return (
    <footer className="border-t border-slate-200 bg-white py-10">
      <PageContainer className="flex flex-col items-start justify-between gap-6 sm:flex-row sm:items-center">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-white">
            <Activity className="h-4 w-4" />
          </div>
          <div>
            <p className="text-sm font-bold text-slate-900">MediBridge</p>
            <p className="text-xs text-slate-500">
              Connecting clinics, hospitals, and ASHA workers.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-5 text-xs font-medium text-slate-500">
          <Link to="/login" className="hover:text-teal-700">
            Portal Login
          </Link>
          <a href="#how-it-works" className="hover:text-teal-700">
            How It Works
          </a>
          <a href="#about" className="hover:text-teal-700">
            About MediBridge
          </a>
          <span className="text-slate-400">• Phase 1 Foundation</span>
        </div>
      </PageContainer>
    </footer>
  );
};
