import React, { useEffect, useState } from 'react';
import {
  Play,
  Send,
  RotateCcw,
  Trash2,
  Lightbulb,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Sparkles,
  Loader2,
  Calculator,
  BookOpen,
  Terminal,
  Bookmark,
  BookmarkCheck,
  Code2,
  Eye,
} from 'lucide-react';
import { api } from '../api';
import CodeEditorBox from './CodeEditorBox';
import ChatMarkdown from './ChatMarkdown';

const STATUS_BADGE = {
  Accepted: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  'Ran Successfully': 'bg-emerald-100 text-emerald-800 border-emerald-200',
  'Syntax Error': 'bg-rose-100 text-rose-800 border-rose-200',
  'Compilation Error': 'bg-rose-100 text-rose-800 border-rose-200',
  'Runtime Error': 'bg-rose-100 text-rose-800 border-rose-200',
  'Time Limit Exceeded': 'bg-amber-100 text-amber-800 border-amber-200',
  'Incorrect Output': 'bg-amber-100 text-amber-800 border-amber-200',
  'Logical Error': 'bg-amber-100 text-amber-800 border-amber-200',
  'Compiler Unavailable': 'bg-blue-100 text-blue-900 border-blue-200',
};

export default function CodingWorkspace({ initialProblemId = null, initialLanguage = 'python' }) {
  const [problems, setProblems] = useState([]);
  const [categories, setCategories] = useState([]);
  const [runtimes, setRuntimes] = useState({});
  const [adaptiveRec, setAdaptiveRec] = useState(null);
  const [selectedCat, setSelectedCat] = useState('All');
  const [selectedDiff, setSelectedDiff] = useState('All');

  const [activeProblem, setActiveProblem] = useState(null);
  const [language, setLanguage] = useState(initialLanguage || 'python');
  const [code, setCode] = useState('');
  const [customStdin, setCustomStdin] = useState('');
  const [useCustomStdin, setUseCustomStdin] = useState(false);

  const [running, setRunning] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [resultTab, setResultTab] = useState('console'); // console | tests | errors | review | math | tutor

  const [showHintIdx, setShowHintIdx] = useState(0);
  const [revealedSolution, setRevealedSolution] = useState(null);
  const [loadingSol, setLoadingSol] = useState(false);

  // Math verifier state
  const [mathExpr, setMathExpr] = useState('');
  const [mathStudentVal, setMathStudentVal] = useState('');
  const [mathPrecision, setMathPrecision] = useState(2);
  const [mathResult, setMathResult] = useState(null);
  const [verifyingMath, setVerifyingMath] = useState(false);

  // AI Coding Tutor state
  const [tutorQ, setTutorQ] = useState('');
  const [tutorBusy, setTutorBusy] = useState(false);
  const [tutorMsgs, setTutorMsgs] = useState([]);
  const [tutorError, setTutorError] = useState('');

  const [loadingList, setLoadingList] = useState(true);
  const [error, setError] = useState('');

  const loadProblems = async () => {
    setLoadingList(true);
    try {
      const res = await api.listCodingProblems({
        category: selectedCat,
        difficulty: selectedDiff,
      });
      setProblems(res.problems || []);
      setCategories(res.categories || []);
      setRuntimes(res.runtimes || {});
      setAdaptiveRec(res.adaptive_recommendation || null);

      const targetId = initialProblemId || activeProblem?.id || res.problems?.[0]?.id;
      if (targetId && (!activeProblem || (initialProblemId && activeProblem.id !== initialProblemId))) {
        await selectProblem(targetId, initialLanguage || language);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingList(false);
    }
  };

  useEffect(() => {
    loadProblems();
  }, [selectedCat, selectedDiff]);

  const selectProblem = async (problemId, langOverride = null) => {
    setError('');
    setResult(null);
    setRevealedSolution(null);
    setShowHintIdx(0);
    setTutorMsgs([]);
    setTutorError('');
    try {
      const res = await api.getCodingProblem(problemId);
      const p = res.problem;
      setActiveProblem(p);
      const nextLang = langOverride || language;
      setLanguage(nextLang);
      setCode(p.starter_code?.[nextLang] || p.starter_code?.python || '');
      setCustomStdin(p.examples?.[0]?.input || '');
      setMathExpr(p.math_spec?.sample_expression || '');
      setMathPrecision(p.math_spec?.precision ?? 2);
      setMathResult(null);
      setMathStudentVal('');
    } catch (err) {
      setError(err.message);
    }
  };

  const handleLanguageChange = (nextLang) => {
    setLanguage(nextLang);
    setResult(null);
    if (activeProblem) {
      setCode(activeProblem.starter_code?.[nextLang] || '');
    }
  };

  const handleExecute = async (mode) => {
    if (!activeProblem) return;
    setError('');
    if (mode === 'run') setRunning(true);
    else setSubmitting(true);

    try {
      const res = await api.executeCoding({
        problem_id: activeProblem.id,
        language,
        code,
        mode,
        custom_stdin: mode === 'run' && useCustomStdin ? customStdin : null,
      });
      setResult(res);
      if (res.errors?.length) {
        setResultTab('errors');
      } else if (mode === 'submit' && res.test_results?.length) {
        setResultTab('tests');
      } else {
        setResultTab('console');
      }
      if (res.is_solved) {
        setActiveProblem((prev) => ({ ...prev, is_solved: true }));
        setProblems((prev) => prev.map((it) => (it.id === activeProblem.id ? { ...it, is_solved: true } : it)));
      }
      if (res.math_verification?.ok) {
        setMathResult(res.math_verification);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
      setSubmitting(false);
    }
  };

  const handleRevealSolution = async () => {
    if (!activeProblem) return;
    setLoadingSol(true);
    try {
      const res = await api.getCodingSolution(activeProblem.id);
      setRevealedSolution(res.solution);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingSol(false);
    }
  };

  const handleVerifyMath = async (e) => {
    e?.preventDefault();
    if (!mathExpr.trim()) return;
    setVerifyingMath(true);
    try {
      const res = await api.verifyCodingMath({
        expression: mathExpr.trim(),
        student_result: mathStudentVal.trim() === '' ? null : mathStudentVal.trim(),
        precision: Number(mathPrecision),
        formula: activeProblem?.math_spec?.formula || '',
      });
      setMathResult(res);
    } catch (err) {
      setMathResult({ ok: false, error: err.message });
    } finally {
      setVerifyingMath(false);
    }
  };

  const handleAskTutor = async (promptOverride = null) => {
    const q = (promptOverride !== null ? promptOverride : tutorQ).trim();
    if (!q || !activeProblem || tutorBusy) return;
    setTutorError('');
    setTutorBusy(true);
    setResultTab('tutor');
    setTutorQ('');
    setTutorMsgs((prev) => [...prev, { role: 'user', content: q }]);

    const errSummary = result
      ? `Status: ${result.execution_status}\n${(result.errors || []).map((e) => `${e.error_type} (${e.location}): ${e.error_message}`).join('\n')}\nStderr: ${result.stderr || ''}`
      : '';

    try {
      const res = await api.askCodingTutor({
        question: q,
        problem_title: activeProblem.title,
        problem_description: activeProblem.description,
        language,
        code,
        error_summary: errSummary,
      });
      setTutorMsgs((prev) => [
        ...prev,
        { role: 'assistant', content: res.reply, meta: `${res.provider} · ${res.model}` },
      ]);
    } catch (err) {
      setTutorError(err.message);
    } finally {
      setTutorBusy(false);
    }
  };

  const toggleBookmark = async () => {
    if (!activeProblem) return;
    const next = !activeProblem.is_bookmarked;
    await api.toggleCodingBookmark(activeProblem.id, { is_bookmarked: next });
    setActiveProblem((prev) => ({ ...prev, is_bookmarked: next }));
    setProblems((prev) => prev.map((it) => (it.id === activeProblem.id ? { ...it, is_bookmarked: next } : it)));
  };

  const activeRt = runtimes[language];
  const firstErrorLine = result?.errors?.[0]?.line_number || null;

  return (
    <div className="space-y-5">
      {/* Adaptive recommendation strip */}
      {adaptiveRec && (
        <div className="sl-card px-4 py-3 flex flex-wrap items-center justify-between gap-3 border-[#9FB3C7]">
          <div className="flex items-center gap-2.5 text-xs text-[#263B50]">
            <Sparkles className="h-4 w-4 text-[#526E88] shrink-0" />
            <span>
              <strong>Adaptive Coding Level: {adaptiveRec.level}</strong> — {adaptiveRec.reason}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <select value={selectedCat} onChange={(e) => setSelectedCat(e.target.value)} className="sl-input text-xs py-1.5 w-auto">
              <option value="All">All 12 Categories</option>
              {categories.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <select value={selectedDiff} onChange={(e) => setSelectedDiff(e.target.value)} className="sl-input text-xs py-1.5 w-auto">
              <option value="All">All Levels</option>
              <option value="Beginner">Beginner</option>
              <option value="Intermediate">Intermediate</option>
              <option value="Advanced">Advanced</option>
            </select>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-800 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Problem Selector Column */}
        <aside className="xl:col-span-3 sl-card p-3 space-y-2 max-h-[680px] overflow-y-auto">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#50667C] px-2 pt-1">
            Coding Problems ({problems.length})
          </p>
          {loadingList ? (
            <div className="p-6 flex items-center justify-center gap-2 text-xs text-[#50667C]">
              <Loader2 className="h-4 w-4 animate-spin text-[#526E88]" /> Loading...
            </div>
          ) : (
            problems.map((p) => {
              const active = activeProblem?.id === p.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => selectProblem(p.id)}
                  className={`w-full text-left rounded-xl border p-3 transition-all ${
                    active
                      ? 'bg-[#C7D6E5] border-[#526E88] text-[#263B50]'
                      : 'bg-[#E8EDF3] border-[#B8C6D6] hover:border-[#526E88]/60 text-[#263B50]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-1.5">
                    <span className="text-xs font-semibold leading-snug">{p.title}</span>
                    {p.is_solved && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700 shrink-0 mt-0.5" />}
                  </div>
                  <div className="flex items-center justify-between gap-2 mt-1.5 text-[10px] text-[#50667C]">
                    <span className="truncate">{p.category}</span>
                    <span className="font-medium shrink-0">{p.difficulty}</span>
                  </div>
                </button>
              );
            })
          )}
        </aside>

        {/* Main Workspace */}
        <div className="xl:col-span-9 space-y-4">
          {!activeProblem ? (
            <div className="sl-card p-10 text-center text-sm text-[#50667C]">
              Select a coding problem from the left to begin.
            </div>
          ) : (
            <>
              {/* Problem Description Card */}
              <div className="sl-card p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#E8EDF3] border border-[#B8C6D6] text-[#3C5873]">
                        {activeProblem.category}
                      </span>
                      <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#E8EDF3] border border-[#B8C6D6] text-[#263B50]">
                        {activeProblem.difficulty}
                      </span>
                      {activeProblem.is_solved && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-200">
                          <CheckCircle2 className="h-3 w-3" /> Solved
                        </span>
                      )}
                    </div>
                    <h2 className="text-lg font-bold text-[#263B50]">{activeProblem.title}</h2>
                  </div>

                  <button
                    type="button"
                    onClick={toggleBookmark}
                    className="sl-btn-secondary text-xs py-1.5 px-3"
                  >
                    {activeProblem.is_bookmarked ? <BookmarkCheck className="h-3.5 w-3.5" /> : <Bookmark className="h-3.5 w-3.5" />}
                    {activeProblem.is_bookmarked ? 'Bookmarked' : 'Bookmark'}
                  </button>
                </div>

                <p className="text-sm text-[#263B50] leading-relaxed whitespace-pre-line">
                  {activeProblem.description}
                </p>

                {/* Examples & Constraints */}
                <div className="grid md:grid-cols-2 gap-3">
                  {(activeProblem.examples || []).map((ex, i) => (
                    <div key={i} className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3 text-xs space-y-1">
                      <p className="font-semibold text-[#3C5873]">Example {i + 1}</p>
                      <p className="font-mono text-[#263B50]"><strong>Input:</strong> {ex.input.replace(/\n/g, ' | ')}</p>
                      <p className="font-mono text-[#263B50] whitespace-pre-line"><strong>Output:</strong> {ex.output}</p>
                      {ex.explanation && <p className="text-[#50667C]">{ex.explanation}</p>}
                    </div>
                  ))}
                </div>

                {activeProblem.constraints?.length > 0 && (
                  <div className="text-xs text-[#50667C] flex flex-wrap gap-x-4 gap-y-1">
                    <span className="font-semibold text-[#263B50]">Constraints:</span>
                    {activeProblem.constraints.map((c, i) => <code key={i} className="font-mono">{c}</code>)}
                  </div>
                )}

                {/* Progressive Hints (never spoils full solution automatically) */}
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  {activeProblem.hints?.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setShowHintIdx((h) => Math.min(activeProblem.hints.length, h + 1))}
                      className="sl-btn-secondary text-xs py-1.5 px-3"
                    >
                      <Lightbulb className="h-3.5 w-3.5 text-amber-700" />
                      {showHintIdx === 0 ? 'Show Hint' : showHintIdx < activeProblem.hints.length ? 'Next Hint' : 'Hints Shown'}
                    </button>
                  )}

                  <button
                    type="button"
                    disabled={loadingSol}
                    onClick={handleRevealSolution}
                    className="sl-btn-secondary text-xs py-1.5 px-3"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    {loadingSol ? 'Loading...' : 'Reveal Solution'}
                  </button>

                  <button
                    type="button"
                    onClick={() => handleAskTutor('Give me a beginner-friendly hint for my current code without revealing the full answer.')}
                    className="sl-btn-secondary text-xs py-1.5 px-3"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-[#526E88]" />
                    Ask AI Tutor for Hint
                  </button>
                </div>

                {showHintIdx > 0 && (
                  <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 space-y-1 text-xs text-amber-900">
                    {activeProblem.hints.slice(0, showHintIdx).map((h, i) => (
                      <p key={i}><strong>Hint {i + 1}:</strong> {h}</p>
                    ))}
                  </div>
                )}

                {revealedSolution && (
                  <div className="rounded-xl bg-[#E8EDF3] border border-[#526E88]/40 p-4 space-y-2 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[#263B50]">Complete Solution ({language})</span>
                      <button type="button" onClick={() => setRevealedSolution(null)} className="text-[#50667C] hover:text-[#263B50]">Hide</button>
                    </div>
                    <p className="text-[#3D546B]">{revealedSolution.approach}</p>
                    <pre className="rounded-xl bg-[#1C2A39] text-[#EEF4FA] p-3 font-mono overflow-x-auto">
                      <code>{revealedSolution.solution_code?.[language] || revealedSolution.solution_code?.python}</code>
                    </pre>
                  </div>
                )}
              </div>

              {/* Editor & Action Bar */}
              <div className="sl-card p-5 space-y-3.5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <select
                      value={language}
                      onChange={(e) => handleLanguageChange(e.target.value)}
                      className="sl-input text-xs py-1.5 w-auto font-medium"
                      aria-label="Select programming language"
                    >
                      <option value="python">Python</option>
                      <option value="java">Java</option>
                      <option value="c">C</option>
                      <option value="cpp">C++</option>
                      <option value="javascript">JavaScript</option>
                    </select>
                    {activeRt && (
                      <span
                        className={`text-[11px] font-medium px-2.5 py-0.5 rounded-full border ${
                          activeRt.available
                            ? 'bg-emerald-100 text-emerald-800 border-emerald-200'
                            : 'bg-amber-100 text-amber-800 border-amber-200'
                        }`}
                        title={activeRt.detail}
                      >
                        {activeRt.label}
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => { setCode(''); setResult(null); }}
                      className="sl-btn-secondary text-xs py-1.5 px-2.5"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Clear
                    </button>
                    <button
                      type="button"
                      onClick={() => { setCode(activeProblem.starter_code?.[language] || ''); setResult(null); }}
                      className="sl-btn-secondary text-xs py-1.5 px-2.5"
                    >
                      <RotateCcw className="h-3.5 w-3.5" /> Reset
                    </button>
                    <button
                      type="button"
                      disabled={running || submitting}
                      onClick={() => handleExecute('run')}
                      className="sl-btn-secondary text-xs py-1.5 px-3"
                    >
                      {running ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
                      Run Code
                    </button>
                    <button
                      type="button"
                      disabled={running || submitting}
                      onClick={() => handleExecute('submit')}
                      className="sl-btn-primary text-xs py-1.5 px-3.5"
                    >
                      {submitting ? <Loader2 className="h-3.5 w-3.5 animate-spin sl-on-accent" /> : <Send className="h-3.5 w-3.5 sl-on-accent" />}
                      <span className="sl-on-accent">Submit Solution</span>
                    </button>
                  </div>
                </div>

                <CodeEditorBox
                  value={code}
                  onChange={setCode}
                  language={language}
                  errorLine={firstErrorLine}
                />

                {/* Optional custom stdin */}
                <div className="flex flex-col sm:flex-row sm:items-center gap-2 text-xs">
                  <label className="inline-flex items-center gap-2 text-[#3D546B] shrink-0 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={useCustomStdin}
                      onChange={(e) => setUseCustomStdin(e.target.checked)}
                    />
                    Custom Input (stdin) for Run Code
                  </label>
                  {useCustomStdin && (
                    <input
                      className="sl-input text-xs font-mono py-1.5"
                      value={customStdin}
                      onChange={(e) => setCustomStdin(e.target.value)}
                      placeholder="Enter custom input..."
                    />
                  )}
                </div>
              </div>

              {/* Execution Results / Analysis Tabs */}
              <div className="sl-card overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 bg-[#C9D5E2] border-b border-[#B8C6D6]">
                  <div className="flex flex-wrap gap-1.5">
                    {[
                      { id: 'console', label: 'Output Console', icon: Terminal },
                      { id: 'tests', label: 'Test Cases', icon: CheckCircle2 },
                      { id: 'errors', label: `Error Analysis${result?.errors?.length ? ` (${result.errors.length})` : ''}`, icon: AlertTriangle },
                      { id: 'review', label: 'Code Review', icon: BookOpen },
                      { id: 'math', label: 'Math Check', icon: Calculator },
                      { id: 'tutor', label: 'AI Tutor', icon: Sparkles },
                    ].map(({ id, label, icon: Icon }) => (
                      <button
                        key={id}
                        type="button"
                        onClick={() => setResultTab(id)}
                        className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors ${
                          resultTab === id
                            ? 'bg-[#526E88] text-white sl-on-accent'
                            : 'text-[#263B50] hover:bg-[#DCE5EE]'
                        }`}
                      >
                        <Icon className="h-3.5 w-3.5" />
                        {label}
                      </button>
                    ))}
                  </div>

                  {result && (
                    <div className="flex items-center gap-2 text-xs">
                      <span className={`px-2.5 py-0.5 rounded-full border font-medium ${STATUS_BADGE[result.execution_status] || 'bg-[#E8EDF3] text-[#263B50] border-[#B8C6D6]'}`}>
                        {result.execution_status}
                      </span>
                      <span className="text-[#50667C] tabular-nums">{result.execution_time_ms} ms</span>
                    </div>
                  )}
                </div>

                <div className="p-4 sm:p-5 text-xs sm:text-sm min-h-[150px]">
                  {resultTab === 'console' && (
                    !result ? (
                      <p className="text-[#50667C]">Click <strong>Run Code</strong> or <strong>Submit Solution</strong> to see real execution output.</p>
                    ) : (
                      <div className="space-y-3">
                        {result.stdout && (
                          <div>
                            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#3C5873] mb-1">Standard Output</p>
                            <pre className="rounded-xl bg-[#1C2A39] text-[#EEF4FA] p-3 font-mono text-xs overflow-x-auto whitespace-pre-wrap">{result.stdout}</pre>
                          </div>
                        )}
                        {result.stderr && (
                          <div>
                            <p className="text-[11px] font-semibold uppercase tracking-wider text-rose-800 mb-1">Diagnostic / Stderr</p>
                            <pre className="rounded-xl bg-rose-50 border border-rose-200 text-rose-900 p-3 font-mono text-xs overflow-x-auto whitespace-pre-wrap">{result.stderr}</pre>
                          </div>
                        )}
                        {!result.stdout && !result.stderr && (
                          <p className="text-[#50667C]">Program produced no output.</p>
                        )}
                      </div>
                    )
                  )}

                  {resultTab === 'tests' && (
                    !result?.test_results?.length ? (
                      <p className="text-[#50667C]">No test case results yet. Click <strong>Submit Solution</strong> to evaluate all sample &amp; hidden test cases.</p>
                    ) : (
                      <div className="space-y-2.5">
                        <p className="text-xs font-semibold text-[#263B50]">
                          Passed {result.passed_count} / {result.total_count} test cases
                        </p>
                        {result.test_results.map((tc) => (
                          <div key={tc.index} className={`rounded-xl border p-3 text-xs space-y-1 ${tc.passed ? 'bg-emerald-50 border-emerald-200' : 'bg-rose-50 border-rose-200'}`}>
                            <div className="flex items-center justify-between font-semibold">
                              <span className={tc.passed ? 'text-emerald-800 flex items-center gap-1' : 'text-rose-800 flex items-center gap-1'}>
                                {tc.passed ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
                                Test Case {tc.index} {tc.is_sample ? '(Sample)' : '(Hidden)'}
                              </span>
                              <span className="text-[#50667C] tabular-nums">{tc.time_ms} ms</span>
                            </div>
                            {tc.is_sample && (
                              <div className="grid sm:grid-cols-3 gap-2 font-mono text-[11px] text-[#263B50] pt-1">
                                <div><strong>In:</strong> {tc.input.replace(/\n/g, ' | ')}</div>
                                <div><strong>Expected:</strong> {tc.expected.replace(/\n/g, ' | ')}</div>
                                <div><strong>Actual:</strong> {String(tc.actual).replace(/\n/g, ' | ')}</div>
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    )
                  )}

                  {resultTab === 'errors' && (
                    !result?.errors?.length ? (
                      <p className="text-emerald-800 font-medium">
                        {result ? 'No syntax, compilation, or runtime errors detected.' : 'Run your code to trigger intelligent line-by-line error detection.'}
                      </p>
                    ) : (
                      <div className="space-y-3">
                        {result.errors.map((err, i) => (
                          <div key={i} className="rounded-xl bg-rose-50 border border-rose-200 p-4 space-y-2 text-xs text-[#263B50]">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="px-2 py-0.5 rounded-full bg-rose-200/70 text-rose-900 font-semibold">
                                {err.error_type}
                              </span>
                              <span className="font-mono font-semibold text-rose-900">{err.location}</span>
                            </div>
                            <p><strong>Error:</strong> {err.error_message}</p>
                            {err.why_occurred && <p><strong>Why it occurred:</strong> {err.why_occurred}</p>}
                            {err.explanation && <p><strong>How to fix:</strong> {err.explanation}</p>}
                            {err.corrected_code && (
                              <div>
                                <p className="font-semibold text-emerald-900 mb-1">Corrected Code Suggestion:</p>
                                <pre className="rounded-lg bg-[#1C2A39] text-[#EEF4FA] p-2.5 font-mono overflow-x-auto">{err.corrected_code}</pre>
                              </div>
                            )}
                          </div>
                        ))}
                        <button
                          type="button"
                          onClick={() => handleAskTutor('Why is my code getting this error and how can I fix it step by step?')}
                          className="sl-btn-secondary text-xs py-1.5 px-3"
                        >
                          <Sparkles className="h-3.5 w-3.5 text-[#526E88]" />
                          Explain This Error with AI Tutor
                        </button>
                      </div>
                    )
                  )}

                  {resultTab === 'review' && (
                    !result?.review ? (
                      <p className="text-[#50667C]">Submit your solution to receive an 8-point intelligent code review.</p>
                    ) : (
                      <div className="space-y-3 text-xs">
                        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3"><strong>Syntax:</strong> {result.review.syntax_correct ? 'Valid' : 'Needs Fix'}</div>
                          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3"><strong>Logic:</strong> {result.review.logic_correct ? 'Correct' : 'Review Needed'}</div>
                          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3"><strong>Edge Cases:</strong> {result.review.handles_edge_cases ? 'Passed' : 'Check Bounds'}</div>
                          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3"><strong>Tests:</strong> {result.review.test_cases_summary}</div>
                          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3"><strong>Time:</strong> <code className="font-mono">{result.review.time_complexity}</code></div>
                          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3"><strong>Space:</strong> <code className="font-mono">{result.review.space_complexity}</code></div>
                          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3 sm:col-span-2"><strong>Readability:</strong> {result.review.readability}</div>
                        </div>
                        {result.review.suggestions?.length > 0 && (
                          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3 space-y-1">
                            <p className="font-semibold text-[#3C5873]">Review Feedback:</p>
                            {result.review.suggestions.map((s, i) => <p key={i}>• {s}</p>)}
                          </div>
                        )}
                      </div>
                    )
                  )}

                  {resultTab === 'math' && (
                    <div className="space-y-4">
                      <form onSubmit={handleVerifyMath} className="grid sm:grid-cols-12 gap-2.5 items-end">
                        <div className="sm:col-span-6">
                          <label className="sl-label">Expression / Formula to Verify</label>
                          <input
                            className="sl-input text-xs font-mono"
                            placeholder="e.g., 1000 * (1 - 10/100) * (1 + 18/100)"
                            value={mathExpr}
                            onChange={(e) => setMathExpr(e.target.value)}
                          />
                        </div>
                        <div className="sm:col-span-3">
                          <label className="sl-label">Your Answer (optional)</label>
                          <input
                            className="sl-input text-xs font-mono"
                            placeholder="e.g., 1062"
                            value={mathStudentVal}
                            onChange={(e) => setMathStudentVal(e.target.value)}
                          />
                        </div>
                        <div className="sm:col-span-1">
                          <label className="sl-label">Dec</label>
                          <input
                            type="number"
                            min={0}
                            max={6}
                            className="sl-input text-xs text-center"
                            value={mathPrecision}
                            onChange={(e) => setMathPrecision(e.target.value)}
                          />
                        </div>
                        <button type="submit" disabled={verifyingMath} className="sl-btn-primary text-xs py-2.5 sm:col-span-2">
                          <span className="sl-on-accent">{verifyingMath ? '...' : 'Verify'}</span>
                        </button>
                      </form>

                      {mathResult && (
                        mathResult.ok ? (
                          <div className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-4 space-y-2 text-xs text-[#263B50]">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold">Verified Result: <code className="text-sm text-[#3C5873]">{mathResult.rounded_value}</code></span>
                              {mathResult.is_correct !== undefined && (
                                <span className={`px-2 py-0.5 rounded-full font-medium ${mathResult.is_correct ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'}`}>
                                  {mathResult.is_correct ? 'Calculation Correct' : 'Mismatch Detected'}
                                </span>
                              )}
                            </div>
                            {mathResult.feedback && <p>{mathResult.feedback}</p>}
                            {mathResult.rounding_note && <p className="text-[#50667C]">{mathResult.rounding_note}</p>}
                            <div>
                              <p className="font-semibold text-[#3C5873] mb-1">Step-by-step Verification:</p>
                              <ol className="list-decimal pl-5 space-y-0.5 font-mono text-[11px]">
                                {(mathResult.steps || []).map((st, idx) => <li key={idx}>{st}</li>)}
                              </ol>
                            </div>
                          </div>
                        ) : (
                          <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-800">
                            {mathResult.error}
                          </div>
                        )
                      )}
                    </div>
                  )}

                  {resultTab === 'tutor' && (
                    <div className="space-y-3">
                      <div className="flex flex-wrap gap-1.5">
                        {[
                          'Why is my code not working?',
                          'Give me a hint without revealing the answer.',
                          'Find any logical error in my code.',
                          'Can you optimise my solution?',
                          'Explain this algorithm step by step.',
                        ].map((q) => (
                          <button
                            key={q}
                            type="button"
                            disabled={tutorBusy}
                            onClick={() => handleAskTutor(q)}
                            className="rounded-lg bg-[#E8EDF3] border border-[#B8C6D6] hover:border-[#526E88] px-2.5 py-1 text-[11px] text-[#263B50]"
                          >
                            {q}
                          </button>
                        ))}
                      </div>

                      {tutorMsgs.length > 0 && (
                        <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
                          {tutorMsgs.map((m, i) => (
                            <div key={i} className={`rounded-xl p-3 text-xs ${m.role === 'user' ? 'bg-[#C7D6E5] text-[#263B50]' : 'bg-[#E8EDF3] border border-[#B8C6D6]'}`}>
                              {m.role === 'user' ? (
                                <p className="font-medium">You: {m.content}</p>
                              ) : (
                                <>
                                  <ChatMarkdown content={m.content} />
                                  {m.meta && <p className="text-[10px] text-[#62788E] mt-2">{m.meta}</p>}
                                </>
                              )}
                            </div>
                          ))}
                        </div>
                      )}

                      {tutorBusy && (
                        <div className="flex items-center gap-2 text-xs text-[#50667C]">
                          <Loader2 className="h-3.5 w-3.5 animate-spin text-[#526E88]" />
                          Asking AI Coding Tutor (using your connected AI provider)...
                        </div>
                      )}
                      {tutorError && (
                        <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-800">{tutorError}</div>
                      )}

                      <div className="flex gap-2">
                        <input
                          className="sl-input text-xs flex-1"
                          placeholder="Ask about your code, error, math, or complexity..."
                          value={tutorQ}
                          onChange={(e) => setTutorQ(e.target.value)}
                          onKeyDown={(e) => { if (e.key === 'Enter') handleAskTutor(); }}
                        />
                        <button
                          type="button"
                          disabled={tutorBusy || !tutorQ.trim()}
                          onClick={() => handleAskTutor()}
                          className="sl-btn-primary text-xs py-2 px-4 shrink-0"
                        >
                          <Code2 className="h-3.5 w-3.5 sl-on-accent" />
                          <span className="sl-on-accent">Ask</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
