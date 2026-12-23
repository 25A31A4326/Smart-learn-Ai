import React from 'react';
import {
  CheckCircle2,
  AlertTriangle,
  TrendingUp,
  Clock,
  ArrowRight,
  RotateCcw,
  Target,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Cell,
  CartesianGrid,
} from 'recharts';

export default function ReportView({ report, title = 'Knowledge Assessment Report', onOpenTopic, onRestart }) {
  if (!report) return null;

  const chartData = (report.topic_breakdown || []).map((t) => ({
    name: t.topic_name.length > 18 ? t.topic_name.slice(0, 16) + '…' : t.topic_name,
    fullName: t.topic_name,
    accuracy: t.accuracy,
    mastery: t.mastery_score,
  }));

  return (
    <div className="space-y-6">
      <div className="sl-card p-6 md:p-7 flex flex-col md:flex-row md:items-center justify-between gap-4 border-brand-purple/30 bg-gradient-to-br from-navy-750 to-navy-850">
        <div>
          <p className="text-xs font-medium text-brand-lavender uppercase tracking-wider mb-1">
            {title}
          </p>
          <h2 className="text-2xl font-bold text-white">
            Overall Knowledge Score: {report.overall_score}%
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Your knowledge profile and learning path have been updated automatically from these results.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          {onRestart && (
            <button onClick={onRestart} className="sl-btn-secondary">
              <RotateCcw className="w-4 h-4" />
              New Assessment
            </button>
          )}
        </div>
      </div>

      {/* Summary metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="sl-card p-4">
          <p className="text-xs text-slate-400">Questions Attempted</p>
          <p className="text-2xl font-bold text-white mt-1 tabular-nums">{report.total_questions}</p>
        </div>
        <div className="sl-card p-4">
          <p className="text-xs text-slate-400">Correct Answers</p>
          <p className="text-2xl font-bold text-emerald-400 mt-1 tabular-nums">{report.correct_answers}</p>
        </div>
        <div className="sl-card p-4">
          <p className="text-xs text-slate-400">Incorrect Answers</p>
          <p className="text-2xl font-bold text-rose-400 mt-1 tabular-nums">{report.incorrect_answers}</p>
        </div>
        <div className="sl-card p-4">
          <p className="text-xs text-slate-400 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5" /> Avg Response Time
          </p>
          <p className="text-2xl font-bold text-brand-sky mt-1 tabular-nums">{report.avg_response_time_sec}s</p>
        </div>
      </div>

      {/* Topic-wise Chart */}
      {chartData.length > 0 && (
        <div className="sl-card p-6">
          <h3 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-brand-lavender" />
            Topic-wise Performance (Actual Accuracy %)
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 16, left: -12, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 11 }} angle={-12} textAnchor="end" height={50} />
                <YAxis domain={[0, 100]} tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0D1221', borderColor: '#334155', borderRadius: 12, fontSize: 12 }}
                  formatter={(value) => [`${value}%`, 'Accuracy']}
                  labelFormatter={(_, payload) => payload?.[0]?.payload?.fullName || ''}
                />
                <Bar dataKey="accuracy" radius={[8, 8, 0, 0]} maxBarSize={54}>
                  {chartData.map((entry, idx) => (
                    <Cell
                      key={idx}
                      fill={entry.accuracy >= 75 ? '#10B981' : entry.accuracy >= 55 ? '#8B5CF6' : '#F43F5E'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Strong vs Weak */}
      <div className="grid md:grid-cols-2 gap-4">
        <div className="sl-card p-5 space-y-3">
          <h3 className="text-sm font-semibold text-emerald-300 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" />
            Strong Topics
          </h3>
          {report.strong_topics?.length ? (
            <ul className="space-y-2">
              {report.strong_topics.map((t) => (
                <li key={t.topic_id} className="flex items-center justify-between rounded-xl bg-emerald-500/10 border border-emerald-500/20 px-3.5 py-2.5 text-sm">
                  <span className="text-slate-100 font-medium">{t.topic_name}</span>
                  <span className="text-emerald-300 font-semibold tabular-nums">{t.accuracy}%</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-400">Keep practising to establish strong topic mastery (75%+ accuracy).</p>
          )}
        </div>

        <div className="sl-card p-5 space-y-3">
          <h3 className="text-sm font-semibold text-rose-300 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" />
            Weak Topics & Gaps
          </h3>
          {report.weak_topics?.length ? (
            <ul className="space-y-2">
              {report.weak_topics.map((t) => (
                <li key={t.topic_id} className="flex items-center justify-between rounded-xl bg-rose-500/10 border border-rose-500/20 px-3.5 py-2.5 text-sm">
                  <div>
                    <p className="text-slate-100 font-medium">{t.topic_name}</p>
                    {t.is_gap_flagged && (
                      <p className="text-[11px] text-amber-300">Repeated mistakes flagged as knowledge gap</p>
                    )}
                  </div>
                  <span className="text-rose-300 font-semibold tabular-nums">{t.accuracy}%</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-400">No weak topics detected in this assessment.</p>
          )}
        </div>
      </div>

      {/* Recommended Next Topics */}
      {report.recommended_next_topics?.length > 0 && (
        <div className="sl-card p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Target className="w-4 h-4 text-brand-lavender" />
            Recommended Next Topics
          </h3>
          <div className="grid md:grid-cols-2 gap-3">
            {report.recommended_next_topics.map((rec) => (
              <div key={rec.topic_id} className="rounded-xl bg-navy-900 border border-slate-800 p-4 flex flex-col justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold text-white">{rec.topic_name}</p>
                  <p className="text-xs text-slate-400 mt-1">{rec.reason}</p>
                </div>
                {onOpenTopic && (
                  <button
                    onClick={() => onOpenTopic(rec.topic_id)}
                    className="text-xs font-medium text-brand-lavender hover:text-white inline-flex items-center gap-1 self-start"
                  >
                    Open in Learning Path <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
