import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, CheckCheck } from 'lucide-react';
import { notificationsApi, type NotificationItem } from '../../api/notifications';
import { extractApiError } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/EmptyState';
import { LoadingState } from '../../components/ui/LoadingState';

export const NotificationsPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await notificationsApi.list(unreadOnly);
      setItems(res.items);
      setUnreadCount(res.unread_count);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load notifications'));
    } finally {
      setLoading(false);
    }
  }, [unreadOnly]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleOpen = async (n: NotificationItem) => {
    if (!n.is_read) {
      await notificationsApi.markRead(n.id);
      window.dispatchEvent(new Event('medibridge:notifications-updated'));
    }
    const orgType = user?.active_membership?.organization_type;
    if (n.related_entity_type === 'referral' && n.related_entity_id) {
      if (orgType === 'hospital') {
        navigate(`/hospital/referrals/${n.related_entity_id}`);
        return;
      }
      if (orgType === 'clinic') {
        navigate(`/clinic/referrals/${n.related_entity_id}`);
        return;
      }
    }
    await load();
  };

  const handleMarkAll = async () => {
    await notificationsApi.markAllRead();
    window.dispatchEvent(new Event('medibridge:notifications-updated'));
    await load();
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Notifications</h1>
          <p className="text-sm text-slate-500">
            {unreadCount} unread notification{unreadCount === 1 ? '' : 's'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant={unreadOnly ? 'primary' : 'outline'}
            onClick={() => setUnreadOnly((v) => !v)}
          >
            {unreadOnly ? 'Showing Unread' : 'Filter Unread'}
          </Button>
          {unreadCount > 0 && (
            <Button variant="outline" onClick={() => void handleMarkAll()}>
              <CheckCheck className="h-4 w-4" />
              <span>Mark All Read</span>
            </Button>
          )}
        </div>
      </div>

      {error && <Alert type="error" message={error} onDismiss={() => setError(null)} />}

      {loading ? (
        <LoadingState message="Loading notifications..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="No notifications"
          description="You're all caught up on referral and coordination updates."
        />
      ) : (
        <div className="divide-y divide-slate-200 rounded-2xl border border-slate-200 bg-white shadow-xs">
          {items.map((n) => (
            <button
              key={n.id}
              type="button"
              onClick={() => void handleOpen(n)}
              className={`flex w-full items-start justify-between gap-4 px-5 py-4 text-left transition-colors hover:bg-slate-50 ${
                n.is_read ? 'bg-white' : 'bg-sky-50/50'
              }`}
            >
              <div>
                <div className="flex items-center gap-2">
                  {!n.is_read && <span className="h-2 w-2 rounded-full bg-teal-600" />}
                  <p className="text-sm font-semibold text-slate-900">{n.title}</p>
                </div>
                <p className="mt-1 text-sm text-slate-600">{n.message}</p>
                <p className="mt-1 text-xs text-slate-400">
                  {new Date(n.created_at).toLocaleString()}
                </p>
              </div>
              <span className="text-xs font-semibold text-teal-700 shrink-0">
                {n.related_entity_id ? 'View' : n.is_read ? 'Read' : 'Mark read'}
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
