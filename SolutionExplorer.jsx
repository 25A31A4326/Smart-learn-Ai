import React, { useEffect, useState } from 'react';
import {
  Search,
  Bookmark,
  BookmarkCheck,
  Save,
  CheckCircle2,
  Copy,
  Check,
  Loader2,
  Clock,
  Code2,
  AlertTriangle,
  ArrowLeft,
} from 'lucide-react';
import { api } from '../api';

const LANG_OPTIONS = [
  { id: 'all', label: 'All Languages' },
  { id: 'python', label: 'Python' },
  { id: 'java', label: 'Java' },
  { id: 'c', label: 'C' },
  { id: 'cpp', label: 'C++' },
  { id: 'javascript', label: 'JavaScript' },
];

export default function SolutionExplorer({ onOpenInWorkspace }) {
  const [problems, setProblems] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);

  const [query, setQuery] = useState('');
  const [language, setLanguage] = useState('python');
  const [category, setCategory] = useState('All');
  const [difficulty, setDifficulty] = useState('All');
  const [statusFilter, setStatusFilter] = useState('all');

  const [selectedSol, setSelectedSol] = useState(null);
  const [loadingSol, setLoadingSol] = useState(false);
  const [copiedCode, setCopiedCode] = useState(false);
  const [error, setError] = useState('');

  const loadList = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.listCodingProblems({
        q: query,
        language,
        category,
        difficulty,
        status: statusFilter === 'all' ? '' : statusFilter,
      });
      setProblems(res.problems || []);
      setCategories(res.categories || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(loadList, 180);
    return () => clearTimeout(t);
  }, [query, language, category, difficulty, statusFilter]);

  const openSolution = async (problemId) => {
    setLoadingSol(true);
    setError('');
    try {
      const res = await api.getCodingSolution(problemId);
      setSelectedSol(res.solution);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingSol(false);
    }
  };

  const toggleFlag = async (p, field) => {
    try {
      const next = !p[field];
      await api.toggleCodingBookmark(p.id, { [field]: next });
      setProblems((prev) => prev.map((it) => (it.id === p.id ? { ...it, [field]: next } : it)));
      if (selectedSol?.id === p.id) {
        setSelectedSol((prev) => ({ ...prev, [field]: next }));
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const activeLang = language === 'all' ? 'python' : language;

  const copyCode = async (codeText) => {
    try {
      await navigator.clipboard.writeText(codeText || '');
      setCopiedCode(true);
      setTimeout(() => setCopiedCode(false), 1800);
    } catch {
      // ignore
    }
  };

  if (selectedSol) {
    const solCode = selectedSol.solution_code?.[activeLang] || selectedSol.solution_code?.python || '';
    const sample = selectedSol.examples?.[0] || {};
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => setSelectedSol(null)}
            className="sl-btn-secondary text-xs py-2 px-3"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Solution Explorer
          </button>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={activeLang}
              onChange={(e) => setLanguage(e.target.value)}
              className="sl-input text-xs py-1.5 w-auto"
            >
              {LANG_OPTIONS.filter((l) => l.id !== 'all').map((l) => (
                <option key={l.id} value={l.id}>{l.label}</option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => toggleFlag(selectedSol, 'is_saved')}
              className={`sl-btn-secondary text-xs py-1.5 px-3 ${selectedSol.is_saved ? 'border-[#526E88] bg-[#C7D6E5]' : ''}`}
            >
              <Save className="h-3.5 w-3.5" />
              {selectedSol.is_saved ? 'Saved' : 'Save Solution'}
            </button>

            <button
              type="button"
              onClick={() => toggleFlag(selectedSol, 'is_bookmarked')}
              className={`sl-btn-secondary text-xs py-1.5 px-3 ${selectedSol.is_bookmarked ? 'border-[#526E88] bg-[#C7D6E5]' : ''}`}
            >
              {selectedSol.is_bookmarked ? <BookmarkCheck className="h-3.5 w-3.5" /> : <Bookmark className="h-3.5 w-3.5" />}
              {selectedSol.is_bookmarked ? 'Bookmarked' : 'Bookmark'}
            </button>

            {onOpenInWorkspace && (
              <button
                type="button"
                onClick={() => onOpenInWorkspace(selectedSol.id, activeLang)}
                className="sl-btn-primary text-xs py-1.5 px-3"
              >
                <Code2 className="h-3.5 w-3.5 sl-on-accent" />
                <span className="sl-on-accent">Practice in Editor</span>
              </button>
            )}
          </div>
        </div>

        <div className="sl-card p-6 space-y-5">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-1.5">
              <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#E8EDF3] border border-[#B8C6D6] text-[#3C5873]">
                {selectedSol.category}
              </span>
              <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#E8EDF3] border border-[#B8C6D6] text-[#263B50]">
                {selectedSol.difficulty}
              </span>
              {selectedSol.is_solved && (
                <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-200">
                  <CheckCircle2 className="h-3 w-3" /> Solved
                </span>
              )}
            </div>
            <h2 className="text-xl font-bold text-[#263B50]">{selectedSol.title}</h2>
            <p className="text-sm text-[#3D546B] mt-2 leading-relaxed whitespace-pre-line">
              {selectedSol.description}
            </p>
          </div>

          <div className="grid md:grid-cols-2 gap-4">
            <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-4 space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[#3C5873]">Approach</h3>
              <p className="text-sm text-[#263B50] leading-relaxed">{selectedSol.approach}</p>
            </div>
            <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-4 space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[#3C5873]">Complexity</h3>
              <div className="flex flex-wrap gap-4 text-sm text-[#263B50]">
                <div><span className="text-[#50667C]">Time:</span> <code className="font-mono font-semibold">{selectedSol.time_complexity}</code></div>
                <div><span className="text-[#50667C]">Space:</span> <code className="font-mono font-semibold">{selectedSol.space_complexity}</code></div>
              </div>
              <p className="text-xs text-[#50667C] pt-1 font-mono whitespace-pre-wrap">{selectedSol.algorithm}</p>
            </div>
          </div>

          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-4 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#3C5873]">Step-by-Step Explanation</h3>
            <ol className="list-decimal pl-5 space-y-1 text-sm text-[#263B50]">
              {(selectedSol.step_by_step || []).map((st, idx) => <li key={idx}>{st}</li>)}
            </ol>
          </div>

          <div className="rounded-xl overflow-hidden border border-[#2F4459] bg-[#1C2A39]">
            <div className="flex items-center justify-between px-4 py-2.5 bg-[#26384A] border-b border-[#344A60]">
              <span className="text-xs font-mono uppercase tracking-wider text-[#CFE0F0]">
                Complete Working Code ({activeLang})
              </span>
              <button
                type="button"
                onClick={() => copyCode(solCode)}
                className="inline-flex items-center gap-1.5 text-xs text-[#E3EDF7] hover:text-white sl-on-accent"
              >
                {copiedCode ? <Check className="h-3.5 w-3.5 text-emerald-300" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedCode ? 'Copied!' : 'Copy Code'}
              </button>
            </div>
            <pre className="p-4 overflow-x-auto text-xs sm:text-[13px] leading-relaxed font-mono text-[#EEF4FA]">
              <code>{solCode}</code>
            </pre>
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#3C5873] mb-1">Sample Input</p>
              <pre className="text-xs font-mono text-[#263B50] whitespace-pre-wrap">{sample.input || '—'}</pre>
            </div>
            <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#3C5873] mb-1">Sample Output</p>
              <pre className="text-xs font-mono text-[#263B50] whitespace-pre-wrap">{sample.output || '—'}</pre>
            </div>
          </div>

          {selectedSol.common_mistakes?.length > 0 && (
            <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 space-y-1.5">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-800 flex items-center gap-1.5">
                <AlertTriangle className="h-3.5 w-3.5" /> Common Mistakes to Avoid
              </h3>
              <ul className="list-disc pl-5 text-xs sm:text-sm text-amber-900 space-y-1">
                {selectedSol.common_mistakes.map((m, i) => <li key={i}>{m}</li>)}
              </ul>
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Search & Filter Bar */}
      <div className="sl-card p-4 sm:p-5 space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className="md:col-span-2 relative">
            <Search className="h-4 w-4 text-[#62788E] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              className="sl-input pl-9"
              placeholder="Search by question name, topic, or keyword..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <select value={language} onChange={(e) => setLanguage(e.target.value)} className="sl-input text-xs">
            {LANG_OPTIONS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </select>
          <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="sl-input text-xs">
            <option value="All">All Difficulties</option>
            <option value="Beginner">Beginner</option>
            <option value="Intermediate">Intermediate</option>
            <option value="Advanced">Advanced</option>
          </select>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="sl-input text-xs w-auto max-w-xs">
            <option value="All">All Categories (12)</option>
            {categories.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>

          <div className="flex flex-wrap gap-1.5">
            {[
              { id: 'all', label: 'All' },
              { id: 'solved', label: 'Solved' },
              { id: 'unsolved', label: 'Unsolved' },
              { id: 'saved', label: 'Saved' },
              { id: 'bookmarked', label: 'Bookmarked' },
              { id: 'recent', label: 'Recently Viewed' },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setStatusFilter(tab.id)}
                className={`rounded-lg px-2.5 py-1 text-xs font-medium border transition-colors ${
                  statusFilter === tab.id
                    ? 'bg-[#526E88] border-[#526E88] text-white sl-on-accent'
                    : 'bg-[#E8EDF3] border-[#B8C6D6] text-[#3D546B] hover:border-[#526E88]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-800">{error}</div>
      )}

      {loading || loadingSol ? (
        <div className="sl-card p-10 flex items-center justify-center gap-2 text-sm text-[#50667C]">
          <Loader2 className="h-4 w-4 animate-spin text-[#526E88]" />
          Loading solutions...
        </div>
      ) : problems.length === 0 ? (
        <div className="sl-card p-8 text-center text-sm text-[#50667C]">
          No solutions match your current search or filter criteria.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {problems.map((p) => (
            <div key={p.id} className="sl-card p-5 flex flex-col justify-between gap-4 hover:border-[#526E88]">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-[#263B50]">{p.title}</h3>
                    <p className="text-xs text-[#50667C] mt-0.5">{p.category} · {p.difficulty}</p>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      onClick={() => toggleFlag(p, 'is_saved')}
                      title="Save solution"
                      className={`p-1.5 rounded-lg border ${p.is_saved ? 'bg-[#C7D6E5] border-[#526E88] text-[#263B50]' : 'bg-[#E8EDF3] border-[#B8C6D6] text-[#62788E]'}`}
                    >
                      <Save className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => toggleFlag(p, 'is_bookmarked')}
                      title="Bookmark question"
                      className={`p-1.5 rounded-lg border ${p.is_bookmarked ? 'bg-[#C7D6E5] border-[#526E88] text-[#263B50]' : 'bg-[#E8EDF3] border-[#B8C6D6] text-[#62788E]'}`}
                    >
                      {p.is_bookmarked ? <BookmarkCheck className="h-3.5 w-3.5" /> : <Bookmark className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                </div>
                <p className="text-xs text-[#3D546B] line-clamp-2">{p.description}</p>
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#50667C]">
                  <span>Time: <code className="font-mono text-[#263B50]">{p.time_complexity}</code></span>
                  <span>·</span>
                  <span>Space: <code className="font-mono text-[#263B50]">{p.space_complexity}</code></span>
                  {p.is_solved && (
                    <span className="inline-flex items-center gap-1 text-emerald-800 bg-emerald-100 px-2 py-0.5 rounded-full">
                      <CheckCircle2 className="h-3 w-3" /> Solved
                    </span>
                  )}
                  {p.last_viewed_at && (
                    <span className="inline-flex items-center gap-1 text-[#50667C]">
                      <Clock className="h-3 w-3" /> Viewed
                    </span>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => openSolution(p.id)}
                  className="sl-btn-primary text-xs py-2 flex-1"
                >
                  <span className="sl-on-accent">View Full Solution</span>
                </button>
                {onOpenInWorkspace && (
                  <button
                    type="button"
                    onClick={() => onOpenInWorkspace(p.id, activeLang)}
                    className="sl-btn-secondary text-xs py-2 px-3"
                  >
                    <Code2 className="h-3.5 w-3.5" />
                    Code
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
