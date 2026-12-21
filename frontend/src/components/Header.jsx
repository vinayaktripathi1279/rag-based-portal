import { LogOut, Menu } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { getInitials } from '../utils/formatters';

const PAGE_TITLES = {
  '/': { title: 'Dashboard', subtitle: 'Overview of your knowledge base and activity' },
  '/chat': { title: 'AI Assistant', subtitle: 'Ask grounded questions across your documents' },
  '/documents': { title: 'My Documents', subtitle: 'Upload, inspect, and manage indexed files' },
  '/history': { title: 'Chat History', subtitle: 'Browse and resume previous conversations' },
  '/settings': { title: 'Settings', subtitle: 'Account profile, security, and system status' },
};

export default function Header({ onOpenSidebar }) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const info = PAGE_TITLES[location.pathname] || PAGE_TITLES['/'];

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenSidebar}
          className="lg:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div className="min-w-0">
          <h1 className="text-base sm:text-lg font-semibold text-slate-900 truncate">
            {info.title}
          </h1>
          <p className="hidden sm:block text-xs text-slate-500 truncate">
            {info.subtitle}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div className="hidden sm:flex flex-col items-end">
          <span className="text-sm font-medium text-slate-800 leading-tight">
            {user?.full_name || user?.email}
          </span>
          <span className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
            {user?.role || 'user'}
          </span>
        </div>
        <div className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-100 text-xs font-semibold text-brand-700 ring-1 ring-brand-200">
          {getInitials(user?.full_name, user?.email)}
        </div>
        <button
          type="button"
          onClick={handleLogout}
          title="Sign out"
          className="flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 hover:text-slate-900 transition-colors"
        >
          <LogOut className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Sign out</span>
        </button>
      </div>
    </header>
  );
}
