import { useEffect, useState } from 'react';
import { CheckCircle2, Lock, Server, User, XCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { getApiErrorMessage } from '../services/api';
import { authService } from '../services/authService';

export default function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const { showToast } = useToast();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [savingPassword, setSavingPassword] = useState(false);

  const [health, setHealth] = useState(null);

  useEffect(() => {
    authService.health().then(setHealth).catch(() => setHealth(null));
  }, []);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await authService.updateProfile(fullName);
      await refreshUser();
      showToast('Profile updated.', 'success');
    } catch (err) {
      showToast(getApiErrorMessage(err, 'Failed to update profile.'), 'error');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    if (newPassword.length < 8) {
      showToast('New password must be at least 8 characters.', 'error');
      return;
    }
    setSavingPassword(true);
    try {
      await authService.changePassword(currentPassword, newPassword);
      setCurrentPassword('');
      setNewPassword('');
      showToast('Password updated successfully.', 'success');
    } catch (err) {
      showToast(getApiErrorMessage(err, 'Failed to update password.'), 'error');
    } finally {
      setSavingPassword(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      {/* Profile */}
      <form
        onSubmit={handleSaveProfile}
        className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card space-y-4"
      >
        <div className="flex items-center gap-2.5">
          <User className="h-5 w-5 text-brand-600" />
          <h2 className="text-base font-semibold text-slate-900">Profile</h2>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1.5">Full Name</label>
            <input
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-sm outline-none focus:border-brand-500 focus:bg-white"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1.5">Email</label>
            <input
              type="email"
              value={user?.email || ''}
              disabled
              className="w-full rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2.5 text-sm text-slate-500"
            />
          </div>
        </div>
        <button
          type="submit"
          disabled={savingProfile}
          className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
        >
          {savingProfile ? 'Saving...' : 'Save Changes'}
        </button>
      </form>

      {/* Password */}
      <form
        onSubmit={handleChangePassword}
        className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card space-y-4"
      >
        <div className="flex items-center gap-2.5">
          <Lock className="h-5 w-5 text-brand-600" />
          <h2 className="text-base font-semibold text-slate-900">Change Password</h2>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1.5">
              Current Password
            </label>
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-sm outline-none focus:border-brand-500 focus:bg-white"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1.5">
              New Password
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-sm outline-none focus:border-brand-500 focus:bg-white"
            />
          </div>
        </div>
        <button
          type="submit"
          disabled={savingPassword}
          className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-60"
        >
          {savingPassword ? 'Updating...' : 'Update Password'}
        </button>
      </form>

      {/* System Status */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card space-y-4">
        <div className="flex items-center gap-2.5">
          <Server className="h-5 w-5 text-brand-600" />
          <h2 className="text-base font-semibold text-slate-900">System Health</h2>
        </div>
        {!health ? (
          <p className="text-sm text-slate-500">Checking backend status...</p>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            {[
              { label: 'API Status', value: health.status, ok: health.status === 'healthy' },
              { label: 'Database', value: health.database, ok: health.database === 'ok' },
              { label: 'Vector Engine', value: health.pgvector, ok: health.pgvector !== 'missing' },
              {
                label: 'Groq LLM',
                value: health.llm_configured ? 'Configured' : 'Missing API Key',
                ok: health.llm_configured,
              },
              { label: 'Embedding Model', value: health.embedding_model, ok: true },
              { label: 'Environment', value: health.environment, ok: true },
            ].map((item) => (
              <div
                key={item.label}
                className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/70 px-3.5 py-2.5"
              >
                <span className="text-xs font-medium text-slate-500">{item.label}</span>
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                  {item.ok ? (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                  ) : (
                    <XCircle className="h-3.5 w-3.5 text-rose-500" />
                  )}
                  {item.value}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
