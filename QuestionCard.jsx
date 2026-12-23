import React, { useState, useEffect, useRef } from 'react';
import {
  Sparkles,
  Lightbulb,
  Clock,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Code2,
} from 'lucide-react';
import { DifficultyBadge, QuestionTypeBadge, SourceBadge } from './Badge';

export default function QuestionCard({
  question,
  selectionReason,
  questionIndex,
  totalCount,
  feedback,
  submitting,
  onSubmit,
  onNext,
  isLastQuestion,
  onJumpToTopic,
}) {
  const [answer, setAnswer] = useState('');
  const [hintsShown, setHintsShown] = useState(0);
  const [elapsedSec, setElapsedSec] = useState(0);
  const startTimeRef = useRef(Date.now());

  useEffect(() => {
    setAnswer(question?.question_type === 'coding' ? question?.code_starter || '' : '');
    setHintsShown(0);
    setElapsedSec(0);
    startTimeRef.current = Date.now();
  }, [question?.id]);

  useEffect(() => {
    if (feedback) return undefined;
    const id = setInterval(() => {
      setElapsedSec(Math.floor((Date.now() - startTimeRef.current) / 1000));
    }, 500);
    return () => clearInterval(id);
  }, [question?.id, feedback]);

  if (!question) return null;

  const hints = Array.isArray(question.hints) ? question.hints : [];

  const handleSubmit = (e) => {
    e?.preventDefault();
    if (!answer.trim() || submitting || feedback) return;
    onSubmit({
      question_id: question.id,
      answer: answer.trim(),
      response_time_ms: Date.now() - startTimeRef.current,
      hint_used_count: hintsShown,
      selection_reason: selectionReason || question.selection_reason || '',
    });
  };

  return (
    <div className="sl-card p-6 md:p-7 space-y-5">
      {/* Top meta row */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {typeof questionIndex === 'number' && totalCount ? (
            <span className="text-xs font-semibold text-brand-lavender bg-brand-purple/15 border border-brand-purple/30 rounded-full px-3 py-0.5">
              Question {questionIndex + 1} of {totalCount}
            </span>
          ) : null}
          <span className="text-xs font-medium text-slate-300 bg-navy-900 border border-slate-800 rounded-full px-2.5 py-0.5">
            {question.subject_name ? `${question.subject_name} · ` : ''}
            {question.topic_name}
          </span>
          <DifficultyBadge difficulty={question.difficulty} />
          <QuestionTypeBadge type={question.question_type} />
        </div>
        <div className="flex items-center gap-3">
          <SourceBadge sourceType={question.source_type} />
          <span className="inline-flex items-center gap-1 text-xs text-slate-400 tabular-nums">
            <Clock className="w-3.5 h-3.5" />
            {elapsedSec}s
          </span>
        </div>
      </div>

      {/* Adaptive selection transparency banner */}
      {(selectionReason || question.selection_reason) && (
        <div className="flex items-start gap-2 rounded-xl bg-blue-500/10 border border-blue-500/20 px-3.5 py-2.5 text-xs text-blue-200">
          <Sparkles className="w-3.5 h-3.5 text-brand-sky mt-0.5 shrink-0" />
          <span>
            <strong className="text-blue-100">Why this question?</strong> {selectionReason || question.selection_reason}
          </span>
        </div>
      )}

      {/* Question Prompt */}
      <div className="space-y-2">
        <h3 className="text-base md:text-lg font-medium text-white leading-relaxed whitespace-pre-line">
          {question.prompt}
        </h3>
        {question.source_ref && (
          <p className="text-[11px] text-slate-500 flex items-center gap-1">
            <BookOpen className="w-3 h-3" /> Source: {question.source_ref}
          </p>
        )}
      </div>

      {/* Input Area by Question Type */}
      {question.question_type === 'mcq' ? (
        <div className="grid gap-2.5">
          {question.options.map((opt, idx) => {
            const selected = answer === opt;
            let stateCls = selected
              ? 'border-brand-purple bg-brand-purple/15 text-white'
              : 'border-slate-800 bg-navy-900/70 text-slate-200 hover:border-slate-600 hover:bg-navy-700/60';

            if (feedback) {
              const isCorrectOpt = opt.toLowerCase() === (feedback.correct_answer || '').toLowerCase();
              if (isCorrectOpt) {
                stateCls = 'border-emerald-500/60 bg-emerald-500/15 text-emerald-100';
              } else if (selected && !feedback.is_correct) {
                stateCls = 'border-rose-500/60 bg-rose-500/15 text-rose-100';
              } else {
                stateCls = 'border-slate-800/60 bg-navy-900/40 text-slate-500';
              }
            }

            return (
              <button
                key={idx}
                type="button"
                disabled={!!feedback}
                onClick={() => setAnswer(opt)}
                className={`w-full text-left px-4 py-3.5 rounded-xl border text-sm transition-all flex items-center gap-3 ${stateCls}`}
              >
                <span className="w-6 h-6 rounded-lg bg-navy-800 border border-slate-700/70 flex items-center justify-center text-xs font-semibold shrink-0 text-slate-300">
                  {String.fromCharCode(65 + idx)}
                </span>
                <span className="flex-1">{opt}</span>
              </button>
            );
          })}
        </div>
      ) : question.question_type === 'coding' ? (
        <div className="space-y-2">
          <label className="text-xs font-medium text-slate-400 flex items-center gap-1.5">
            <Code2 className="w-3.5 h-3.5 text-brand-lavender" /> Your Solution (evaluated safely against expected structure & concepts)
          </label>
          <textarea
            rows={7}
            disabled={!!feedback}
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            className="w-full rounded-xl bg-navy-950 border border-slate-800 focus:border-brand-purple p-4 font-mono text-sm text-slate-100 outline-none resize-y"
            placeholder="Write your code solution here..."
          />
        </div>
      ) : (
        <div className="space-y-2">
          <label className="text-xs font-medium text-slate-400">Your Explanation</label>
          <textarea
            rows={4}
            disabled={!!feedback}
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            className="sl-input resize-y"
            placeholder="Write a concise, clear explanation covering the key concept..."
          />
        </div>
      )}

      {/* Progressive AI Hints */}
      {!feedback && hints.length > 0 && (
        <div className="space-y-2">
          {hintsShown > 0 && (
            <div className="rounded-xl bg-amber-500/10 border border-amber-500/25 px-4 py-3 space-y-1.5">
              {hints.slice(0, hintsShown).map((h, i) => (
                <p key={i} className="text-xs text-amber-200 flex items-start gap-2">
                  <Lightbulb className="w-3.5 h-3.5 text-amber-400 mt-0.5 shrink-0" />
                  <span>Hint {i + 1}: {h}</span>
                </p>
              ))}
            </div>
          )}
          {hintsShown < hints.length && (
            <button
              type="button"
              onClick={() => setHintsShown((c) => c + 1)}
              className="text-xs font-medium text-amber-300 hover:text-amber-200 inline-flex items-center gap-1.5"
            >
              <Lightbulb className="w-3.5 h-3.5" />
              Show AI Hint ({hintsShown}/{hints.length})
            </button>
          )}
        </div>
      )}

      {/* AI Evaluation & Explanation Feedback */}
      {feedback && (
        <div
          className={`rounded-xl border p-4 space-y-3 ${
            feedback.is_correct
              ? 'bg-emerald-500/10 border-emerald-500/30'
              : 'bg-rose-500/10 border-rose-500/30'
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              {feedback.is_correct ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-400" />
              ) : (
                <XCircle className="w-5 h-5 text-rose-400" />
              )}
              <span className={`font-semibold text-sm ${feedback.is_correct ? 'text-emerald-200' : 'text-rose-200'}`}>
                {feedback.is_correct ? 'Strong Answer!' : 'Needs Review'}
              </span>
            </div>
            <SourceBadge sourceType={feedback.source_type} />
          </div>

          {!feedback.is_correct && feedback.why_incorrect && (
            <p className="text-xs md:text-sm text-rose-100/90">{feedback.why_incorrect}</p>
          )}

          <div className="text-xs md:text-sm text-slate-200 space-y-1.5">
            <p>
              <strong className="text-white">Correct reasoning:</strong> {feedback.correct_reasoning}
            </p>
            {question.question_type !== 'mcq' && (
              <p className="text-xs text-slate-300 bg-navy-900/70 rounded-lg px-3 py-2 border border-slate-800/80 font-mono">
                Reference answer: {feedback.correct_answer}
              </p>
            )}
          </div>

          {feedback.rag_excerpt && (
            <div className="rounded-lg bg-navy-900/70 border border-blue-500/25 p-3 text-xs text-slate-300 space-y-1">
              <p className="font-medium text-blue-300">
                Grounded Source: {feedback.rag_excerpt.source_label}
              </p>
              <p className="italic text-slate-400">"{feedback.rag_excerpt.snippet}..."</p>
            </div>
          )}

          {feedback.gap_alert && (
            <div className="flex items-start gap-2 rounded-lg bg-amber-500/15 border border-amber-500/30 px-3 py-2 text-xs text-amber-200">
              <AlertTriangle className="w-4 h-4 text-amber-400 mt-0.5 shrink-0" />
              <span>{feedback.gap_alert}</span>
            </div>
          )}

          {!feedback.is_correct && feedback.related_topics?.length > 0 && onJumpToTopic && (
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <span className="text-[11px] text-slate-400">Related practice:</span>
              {feedback.related_topics.map((rt) => (
                <button
                  key={rt.id}
                  type="button"
                  onClick={() => onJumpToTopic(rt.id)}
                  className="text-[11px] px-2.5 py-1 rounded-lg bg-navy-900 border border-slate-700 hover:border-brand-purple text-brand-lavender transition"
                >
                  {rt.name}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Action Buttons */}
      <div className="flex items-center justify-end gap-3 pt-2">
        {!feedback ? (
          <button
            type="button"
            disabled={!answer.trim() || submitting}
            onClick={handleSubmit}
            className="sl-btn-primary px-6"
          >
            {submitting ? 'Analysing Answer...' : 'Submit Answer'}
          </button>
        ) : onNext ? (
          <button type="button" onClick={onNext} className="sl-btn-primary px-6">
            {isLastQuestion ? 'View Assessment Report' : 'Next Adaptive Question'}
            <ArrowRight className="w-4 h-4" />
          </button>
        ) : null}
      </div>
    </div>
  );
}
