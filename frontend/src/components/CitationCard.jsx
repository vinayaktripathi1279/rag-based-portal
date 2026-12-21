import { useState } from 'react';
import { ChevronDown, ChevronUp, FileText } from 'lucide-react';

export default function CitationCard({ source, index }) {
  const [expanded, setExpanded] = useState(false);
  const relevancePct = Math.round((source.rerank_score ?? source.similarity ?? 0) * 100);

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/70 transition-colors hover:border-slate-300">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left"
      >
        <div className="flex items-center gap-2 min-w-0">
          <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-brand-100 text-[10px] font-bold text-brand-700">
            {index + 1}
          </span>
          <FileText className="h-3.5 w-3.5 shrink-0 text-slate-400" />
          <span className="truncate text-xs font-medium text-slate-800">
            {source.document_name}
          </span>
          {source.page_number !== null && source.page_number !== undefined && (
            <span className="shrink-0 rounded-md bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-500 ring-1 ring-slate-200">
              p. {source.page_number}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
            {relevancePct}% match
          </span>
          {expanded ? (
            <ChevronUp className="h-3.5 w-3.5 text-slate-400" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
          )}
        </div>
      </button>
      {expanded && (
        <div className="border-t border-slate-200/70 px-3 py-2.5">
          <p className="text-xs leading-relaxed text-slate-600 whitespace-pre-wrap">
            {source.excerpt}
          </p>
          <p className="mt-2 text-[10px] font-medium text-slate-400">
            Chunk #{source.chunk_index} • Similarity: {Number(source.similarity || 0).toFixed(3)} • Method: {source.retrieval_method || 'hybrid'}
          </p>
        </div>
      )}
    </div>
  );
}
