import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  Database,
  FileText,
  Layers,
  MessageSquare,
  MessageSquareText,
  RefreshCw,
  Upload,
} from 'lucide-react';
import { CardSkeleton, TableSkeleton } from '../components/LoadingSkeleton';
import StatCard from '../components/StatCard';
import { getApiErrorMessage } from '../services/api';
import { dashboardService } from '../services/dashboardService';
import { formatBytes, formatRelativeTime } from '../utils/formatters';

export default function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchStats = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await dashboardService.getStats();
      setStats(data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load dashboard metrics.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStats();
  }, [fetchStats]);

  if (error && !stats) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-white p-8 text-center shadow-card">
        <p className="text-sm font-medium text-rose-600">{error}</p>
        <button
          type="button"
          onClick={fetchStats}
          className="mt-4 inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
        >
          <RefreshCw className="h-4 w-4" />
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Quick action banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            Knowledge Workspace
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Upload enterprise documents and receive cited, grounded answers in seconds.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/documents"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 transition"
          >
            <Upload className="h-4 w-4" />
            Upload Document
          </Link>
          <Link
            to="/chat"
            className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-brand-700 transition"
          >
            <MessageSquareText className="h-4 w-4" />
            Ask AI Assistant
          </Link>
        </div>
      </div>

      {/* Metrics grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {loading ? (
          <>
            <CardSkeleton />
            <CardSkeleton />
            <CardSkeleton />
            <CardSkeleton />
          </>
        ) : (
          <>
            <StatCard
              label="Total Documents"
              value={stats.total_documents}
              subtitle={`${stats.indexed_documents} indexed & searchable`}
              icon={FileText}
              accent="indigo"
            />
            <StatCard
              label="Indexed Chunks"
              value={stats.total_chunks}
              subtitle="384-dim pgvector embeddings"
              icon={Layers}
              accent="emerald"
            />
            <StatCard
              label="Chat Sessions"
              value={stats.total_sessions}
              subtitle="Private conversations"
              icon={MessageSquare}
              accent="sky"
            />
            <StatCard
              label="Total Messages"
              value={stats.total_messages}
              subtitle="Persisted Q&A turns"
              icon={Database}
              accent="violet"
            />
          </>
        )}
      </div>

      {/* Recent docs & conversations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-slate-200/80 bg-white shadow-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
            <h3 className="text-sm font-semibold text-slate-900">Recent Documents</h3>
            <Link
              to="/documents"
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
            >
              View all
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {loading ? (
            <TableSkeleton rows={3} />
          ) : stats.recent_documents.length === 0 ? (
            <div className="p-8 text-center">
              <FileText className="mx-auto h-8 w-8 text-slate-300" />
              <p className="mt-2 text-sm font-medium text-slate-600">No documents uploaded yet</p>
              <p className="mt-1 text-xs text-slate-400">
                Upload a PDF, DOCX, or TXT file to start indexing.
              </p>
            </div>
          ) : (
            <ul className="divide-y divide-slate-100">
              {stats.recent_documents.map((doc) => (
                <li key={doc.id} className="flex items-center justify-between gap-3 px-5 py-3.5 hover:bg-slate-50/70 transition">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-[11px] font-bold uppercase text-brand-700">
                      {doc.file_type}
                    </div>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-800">
                        {doc.filename}
                      </p>
                      <p className="text-xs text-slate-400">
                        {formatBytes(doc.file_size)} • {doc.chunk_count} chunks • {formatRelativeTime(doc.created_at)}
                      </p>
                    </div>
                  </div>
                  <span
                    className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                      doc.upload_status === 'indexed'
                        ? 'bg-emerald-50 text-emerald-700'
                        : doc.upload_status === 'failed'
                        ? 'bg-rose-50 text-rose-700'
                        : 'bg-amber-50 text-amber-700'
                    }`}
                  >
                    {doc.upload_status}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200/80 bg-white shadow-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
            <h3 className="text-sm font-semibold text-slate-900">Recent Conversations</h3>
            <Link
              to="/history"
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
            >
              View all
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {loading ? (
            <TableSkeleton rows={3} />
          ) : stats.recent_sessions.length === 0 ? (
            <div className="p-8 text-center">
              <MessageSquare className="mx-auto h-8 w-8 text-slate-300" />
              <p className="mt-2 text-sm font-medium text-slate-600">No conversations yet</p>
              <p className="mt-1 text-xs text-slate-400">
                Ask your first question in the AI Assistant tab.
              </p>
            </div>
          ) : (
            <ul className="divide-y divide-slate-100">
              {stats.recent_sessions.map((session) => (
                <li key={session.id}>
                  <Link
                    to={`/chat?session=${session.id}`}
                    className="flex items-center justify-between gap-3 px-5 py-3.5 hover:bg-slate-50/70 transition"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-sky-50 text-sky-600">
                        <MessageSquare className="h-4 w-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-slate-800">
                          {session.title}
                        </p>
                        <p className="text-xs text-slate-400">
                          {session.message_count} messages • {formatRelativeTime(session.updated_at)}
                        </p>
                      </div>
                    </div>
                    <ArrowUpRight className="h-4 w-4 shrink-0 text-slate-300" />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
