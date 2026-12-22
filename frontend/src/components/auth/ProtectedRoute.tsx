import React from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { getPortalHomeRoute } from '../../theme/portalTheme';
import type { OrganizationType } from '../../types/auth';
import { LoadingState } from '../ui/LoadingState';

interface ProtectedRouteProps {
  allowedOrgTypes?: OrganizationType[];
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ allowedOrgTypes }) => {
  const { user, isLoading, isAuthenticated } = useAuth();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <LoadingState message="Verifying session..." />
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace />;
  }

  const orgType = user.active_membership?.organization_type;
  if (allowedOrgTypes && !user.is_platform_admin) {
    if (!orgType || !allowedOrgTypes.includes(orgType)) {
      return <Navigate to={getPortalHomeRoute(orgType)} replace />;
    }
  }

  return <Outlet />;
};
