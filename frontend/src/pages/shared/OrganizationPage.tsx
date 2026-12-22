import React, { useCallback, useEffect, useState } from 'react';
import { UserPlus } from 'lucide-react';
import { extractApiError } from '../../api/client';
import { organizationsApi } from '../../api/organizations';
import { useAuth } from '../../context/AuthContext';
import type { Organization, OrganizationMembership, UserRole } from '../../types/auth';
import { Alert } from '../../components/ui/Alert';
import { DataTable, type Column } from '../../components/ui/DataTable';
import { LoadingState } from '../../components/ui/LoadingState';
import { Modal } from '../../components/ui/Modal';
import { StatusBadge } from '../../components/ui/StatusBadge';

const ADMIN_ROLES = new Set<UserRole>(['clinic_admin', 'hospital_admin', 'platform_admin']);

const ROLE_OPTIONS_BY_ORG: Record<string, UserRole[]> = {
  clinic: ['clinic_admin', 'clinic_doctor', 'clinic_staff'],
  hospital: ['hospital_admin', 'hospital_reviewer', 'hospital_staff'],
  community_health_org: ['asha_worker'],
};

export const OrganizationPage: React.FC = () => {
  const { user } = useAuth();
  const [org, setOrg] = useState<Organization | null>(null);
  const [members, setMembers] = useState<OrganizationMembership[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [newEmail, setNewEmail] = useState('');
  const [newName, setNewName] = useState('');
  const [newPhone, setNewPhone] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newRole, setNewRole] = useState<UserRole>('clinic_staff');
  const [submitting, setSubmitting] = useState(false);

  const activeRole = user?.active_membership?.role;
  const isAdmin = Boolean(user?.is_platform_admin || (activeRole && ADMIN_ROLES.has(activeRole)));

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const currentOrg = await organizationsApi.getCurrent();
      setOrg(currentOrg);
      const roles = ROLE_OPTIONS_BY_ORG[currentOrg.org_type] ?? ['clinic_staff'];
      setNewRole(roles[roles.length - 1]);
      if (isAdmin) {
        const list = await organizationsApi.listMemberships(currentOrg.id);
        setMembers(list);
      }
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleAddMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!org) return;
    setSubmitting(true);
    setError(null);
    try {
      await organizationsApi.addMembership(org.id, {
        email: newEmail.trim(),
        full_name: newName.trim(),
        phone: newPhone.trim() || undefined,
        password: newPassword || undefined,
        role: newRole,
      });
      setModalOpen(false);
      setNewEmail('');
      setNewName('');
      setNewPhone('');
      setNewPassword('');
      await loadData();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState message="Loading organization details..." />;

  const columns: Column<OrganizationMembership>[] = [
    { key: 'name', header: 'Name', render: (m) => <span className="font-medium text-slate-900">{m.user_full_name}</span> },
    { key: 'email', header: 'Email', render: (m) => m.user_email },
    { key: 'role', header: 'Role', render: (m) => <StatusBadge status={m.role} variant="indigo" /> },
    {
      key: 'status',
      header: 'Status',
      render: (m) => <StatusBadge status={m.is_active ? 'active' : 'inactive'} />,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Organization Profile</h1>
          <p className="text-sm text-slate-500">Organization details and authorized staff memberships.</p>
        </div>
        {isAdmin && org && (
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
          >
            <UserPlus className="h-4 w-4" />
            Add Member
          </button>
        )}
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      {org && (
        <div className="grid gap-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <p className="text-xs font-medium uppercase text-slate-500">Organization Name</p>
            <p className="mt-1 text-sm font-semibold text-slate-900">{org.name}</p>
          </div>
          <div>
            <p className="text-xs font-medium uppercase text-slate-500">Type</p>
            <div className="mt-1">
              <StatusBadge status={org.org_type} variant="info" />
            </div>
          </div>
          <div>
            <p className="text-xs font-medium uppercase text-slate-500">Registration Code</p>
            <p className="mt-1 text-sm text-slate-800">{org.registration_code ?? '—'}</p>
          </div>
          <div>
            <p className="text-xs font-medium uppercase text-slate-500">District / State</p>
            <p className="mt-1 text-sm text-slate-800">
              {org.district}
              {org.state ? `, ${org.state}` : ''}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium uppercase text-slate-500">Phone</p>
            <p className="mt-1 text-sm text-slate-800">{org.phone ?? '—'}</p>
          </div>
          <div>
            <p className="text-xs font-medium uppercase text-slate-500">Address</p>
            <p className="mt-1 text-sm text-slate-800">{org.address ?? '—'}</p>
          </div>
          <div>
            <p className="text-xs font-medium uppercase text-slate-500">Working Hours</p>
            <p className="mt-1 text-sm text-slate-800">{org.working_hours ?? 'Mon–Sat, 9:00 AM – 5:00 PM'}</p>
          </div>
        </div>
      )}

      {isAdmin && (
        <div className="space-y-3">
          <h2 className="text-base font-semibold text-slate-900">Organization Members</h2>
          <DataTable
            columns={columns}
            data={members}
            rowKey={(m) => m.id}
            emptyTitle="No members found"
            emptyDescription="Add staff or clinicians to this organization."
          />
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Add Organization Member"
        description="Assign a role to an existing or new MediBridge user."
      >
        <form onSubmit={handleAddMember} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-700">Full Name</label>
            <input
              type="text"
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Email</label>
            <input
              type="email"
              required
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-slate-700">Role</label>
              <select
                value={newRole}
                onChange={(e) => setNewRole(e.target.value as UserRole)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {(org ? ROLE_OPTIONS_BY_ORG[org.org_type] ?? [] : []).map((role) => (
                  <option key={role} value={role}>
                    {role.replace(/_/g, ' ')}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700">Phone</label>
              <input
                type="text"
                value={newPhone}
                onChange={(e) => setNewPhone(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Initial Password (for new accounts)
            </label>
            <input
              type="password"
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
            >
              {submitting ? 'Adding...' : 'Add Member'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
