import {
  FileText,
  History,
  LayoutDashboard,
  MessageSquareText,
  Settings,
  Sparkles,
  X,
} from 'lucide-react';
import { NavLink } from 'react-router-dom';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/chat', label: 'AI Assistant', icon: MessageSquareText },
  { to: '/documents', label: 'My Documents', icon: FileText },
  { to: '/history', label: 'Chat History', icon: History },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export default function Sidebar({ open, onClose }) {
  const linkClasses = ({ isActive }) =>
    `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all ${
      isActive
        ? 'bg-brand-50 text-brand-700 shadow-sm ring-1 ring-brand-100'
        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
    }`;

  const content = (
    <div className="flex h-full flex-col bg-white border-r border-slate-200/80">
      <div className="flex h-16 items-center justify-between px-5 border-b border-slate-100">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900 leading-tight">
              RAG Assistant
            </p>
            <p className="text-[11px] font-medium text-slate-400">
              Enterprise Knowledge
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="lg:hidden rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          aria-label="Close sidebar"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 p-3.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={onClose}
              className={linkClasses}
            >
              <Icon className="h-4.5 w-4.5 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-100">
        <div className="rounded-xl bg-slate-50 p-3.5 ring-1 ring-slate-200/60">
          <p className="text-xs font-semibold text-slate-700">Grounded AI Engine</p>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
            Powered by pgvector cosine search, hybrid reranking, and Groq LPU inference.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-64 lg:flex-col z-30">
        {content}
      </aside>

      {/* Mobile drawer */}
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/30 backdrop-blur-[1px]"
            onClick={onClose}
            aria-hidden="true"
          />
          <aside className="relative flex w-64 max-w-[80vw] flex-col shadow-xl">
            {content}
          </aside>
        </div>
      )}
    </>
  );
}
