import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, History, MessageSquare, RefreshCw, Trash2 } from 'lucide-react';
import ConfirmModal from '../components/ConfirmModal';
import { TableSkeleton } from '../components/LoadingSkeleton';
import { useToast } from '../context/ToastContext';
import { getApiErrorMessage } from '../services/api';
import { chatService } from '../services/chatService';
import { formatDateTime } from '../utils/formatters';

export default function HistoryPage() {
  const { showToast } = useToast();
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadSessions = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await chatService.getSessions();
      setSessions(data.sessions || []);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load chat history.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await chatService.deleteSession(deleteTarget.id);
      setSessions((prev) => prev.filter((s) => s.id !== deleteTarget.id));
      showToast('Conversation deleted.', 'success');
      setDeleteTarget(null);
    } catch (err) {
      showToast(getApiErrorMessage(err, 'Failed to delete conversation.'), 'error');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-500">
          {sessions.length} saved conversation{sessions.length === 1 ? '' : 's'}
        </p>
        <button
          type="button"
          onClick={loadSessions}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      <div className="rounded-2xl border border-slate-200/80 bg-white shadow-card overflow-hidden">
        {error && (
          <div className="m-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {loading ? (
          <TableSkeleton rows={5} />
        ) : sessions.length === 0 ? (
          <div className="p-14 text-center">
            <History className="mx-auto h-10 w-10 text-slate-300" />
            <p className="mt-3 text-sm font-semibold text-slate-700">No chat history yet</p>
            <p className="mt-1 text-xs text-slate-400">
              Start a conversation with the AI Assistant to see it saved here.
            </p>
            <Link
              to="/chat"
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
            >
              Open AI Assistant
            </Link>
          </div>
        ) : (
          <ul className="divide-y divide-slate-100">
            {sessions.map((sess) => (
              <li key={sess.id} className="flex items-center justify-between gap-4 px-5 py-4 hover:bg-slate-50/70 transition">
                <div className="flex items-center gap-3 min-w-0">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                    <MessageSquare className="h-5 w-5" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">
                      {sess.title}
                    </p>
                    <p className="text-xs text-slate-400">
                      {sess.message_count} messages • Last updated {formatDateTime(sess.updated_at)}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Link
                    to={`/chat?session=${sess.id}`}
                    className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Resume
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(sess)}
                    className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600 transition"
                    aria-label="Delete session"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete conversation?"
        description={`"${deleteTarget?.title}" and all its messages will be permanently deleted.`}
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
