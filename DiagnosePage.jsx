import React, { useEffect, useState } from 'react';
import {
  BrainCircuit,
  Plus,
  Loader2,
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Sparkles,
} from 'lucide-react';
import { api } from '../api';
import { StatusBadge } from '../components/Badge';
import QuestionCard from '../components/QuestionCard';
import ReportView from '../components/ReportView';
import SubjectIcon from '../components/SubjectIcon';
import CodingWorkspace from '../components/CodingWorkspace';
import SolutionExplorer from '../components/SolutionExplorer';

export default function DiagnosePage({
  preselect,
  onClearPreselect,
  onOpenSubjectModal,
  onOpenTopicInPath,
  subjectRefreshKey,
}) {
  const [diagnoseTab, setDiagnoseTab] = useState(preselect?.tab || 'knowledge');
  const [codingLaunch, setCodingLaunch] = useState({ problemId: null, language: 'python' });
  const [subjects, setSubjects] = useState([]);
  const [selectedSubjectId, setSelectedSubjectId] = useState(null);
  const [topics, setTopics] = useState([]);
  const [selectedSubjectMeta, setSelectedSubjectMeta] = useState(null);
  const [selectedTopicId, setSelectedTopicId] = useState(null); // null = overall diagnostic
  const [targetCount, setTargetCount] = useState(6);
  const [difficultyMode, setDifficultyMode] = useState('Adaptive');

  const [session, setSession] = useState(null);
  const [question, setQuestion] = useState(null);
  const [selectionReason, setSelectionReason] = useState('');
  const [feedback, setFeedback] = useState(null);
  const [pendingNext, setPendingNext] = useState(null);
  const [report, setReport] = useState(null);

  const [loadingSubjects, setLoadingSubjects] = useState(true);
  const [starting, setStarting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const loadSubjects = async () => {
    setLoadingSubjects(true);
    try {
      const data = await api.getSubjects();
      const all = [...(data.enrolled || []), ...(data.built_in || []).filter((b) => !b.enrolled), ...(data.custom || []).filter((c) => !c.enrolled)];
      setSubjects(all);
      if (preselect?.subjectId) {
        setSelectedSubjectId(preselect.subjectId);
      } else if (!selectedSubjectId && all.length) {
        setSelectedSubjectId(all[0].id);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingSubjects(false);
    }
  };

  useEffect(() => {
    loadSubjects();
  }, [subjectRefreshKey]);

  useEffect(() => {
    if (preselect?.tab) {
      setDiagnoseTab(preselect.tab);
      onClearPreselect?.();
    }
  }, [preselect?.tab]);

  useEffect(() => {
    if (!selectedSubjectId) return;
    api
      .getSubjectTopics(selectedSubjectId)
      .then((res) => {
        setTopics(res.topics || []);
        setSelectedSubjectMeta(res.subject);
        if (preselect?.topicId && preselect.subjectId === selectedSubjectId) {
          setSelectedTopicId(preselect.topicId);
          onClearPreselect?.();
        } else {
          setSelectedTopicId(null);
        }
      })
      .catch(() => {});
  }, [selectedSubjectId]);

  const handleStart = async () => {
    if (!selectedSubjectId) return;
    setError('');
    setStarting(true);
    setFeedback(null);
    setReport(null);
    setPendingNext(null);
    try {
      const res = await api.startAssessment({
        subject_id: selectedSubjectId,
        topic_id: selectedTopicId,
        session_type: 'diagnostic',
        difficulty_mode: difficultyMode,
        target_count: targetCount,
      });
      setSession(res.session);
      setQuestion(res.question);
      setSelectionReason(res.selection_reason || '');
    } catch (err) {
      setError(err.message);
    } finally {
      setStarting(false);
    }
  };

  const handleSubmitAnswer = async (payload) => {
    if (!session) return;
    setSubmitting(true);
    setError('');
    try {
      const res = await api.submitAssessmentAnswer(session.id, payload);
      setFeedback(res.feedback);
      setPendingNext(res);
      setSession((prev) => ({ ...prev, ...res.session }));
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleNext = () => {
    if (!pendingNext) return;
    if (pendingNext.session.status === 'completed' || !pendingNext.next_question) {
      setReport(pendingNext.report);
      setQuestion(null);
      setFeedback(null);
      setPendingNext(null);
    } else {
      setQuestion(pendingNext.next_question);
      setSelectionReason(pendingNext.next_selection_reason || '');
      setFeedback(null);
      setPendingNext(null);
    }
  };

  const resetWizard = () => {
    setSession(null);
    setQuestion(null);
    setFeedback(null);
    setPendingNext(null);
    setReport(null);
    setError('');
    if (selectedSubjectId) {
      api.getSubjectTopics(selectedSubjectId).then((res) => setTopics(res.topics || [])).catch(() => {});
    }
  };

  // Report Step
  if (report) {
    return (
      <div className="max-w-5xl mx-auto space-y-6">
        <ReportView
          report={report}
          title={`Diagnostic Report · ${selectedSubjectMeta?.name || ''}`}
          onOpenTopic={(topicId) => onOpenTopicInPath(selectedSubjectId, topicId)}
          onRestart={resetWizard}
        />
      </div>
    );
  }

  // Active Adaptive Assessment Step
  if (session && question) {
    const pct = Math.round(((session.current_count) / Math.max(session.target_count, 1)) * 100);
    return (
      <div className="max-w-4xl mx-auto space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button type="button" onClick={resetWizard} className="sl-btn-ghost text-xs px-2">
            <ArrowLeft className="w-4 h-4" /> Exit Assessment
          </button>
          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span className="inline-flex items-center gap-1.5 text-brand-lavender font-medium">
              <Sparkles className="w-3.5 h-3.5" />
              Adaptive Target: {session.current_difficulty}
            </span>
            <span className="tabular-nums">
              {session.current_count}/{session.target_count} answered
            </span>
          </div>
        </div>

        <div className="h-1.5 rounded-full bg-navy-800 overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-brand-violet to-brand-sky transition-all duration-300"
            style={{ width: `${pct}%` }}
          />
        </div>

        {error && (
          <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 px-4 py-3 text-xs text-rose-200 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" /> {error}
          </div>
        )}

        <QuestionCard
          question={question}
          selectionReason={selectionReason}
          questionIndex={pendingNext ? Math.max(0, session.current_count - 1) : session.current_count}
          totalCount={session.target_count}
          feedback={feedback}
          submitting={submitting}
          onSubmit={handleSubmitAnswer}
          onNext={handleNext}
          isLastQuestion={pendingNext?.session?.status === 'completed'}
          onJumpToTopic={(tid) => onOpenTopicInPath(question.subject_id, tid)}
        />
      </div>
    );
  }

  // Configuration Wizard (Steps 1 & 2)
  const canStart = selectedSubjectMeta?.status === 'Knowledge Ready' && topics.length > 0;

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 text-brand-lavender text-xs font-semibold uppercase tracking-wider">
            <BrainCircuit className="w-4 h-4" /> Adaptive Knowledge Diagnosis
          </div>
          <h1 className="text-2xl font-bold text-white">Diagnose My Knowledge</h1>
          <p className="text-sm text-slate-400">
            Questions dynamically adapt to your accuracy, mastery gaps, and response time.
          </p>
        </div>
        {diagnoseTab === 'knowledge' && (
          <button
            type="button"
            onClick={() => onOpenSubjectModal('other')}
            className="sl-btn-secondary text-xs"
          >
            <Plus className="w-4 h-4" /> Add Custom Subject (Other)
          </button>
        )}
      </div>

      {/* Mode Switcher: Knowledge Diagnostic | Coding Assessment | Solution Explorer */}
      <div className="inline-flex flex-wrap gap-1.5 p-1 rounded-xl bg-[#D6E0EA] border border-[#B8C6D6]">
        {[
          { id: 'knowledge', label: 'Knowledge Diagnostic' },
          { id: 'coding', label: 'Coding Assessment' },
          { id: 'solutions', label: 'Solution Explorer' },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setDiagnoseTab(t.id)}
            className={`px-4 py-2 rounded-lg text-xs font-semibold transition-all ${
              diagnoseTab === t.id
                ? 'bg-[#526E88] text-white sl-on-accent shadow-sm'
                : 'text-[#3D546B] hover:text-[#263B50]'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {diagnoseTab === 'coding' && (
        <CodingWorkspace
          initialProblemId={codingLaunch.problemId}
          initialLanguage={codingLaunch.language}
        />
      )}

      {diagnoseTab === 'solutions' && (
        <SolutionExplorer
          onOpenInWorkspace={(problemId, lang) => {
            setCodingLaunch({ problemId, language: lang });
            setDiagnoseTab('coding');
          }}
        />
      )}

      {diagnoseTab === 'knowledge' && (
        <>

      {error && (
        <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 px-4 py-3 text-xs text-rose-200 flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Step 1: Select Subject */}
      <div className="sl-card p-6 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-white">Step 1: Select a Subject</h2>
          <button
            type="button"
            onClick={() => onOpenSubjectModal('browse')}
            className="text-xs text-brand-lavender hover:text-white"
          >
            Manage Subjects
          </button>
        </div>

        {loadingSubjects ? (
          <div className="py-6 flex items-center gap-2 text-sm text-slate-400">
            <Loader2 className="w-4 h-4 animate-spin" /> Loading subjects...
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
            {subjects.map((s) => {
              const active = s.id === selectedSubjectId;
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => { setSelectedSubjectId(s.id); setError(''); }}
                  className={`text-left p-3.5 rounded-xl border transition-all space-y-2.5 ${
                    active
                      ? 'bg-[#C7D6E5] border-[#526E88] text-[#263B50] shadow-glow'
                      : 'bg-[#E8EDF3] border-[#B8C6D6] hover:border-[#526E88]/70 text-[#263B50]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="h-9 w-9 rounded-xl bg-[#F3F6FA] border border-[#C2CFDC] flex items-center justify-center shrink-0">
                      <SubjectIcon name={s.name} slug={s.slug} className="w-5 h-5" />
                    </div>
                    {active && <CheckCircle2 className="w-4 h-4 text-[#526E88] shrink-0 mt-0.5" />}
                  </div>
                  <div className="space-y-1">
                    <span className="font-semibold text-sm block truncate text-[#263B50]">{s.name}</span>
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="text-[11px] text-[#50667C]">{s.topic_count} topics</span>
                      {s.is_custom && (
                        <span className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${
                          s.status === 'Knowledge Ready'
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}>
                          Custom
                        </span>
                      )}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Warning if custom subject lacks verified material */}
      {selectedSubjectMeta && selectedSubjectMeta.status !== 'Knowledge Ready' && (
        <div className="sl-card p-5 border-amber-500/35 bg-amber-500/10 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <StatusBadge status={selectedSubjectMeta.status} />
              <span className="text-sm font-semibold text-white">{selectedSubjectMeta.name}</span>
            </div>
            <p className="text-xs text-amber-100/90 max-w-2xl">
              {selectedSubjectMeta.status_message || 'Additional verified study materials are required before generating diagnostic questions.'}
            </p>
          </div>
          <button
            type="button"
            onClick={() => onOpenSubjectModal('other', selectedSubjectMeta.id)}
            className="sl-btn-primary text-xs whitespace-nowrap"
          >
            Upload Study Materials
          </button>
        </div>
      )}

      {/* Step 2: Select Topic or Overall */}
      <div className="sl-card p-6 space-y-4">
        <h2 className="text-sm font-semibold text-white">Step 2: Choose Scope &amp; Assessment Settings</h2>

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
          <button
            type="button"
            onClick={() => setSelectedTopicId(null)}
            className={`text-left p-3.5 rounded-xl border transition-all ${
              selectedTopicId === null
                ? 'bg-brand-purple/15 border-brand-purple text-white'
                : 'bg-navy-900/70 border-slate-800 hover:border-slate-600 text-slate-300'
            }`}
          >
            <p className="text-sm font-medium">Overall Diagnostic</p>
            <p className="text-[11px] text-slate-400 mt-0.5">Evaluates across all topics &amp; finds hidden gaps</p>
          </button>

          {topics.map((t) => {
            const active = selectedTopicId === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setSelectedTopicId(t.id)}
                className={`text-left p-3.5 rounded-xl border transition-all ${
                  active
                    ? 'bg-brand-purple/15 border-brand-purple text-white'
                    : 'bg-navy-900/70 border-slate-800 hover:border-slate-600 text-slate-300'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium truncate">{t.name}</span>
                  {t.mastery_score !== null && (
                    <span className={`text-[11px] font-semibold tabular-nums ${
                      t.mastery_score >= 75 ? 'text-emerald-300' : t.mastery_score < 55 ? 'text-rose-300' : 'text-amber-300'
                    }`}>
                      {Math.round(t.mastery_score)}%
                    </span>
                  )}
                </div>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  {t.question_count} question(s) {t.is_gap_flagged ? '· Gap flagged' : ''}
                </p>
              </button>
            );
          })}
        </div>

        <div className="grid sm:grid-cols-2 gap-4 pt-3 border-t border-slate-800/80">
          <div>
            <label className="sl-label">Number of Diagnostic Questions</label>
            <select
              className="sl-input"
              value={targetCount}
              onChange={(e) => setTargetCount(Number(e.target.value))}
            >
              <option value={4}>Quick Check (4 questions)</option>
              <option value={6}>Standard Diagnostic (6 questions)</option>
              <option value={8}>Deep Assessment (8 questions)</option>
              <option value={10}>Comprehensive (10 questions)</option>
            </select>
          </div>
          <div>
            <label className="sl-label">Initial Difficulty Mode</label>
            <select
              className="sl-input"
              value={difficultyMode}
              onChange={(e) => setDifficultyMode(e.target.value)}
            >
              <option value="Adaptive">Adaptive (Recommended)</option>
              <option value="Beginner">Foundational Start</option>
              <option value="Intermediate">Intermediate Start</option>
              <option value="Advanced">Challenging Start</option>
            </select>
          </div>
        </div>

        <div className="pt-2 flex justify-end">
          <button
            type="button"
            disabled={!canStart || starting}
            onClick={handleStart}
            className="sl-btn-primary px-7"
          >
            {starting ? <Loader2 className="w-4 h-4 animate-spin" /> : <BrainCircuit className="w-4 h-4" />}
            Start Adaptive Diagnostic
          </button>
        </div>
      </div>
        </>
      )}
    </div>
  );
}
