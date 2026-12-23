import React, { useState } from 'react';
import { X, LogIn, UserPlus, Sparkles } from 'lucide-react';
import { api } from '../api';

export default function AuthModal({ open, onClose, onAuthenticated }) {
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    institution: '',
    department: '',
    year_of_study: '',
    knowledge_level: 'Beginner',
  });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res =
        mode === 'login'
          ? await api.login(form.email, form.password)
          : await api.register(form);
      onAuthenticated(res.token, res.user);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async () => {
    setError('');
    setLoading(true);
    try {
      const res = await api.demoLogin();
      onAuthenticated(res.token, res.user);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
      <div className="sl-card w-full max-w-md p-6 relative shadow-soft">
        <button onClick={onClose} className="absolute right-4 top-4 text-slate-400 hover:text-white p-1 rounded-lg hover:bg-navy-700">
          <X className="w-4 h-4" />
        </button>

        <h2 className="text-lg font-semibold text-white">
          {mode === 'login' ? 'Sign in to SmartLearn AI' : 'Create Student Account'}
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Each student account keeps completely isolated knowledge profiles, subjects, and documents.
        </p>

        <div className="flex gap-2 mt-4 p-1 rounded-xl bg-navy-900 border border-slate-800">
          <button
            type="button"
            onClick={() => { setMode('login'); setError(''); }}
            className={`flex-1 py-1.5 text-xs font-medium rounded-lg transition ${mode === 'login' ? 'bg-brand-violet text-white' : 'text-slate-400 hover:text-white'}`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => { setMode('register'); setError(''); }}
            className={`flex-1 py-1.5 text-xs font-medium rounded-lg transition ${mode === 'register' ? 'bg-brand-violet text-white' : 'text-slate-400 hover:text-white'}`}
          >
            Create Account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          {mode === 'register' && (
            <div>
              <label className="sl-label">Full Name</label>
              <input
                className="sl-input"
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                placeholder="e.g., Priya Nair"
              />
            </div>
          )}
          <div>
            <label className="sl-label">Email Address</label>
            <input
              type="email"
              className="sl-input"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="student@college.edu"
            />
          </div>
          <div>
            <label className="sl-label">Password</label>
            <input
              type="password"
              className="sl-input"
              required
              minLength={6}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              placeholder="Minimum 6 characters"
            />
          </div>
          {mode === 'register' && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="sl-label">Institution (optional)</label>
                <input
                  className="sl-input"
                  value={form.institution}
                  onChange={(e) => setForm({ ...form, institution: e.target.value })}
                  placeholder="College name"
                />
              </div>
              <div>
                <label className="sl-label">Knowledge Level</label>
                <select
                  className="sl-input"
                  value={form.knowledge_level}
                  onChange={(e) => setForm({ ...form, knowledge_level: e.target.value })}
                >
                  <option>Beginner</option>
                  <option>Intermediate</option>
                  <option>Advanced</option>
                </select>
              </div>
            </div>
          )}

          {error && <p className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/20 rounded-lg px-3 py-2">{error}</p>}

          <button type="submit" disabled={loading} className="sl-btn-primary w-full mt-2">
            {mode === 'login' ? <LogIn className="w-4 h-4" /> : <UserPlus className="w-4 h-4" />}
            {loading ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <div className="mt-4 pt-4 border-t border-slate-800 flex items-center justify-between gap-2">
          <span className="text-xs text-slate-400">Want to explore Rahul's demo profile?</span>
          <button type="button" onClick={handleDemo} disabled={loading} className="text-xs font-medium text-brand-lavender hover:text-white inline-flex items-center gap-1">
            <Sparkles className="w-3.5 h-3.5" />
            Use Demo Account
          </button>
        </div>
      </div>
    </div>
  );
}
