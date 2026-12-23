import React, { useEffect, useState } from 'react';
import {
  X,
  KeyRound,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Loader2,
  ExternalLink,
  ShieldCheck,
  Trash2,
  Star,
  PlugZap,
  Save,
} from 'lucide-react';
import { api } from '../api';

const STATUS_STYLE = {
  Connected: {
    cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
    icon: CheckCircle2,
  },
  'Not Configured': {
    cls: 'bg-slate-700/40 text-slate-300 border-slate-600/50',
    icon: KeyRound,
  },
  'Not Tested': {
    cls: 'bg-blue-500/15 text-blue-300 border-blue-500/35',
    icon: PlugZap,
  },
  'Invalid API Key': {
    cls: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
    icon: XCircle,
  },
  'Connection Failed': {
    cls: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
    icon: XCircle,
  },
  'Quota Exceeded': {
    cls: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
    icon: AlertTriangle,
  },
};

function ProviderStatusPill({ status }) {
  const meta = STATUS_STYLE[status] || STATUS_STYLE['Not Configured'];
  const Icon = meta.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium whitespace-nowrap ${meta.cls}`}
    >
      <Icon className="h-3 w-3 shrink-0" />
      {status || 'Not Configured'}
    </span>
  );
}

export default function ApiSettingsModal({ open, onClose, providersInfo, onUpdated }) {
  const [drafts, setDrafts] = useState({});
  const [busyId, setBusyId] = useState('');
  const [testingId, setTestingId] = useState('');
  const [notice, setNotice] = useState({ type: '', text: '' });

  useEffect(() => {
    if (!open) return;
    const next = {};
    (providersInfo?.providers || []).forEach((p) => {
      next[p.provider_id] = {
        api_key: '',
        default_model: p.default_model || '',
        base_url: p.base_url || '',
        display_name: p.display_name || '',
      };
    });
    setDrafts(next);
    setNotice({ type: '', text: '' });
  }, [open, providersInfo]);

  if (!open) return null;

  const updateDraft = (pid, patch) => {
    setDrafts((prev) => ({
      ...prev,
      [pid]: { ...(prev[pid] || {}), ...patch },
    }));
  };

  const handleSave = async (provider, setAsDefault = false) => {
    const pid = provider.provider_id;
    const d = drafts[pid] || {};
    setBusyId(pid);
    setNotice({ type: '', text: '' });
    try {
      const payload = {
        default_model: d.default_model,
        is_default: setAsDefault ? true : provider.is_default,
        enabled: true,
      };
      if (d.api_key && d.api_key.trim()) {
        payload.api_key = d.api_key.trim();
      }
      if (pid === 'custom') {
        payload.base_url = (d.base_url || '').trim();
        payload.display_name = (d.display_name || 'Custom OpenAI-Compatible').trim();
      }
      const updated = await api.saveChatProviderConfig(pid, payload);
      onUpdated?.(updated);
      updateDraft(pid, { api_key: '' });
      setNotice({
        type: 'success',
        text: setAsDefault
          ? `${provider.display_name} set as default provider.`
          : `${provider.display_name} settings saved securely. Click Test Connection to verify.`,
      });
    } catch (err) {
      setNotice({ type: 'error', text: err.message });
    } finally {
      setBusyId('');
    }
  };

  const handleClearKey = async (provider) => {
    const pid = provider.provider_id;
    setBusyId(pid);
    setNotice({ type: '', text: '' });
    try {
      const updated = await api.saveChatProviderConfig(pid, { clear_api_key: true });
      onUpdated?.(updated);
      updateDraft(pid, { api_key: '' });
      setNotice({
        type: 'success',
        text: `Removed saved API key for ${provider.display_name}.`,
      });
    } catch (err) {
      setNotice({ type: 'error', text: err.message });
    } finally {
      setBusyId('');
    }
  };

  const handleTest = async (provider) => {
    const pid = provider.provider_id;
    const d = drafts[pid] || {};
    setTestingId(pid);
    setNotice({ type: '', text: '' });
    try {
      const payload = { model: d.default_model || provider.default_model };
      if (d.api_key && d.api_key.trim()) {
        payload.api_key = d.api_key.trim();
      }
      if (pid === 'custom' && d.base_url) {
        payload.base_url = d.base_url.trim();
      }
      const res = await api.testChatProvider(pid, payload);
      if (res.providers_state) onUpdated?.(res.providers_state);
      const t = res.test;
      setNotice({
        type: t.status === 'Connected' ? 'success' : 'error',
        text: `${provider.display_name}: ${t.status} — ${t.message}`,
      });
    } catch (err) {
      setNotice({ type: 'error', text: err.message });
    } finally {
      setTestingId('');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-label="AI Provider and API Settings"
        className="sl-card w-full max-w-3xl max-h-[90vh] flex flex-col overflow-hidden border-slate-700/80 shadow-soft"
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between gap-4 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <div className="h-10 w-10 rounded-xl bg-brand-purple/20 border border-brand-purple/35 flex items-center justify-center text-brand-lavender shrink-0">
              <KeyRound className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <h2 className="text-base font-semibold text-white truncate">
                AI Provider &amp; API Settings
              </h2>
              <p className="text-xs text-slate-400">
                Configure Google Gemini, OpenAI, or Anthropic Claude independently.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-navy-700 transition-colors"
            aria-label="Close API Settings"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-4">
          {/* Security Banner */}
          <div className="rounded-xl bg-navy-900 border border-slate-800 px-4 py-3 flex items-start gap-3 text-xs text-slate-300">
            <ShieldCheck className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
            <p className="leading-relaxed">
              API keys are stored <strong>encrypted on the backend</strong> (or loaded from{' '}
              <code className="font-mono text-brand-lavender">backend/.env</code>) and are never
              exposed to browser code or logs. Status only shows{' '}
              <strong className="text-emerald-300">Connected</strong> after a real API test
              succeeds.
            </p>
          </div>

          {notice.text && (
            <div
              className={`rounded-xl border px-4 py-2.5 text-xs flex items-start gap-2 ${
                notice.type === 'success'
                  ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
                  : 'bg-rose-500/10 border-rose-500/30 text-rose-200'
              }`}
            >
              {notice.type === 'success' ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
              ) : (
                <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
              )}
              <span className="break-words">{notice.text}</span>
            </div>
          )}

          {/* Provider Cards */}
          <div className="space-y-4">
            {(providersInfo?.providers || []).map((p) => {
              const pid = p.provider_id;
              const d = drafts[pid] || {};
              const isBusy = busyId === pid;
              const isTesting = testingId === pid;
              const isDefault = p.provider_id === providersInfo.default_provider_id;

              return (
                <div
                  key={pid}
                  className={`rounded-2xl bg-navy-850 border p-4 sm:p-5 space-y-4 ${
                    isDefault ? 'border-brand-purple/45' : 'border-slate-800'
                  }`}
                >
                  {/* Top row */}
                  <div className="flex flex-wrap sm:flex-nowrap items-start justify-between gap-3">
                    <div className="space-y-1 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-semibold text-white">{p.display_name}</h3>
                        <ProviderStatusPill status={p.connection_status} />
                        {isDefault && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-brand-purple/20 border border-brand-purple/35 px-2 py-0.5 text-[10px] font-medium text-brand-lavender">
                            <Star className="h-2.5 w-2.5 fill-current" />
                            Default
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-400">
                        {p.setup_steps}{' '}
                        {p.docs_url && (
                          <a
                            href={p.docs_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-brand-sky hover:underline ml-1"
                          >
                            Get key ({p.docs_label})
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </p>
                    </div>

                    <div className="flex items-center gap-2 text-[11px] text-slate-500 shrink-0 whitespace-nowrap">
                      <span>Env:</span>
                      <code className="font-mono text-slate-300 bg-navy-900 border border-slate-800 px-1.5 py-0.5 rounded">
                        {p.env_var}
                      </code>
                    </div>
                  </div>

                  {/* Inputs */}
                  <div className="grid sm:grid-cols-2 gap-3">
                    <div>
                      <label className="sl-label">
                        API Key{' '}
                        {p.has_key && (
                          <span className="text-emerald-400 ml-1">
                            ({p.source === 'env' ? 'Loaded from .env' : 'Saved securely'})
                          </span>
                        )}
                      </label>
                      <input
                        type="password"
                        autoComplete="new-password"
                        className="sl-input text-xs font-mono"
                        placeholder={
                          p.has_key ? '•••••••••••• (leave blank to keep current)' : p.key_placeholder
                        }
                        value={d.api_key || ''}
                        onChange={(e) => updateDraft(pid, { api_key: e.target.value })}
                      />
                    </div>

                    <div>
                      <label className="sl-label">Default Model</label>
                      {p.models?.length > 0 ? (
                        <select
                          className="sl-input text-xs"
                          value={d.default_model || ''}
                          onChange={(e) => updateDraft(pid, { default_model: e.target.value })}
                        >
                          {p.models.map((m) => (
                            <option key={m} value={m}>
                              {m}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <input
                          className="sl-input text-xs font-mono"
                          placeholder="e.g., llama3.1 or meta-llama/..."
                          value={d.default_model || ''}
                          onChange={(e) => updateDraft(pid, { default_model: e.target.value })}
                        />
                      )}
                    </div>

                    {pid === 'custom' && (
                      <div className="sm:col-span-2 grid sm:grid-cols-2 gap-3">
                        <div>
                          <label className="sl-label">Display Name</label>
                          <input
                            className="sl-input text-xs"
                            placeholder="e.g., Ollama / OpenRouter"
                            value={d.display_name || ''}
                            onChange={(e) => updateDraft(pid, { display_name: e.target.value })}
                          />
                        </div>
                        <div>
                          <label className="sl-label">OpenAI-Compatible Base URL</label>
                          <input
                            className="sl-input text-xs font-mono"
                            placeholder="e.g., https://openrouter.ai/api/v1"
                            value={d.base_url || ''}
                            onChange={(e) => updateDraft(pid, { base_url: e.target.value })}
                          />
                        </div>
                      </div>
                    )}
                  </div>

                  {/* URL mistake warning */}
                  {p.key_looks_like_url && (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 px-3.5 py-2.5 flex items-start gap-2 text-xs text-amber-900">
                      <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
                      <span>
                        The saved value looks like a <strong>website URL</strong>, not an API key.
                        Click <strong>Remove Key</strong> and paste your actual secret key (starts
                        with <code className="font-mono">{p.key_placeholder}</code>).
                      </span>
                    </div>
                  )}

                  {/* Last test note */}
                  {p.last_message && (
                    <p className="text-[11px] text-slate-400 bg-navy-900/70 border border-slate-800/80 rounded-lg px-3 py-2 break-words">
                      {p.last_message}
                    </p>
                  )}

                  {/* Actions */}
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex items-center gap-2 text-[11px] text-slate-500">
                      <span>
                        {p.sdk_installed ? 'Official SDK ready' : 'Using direct HTTPS API'}
                      </span>
                      {p.last_latency_ms > 0 && (
                        <span>· Last test: {p.last_latency_ms} ms</span>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {p.source === 'saved' && (
                        <button
                          type="button"
                          disabled={isBusy || isTesting}
                          onClick={() => handleClearKey(p)}
                          className="sl-btn-ghost text-xs py-1.5 px-2.5 text-rose-300 hover:text-rose-200 hover:bg-rose-500/10"
                          title="Remove saved API key"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Remove Key
                        </button>
                      )}

                      {p.configured && !isDefault && (
                        <button
                          type="button"
                          disabled={isBusy || isTesting}
                          onClick={() => handleSave(p, true)}
                          className="sl-btn-secondary text-xs py-1.5 px-3"
                        >
                          <Star className="h-3.5 w-3.5" />
                          Set Default
                        </button>
                      )}

                      <button
                        type="button"
                        disabled={isBusy || isTesting}
                        onClick={() => handleTest(p)}
                        className="sl-btn-secondary text-xs py-1.5 px-3"
                      >
                        {isTesting ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <PlugZap className="h-3.5 w-3.5 text-brand-sky" />
                        )}
                        {isTesting ? 'Testing...' : 'Test Connection'}
                      </button>

                      <button
                        type="button"
                        disabled={isBusy || isTesting}
                        onClick={() => handleSave(p, false)}
                        className="sl-btn-primary text-xs py-1.5 px-3"
                      >
                        {isBusy ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Save className="h-3.5 w-3.5" />
                        )}
                        Save
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-3.5 border-t border-slate-800 flex items-center justify-between gap-4 shrink-0 bg-navy-900/60">
          <p className="text-[11px] text-slate-500">
            At least one configured provider is required for live chatbot replies.
          </p>
          <button type="button" onClick={onClose} className="sl-btn-secondary text-xs py-2 px-4">
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
