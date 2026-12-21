import { useCallback, useEffect, useState } from 'react';
import { FileText, RefreshCw, Search, Trash2 } from 'lucide-react';
import ConfirmModal from '../components/ConfirmModal';
import FileDropzone from '../components/FileDropzone';
import { TableSkeleton } from '../components/LoadingSkeleton';
import { useToast } from '../context/ToastContext';
import { getApiErrorMessage } from '../services/api';
import { documentService } from '../services/documentService';
import { formatBytes, formatDateTime } from '../utils/formatters';

const STATUS_BADGE = {
  indexed: 'bg-emerald-50 text-emerald-700 ring-emerald-200/70',
  processing: 'bg-amber-50 text-amber-700 ring-amber-200/70',
  pending: 'bg-slate-100 text-slate-600 ring-slate-200',
  failed: 'bg-rose-50 text-rose-700 ring-rose-200/70',
};

export default function DocumentsPage() {
  const { showToast } = useToast();
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await documentService.list();
      setDocuments(data.documents || []);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to fetch documents.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const handleUpload = async (file) => {
    setUploading(true);
    setUploadProgress(0);
    try {
      const result = await documentService.upload(file, (pct) => setUploadProgress(pct));
      showToast(result.message, result.duplicate ? 'info' : 'success');
      await loadDocuments();
    } catch (err) {
      showToast(getApiErrorMessage(err, 'Document upload failed.'), 'error');
    } finally {
      setUploading(false);
      setUploadProgress(0);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await documentService.remove(deleteTarget.id);
      setDocuments((prev) => prev.filter((d) => d.id !== deleteTarget.id));
      showToast(`Deleted "${deleteTarget.filename}"`, 'success');
      setDeleteTarget(null);
    } catch (err) {
      showToast(getApiErrorMessage(err, 'Failed to delete document.'), 'error');
    } finally {
      setDeleting(false);
    }
  };

  const filtered = documents.filter((doc) =>
    doc.filename.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <FileDropzone
        onFileSelected={handleUpload}
        uploading={uploading}
        progress={uploadProgress}
      />

      <div className="rounded-2xl border border-slate-200/80 bg-white shadow-card overflow-hidden">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Uploaded Documents ({documents.length})
            </h2>
            <p className="text-xs text-slate-400">
              All files are chunked into 384-dimensional vectors for semantic & hybrid search.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter by filename..."
                className="w-full sm:w-56 rounded-xl border border-slate-200 bg-slate-50/50 pl-9 pr-3 py-1.5 text-xs text-slate-800 outline-none focus:border-brand-500 focus:bg-white"
              />
            </div>
            <button
              type="button"
              onClick={loadDocuments}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>

        {error && (
          <div className="m-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 flex items-center justify-between">
            <span>{error}</span>
            <button type="button" onClick={loadDocuments} className="font-semibold underline">
              Retry
            </button>
          </div>
        )}

        {loading ? (
          <TableSkeleton rows={5} />
        ) : filtered.length === 0 ? (
          <div className="px-6 py-14 text-center">
            <FileText className="mx-auto h-10 w-10 text-slate-300" />
            <p className="mt-3 text-sm font-semibold text-slate-700">
              {documents.length === 0 ? 'Your knowledge base is empty' : 'No matching documents'}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {documents.length === 0
                ? 'Drag and drop a PDF, DOCX, or TXT file above to get started.'
                : 'Try clearing your search filter.'}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3">Document</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Size</th>
                  <th className="px-4 py-3">Chunks</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Uploaded</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/60 transition">
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-3 min-w-[200px]">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                          <FileText className="h-4 w-4" />
                        </div>
                        <span className="font-medium text-slate-800 truncate max-w-xs" title={doc.filename}>
                          {doc.filename}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 uppercase text-xs font-semibold text-slate-500">
                      {doc.file_type}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-600">
                      {formatBytes(doc.file_size)}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-600">
                      {doc.chunk_count} {doc.page_count ? `(${doc.page_count}p)` : ''}
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ring-inset ${
                          STATUS_BADGE[doc.upload_status] || STATUS_BADGE.pending
                        }`}
                      >
                        {doc.upload_status}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-500 whitespace-nowrap">
                      {formatDateTime(doc.created_at)}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => setDeleteTarget(doc)}
                        title="Delete document"
                        className="inline-flex items-center gap-1 rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600 transition"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete document?"
        description={`"${deleteTarget?.filename}" and all of its indexed vector chunks will be permanently removed.`}
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
