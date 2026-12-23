import React from 'react';

export function DifficultyBadge({ difficulty = 'easy' }) {
  const styles = {
    easy: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    medium: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    hard: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  };
  const label = difficulty.charAt(0).toUpperCase() + difficulty.slice(1);
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${styles[difficulty] || styles.easy}`}>
      {label}
    </span>
  );
}

export function StatusBadge({ status }) {
  const map = {
    Completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    'Knowledge Ready': 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    'In Progress': 'bg-blue-500/15 text-blue-300 border-blue-500/30',
    Processing: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
    Recommended: 'bg-brand-purple/20 text-brand-lavender border-brand-purple/40',
    Locked: 'bg-slate-700/40 text-slate-400 border-slate-700',
    'Additional Information Required': 'bg-amber-500/15 text-amber-300 border-amber-500/35',
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border whitespace-nowrap ${map[status] || 'bg-slate-700/40 text-slate-300 border-slate-700'}`}>
      {status}
    </span>
  );
}

export function SourceBadge({ sourceType }) {
  const map = {
    gemini_rag: { label: 'Gemini AI + RAG', cls: 'bg-brand-purple/20 text-brand-lavender border-brand-purple/35' },
    rag_local: { label: 'Local RAG (Grounded)', cls: 'bg-blue-500/15 text-blue-300 border-blue-500/30' },
    verified_bank: { label: 'Verified Question Bank', cls: 'bg-slate-700/40 text-slate-300 border-slate-700' },
  };
  const info = map[sourceType] || map.verified_bank;
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${info.cls}`}>
      {info.label}
    </span>
  );
}

export function QuestionTypeBadge({ type }) {
  const map = {
    mcq: 'Multiple Choice',
    conceptual: 'Conceptual',
    coding: 'Coding',
  };
  return (
    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-navy-900 border border-slate-700/80 text-slate-300">
      {map[type] || type}
    </span>
  );
}
