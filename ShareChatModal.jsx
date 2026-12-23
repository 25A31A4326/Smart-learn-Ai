import React, { useEffect, useState } from 'react';
import {
  X,
  Share2,
  Copy,
  Check,
  Loader2,
  AlertTriangle,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { api } from '../api';

export default function ShareChatModal({ open, onClose, conversationId, conversationTitle }) {
  const [share, setShare] = useState(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open || !conversationId) return;
    setLoading(true);
    setError('');
    setCopied(false);
    api
      .getChatShare(conversationId)
      .then((res) => setShare(res.share || null))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [open, conversationId]);

  if (!open) return null;

  const shareUrl = share?.share_token
    ? `${window.location.origin}/?share=${encodeURIComponent(share.share_token)}`
    : '';

  const handleGenerate = async () => {
    setBusy(true);
    setError('');
    try {
      const res = await api.createChatShare(conversationId);
      setShare(res.share);
      setCopied(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleRevoke = async () => {
    setBusy(true);
    setError('');
    try {
      await api.revokeChatShare(conversationId);
      setShare(null);
      setCopied(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleCopy = async () => {
    if (!shareUrl) return;
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2200);
    } catch {
      setError('Could not copy automatically. Please copy the link manually.');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#263B50]/50 backdrop-blur-sm p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Share Conversation"
        className="sl-card w-full max-w-md p-6 space-y-5 shadow-soft bg-[#E8EDF3]"
      >
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="h-9 w-9 rounded-xl bg-[#526E88] text-white sl-on-accent flex items-center justify-center shrink-0">
              <Share2 className="h-4 w-4 sl-on-accent" />
            </div>
            <div className="min-w-0">
              <h2 className="text-base font-semibold text-[#263B50] truncate">Share Conversation</h2>
              <p className="text-xs text-[#50667C] truncate">{conversationTitle || 'Chat'}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-xl text-[#50667C] hover:text-[#263B50] hover:bg-[#D6E0EA]"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="rounded-xl bg-[#D6E0EA] border border-[#B8C6D6] p-3.5 flex items-start gap-2.5 text-xs text-[#3D546B]">
          <ShieldCheck className="h-4 w-4 text-emerald-700 shrink-0 mt-0.5" />
          <span>
            Creates a read-only snapshot. Your password, API keys, authentication tokens, and
            private profile details are never included. You can revoke access anytime.
          </span>
        </div>

        {share?.privacy_warning && (
          <div className="rounded-xl bg-amber-50 border border-amber-200 px-3.5 py-2.5 flex items-start gap-2 text-xs text-amber-900">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-700" />
            <span>
              This conversation appears to contain email addresses, phone numbers, or key-like
              text. Key patterns are automatically redacted; please review before sharing.
            </span>
          </div>
        )}

        {error && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-xs text-rose-800">
            {error}
          </div>
        )}

        {loading ? (
          <div className="py-6 flex items-center justify-center gap-2 text-xs text-[#50667C]">
            <Loader2 className="h-4 w-4 animate-spin text-[#526E88]" />
            Checking share link...
          </div>
        ) : shareUrl ? (
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <input
                readOnly
                value={shareUrl}
                className="sl-input text-xs font-mono flex-1"
                onFocus={(e) => e.target.select()}
              />
              <button
                type="button"
                onClick={handleCopy}
                className="sl-btn-primary text-xs py-2.5 px-3.5 shrink-0"
              >
                {copied ? <Check className="h-4 w-4 sl-on-accent" /> : <Copy className="h-4 w-4 sl-on-accent" />}
                <span className="sl-on-accent">{copied ? 'Copied!' : 'Copy Link'}</span>
              </button>
            </div>
            <div className="flex items-center justify-between gap-2 pt-1">
              <button
                type="button"
                disabled={busy}
                onClick={handleRevoke}
                className="inline-flex items-center gap-1.5 text-xs text-rose-700 hover:text-rose-900 font-medium"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Revoke Link
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleGenerate}
                className="text-xs text-[#3C6487] hover:text-[#263B50] font-medium"
              >
                Refresh Snapshot
              </button>
            </div>
          </div>
        ) : (
          <button
            type="button"
            disabled={busy}
            onClick={handleGenerate}
            className="sl-btn-primary w-full py-2.5"
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin sl-on-accent" /> : <Share2 className="h-4 w-4 sl-on-accent" />}
            <span className="sl-on-accent">{busy ? 'Generating Link...' : 'Generate Shareable Link'}</span>
          </button>
        )}
      </div>
    </div>
  );
}
