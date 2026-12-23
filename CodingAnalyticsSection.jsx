import React, { useEffect, useState } from 'react';
import { Code2, TrendingUp, BarChart2, Loader2 } from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { api } from '../api';

export default function CodingAnalyticsSection({ userId, onOpenCoding }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getCodingAnalytics()
      .then((res) => {
        if (active) setData(res);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [userId]);

  const m = data?.metrics || {
    total_attempted: 0,
    solved: 0,
    incorrect_submissions: 0,
    syntax_errors_detected: 0,
    average_accuracy: 0,
    average_execution_time_ms: 0,
  };
  const trend = data?.coding_performance_trend || [];
  const langs = data?.language_mastery || [];
  const topics = data?.topic_performance || [];

  return (
    <section className="space-y-5 pt-2">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Code2 className="h-5 w-5 text-[#526E88]" />
          <h2 className="text-base font-semibold text-[#263B50]">Coding Assessment Performance</h2>
        </div>
        {onOpenCoding && (
          <button
            type="button"
            onClick={onOpenCoding}
            className="sl-btn-secondary text-xs py-1.5 px-3"
          >
            Open Coding Assessment
          </button>
        )}
      </div>

      {/* Summary metrics */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="sl-card p-4">
          <p className="text-[11px] text-[#50667C]">Attempted</p>
          <p className="text-xl font-bold text-[#263B50] mt-0.5 tabular-nums">{m.total_attempted}</p>
        </div>
        <div className="sl-card p-4">
          <p className="text-[11px] text-[#50667C]">Solved</p>
          <p className="text-xl font-bold text-emerald-800 mt-0.5 tabular-nums">{m.solved}</p>
        </div>
        <div className="sl-card p-4">
          <p className="text-[11px] text-[#50667C]">Incorrect</p>
          <p className="text-xl font-bold text-rose-800 mt-0.5 tabular-nums">{m.incorrect_submissions}</p>
        </div>
        <div className="sl-card p-4">
          <p className="text-[11px] text-[#50667C]">Syntax Errors</p>
          <p className="text-xl font-bold text-amber-800 mt-0.5 tabular-nums">{m.syntax_errors_detected}</p>
        </div>
        <div className="sl-card p-4">
          <p className="text-[11px] text-[#50667C]">Avg Accuracy</p>
          <p className="text-xl font-bold text-[#3C5873] mt-0.5 tabular-nums">{m.average_accuracy}%</p>
        </div>
        <div className="sl-card p-4">
          <p className="text-[11px] text-[#50667C]">Avg Exec Time</p>
          <p className="text-xl font-bold text-[#263B50] mt-0.5 tabular-nums">{m.average_execution_time_ms}ms</p>
        </div>
      </div>

      {/* Two clean muted-blue graphs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="sl-card p-5 space-y-3">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-[#526E88]" />
            <h3 className="text-sm font-semibold text-[#263B50]">Coding Performance Trend</h3>
          </div>
          {loading ? (
            <div className="h-52 flex items-center justify-center gap-2 text-xs text-[#50667C]">
              <Loader2 className="h-4 w-4 animate-spin text-[#526E88]" /> Loading coding trend...
            </div>
          ) : trend.length === 0 ? (
            <div className="h-52 flex flex-col items-center justify-center text-center px-4 rounded-xl bg-[#E8EDF3] border border-dashed border-[#B8C6D6]">
              <p className="text-sm font-medium text-[#263B50]">No coding submissions yet</p>
              <p className="text-xs text-[#50667C] mt-1">
                Submit a solution in Coding Assessment to track your accuracy trend over time.
              </p>
            </div>
          ) : (
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trend} margin={{ top: 10, right: 14, left: -16, bottom: 4 }}>
                  <CartesianGrid stroke="#C1CFDD" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={{ fill: '#50667C', fontSize: 11 }} axisLine={{ stroke: '#B8C6D6' }} tickLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fill: '#50667C', fontSize: 11 }} axisLine={{ stroke: '#B8C6D6' }} tickLine={false} />
                  <Tooltip
                    formatter={(val) => [`${val}%`, 'Coding Accuracy']}
                    contentStyle={{ backgroundColor: '#F3F6FA', borderColor: '#9FB3C7', borderRadius: 10, color: '#263B50', fontSize: 12 }}
                  />
                  <Line type="monotone" dataKey="accuracy" stroke="#526E88" strokeWidth={2.5} dot={{ r: 4, fill: '#526E88' }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="sl-card p-5 space-y-3">
          <div className="flex items-center gap-2">
            <BarChart2 className="h-4 w-4 text-[#526E88]" />
            <h3 className="text-sm font-semibold text-[#263B50]">Programming Language Mastery</h3>
          </div>
          {loading ? (
            <div className="h-52 flex items-center justify-center gap-2 text-xs text-[#50667C]">
              <Loader2 className="h-4 w-4 animate-spin text-[#526E88]" /> Loading language mastery...
            </div>
          ) : (
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={langs} margin={{ top: 10, right: 14, left: -16, bottom: 4 }}>
                  <CartesianGrid stroke="#C1CFDD" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="language" tick={{ fill: '#50667C', fontSize: 11 }} axisLine={{ stroke: '#B8C6D6' }} tickLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fill: '#50667C', fontSize: 11 }} axisLine={{ stroke: '#B8C6D6' }} tickLine={false} />
                  <Tooltip
                    formatter={(val, _n, props) => [`${val}% (${props?.payload?.solved || 0}/${props?.payload?.attempts || 0})`, 'Accuracy']}
                    contentStyle={{ backgroundColor: '#F3F6FA', borderColor: '#9FB3C7', borderRadius: 10, color: '#263B50', fontSize: 12 }}
                  />
                  <Bar dataKey="accuracy" fill="#526E88" radius={[8, 8, 0, 0]} maxBarSize={48} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Topic-wise summary when available */}
      {topics.length > 0 && (
        <div className="sl-card p-5 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#3C5873]">Topic-wise Coding Performance</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {topics.map((t) => (
              <div key={t.category} className="rounded-xl bg-[#E8EDF3] border border-[#B8C6D6] p-3 space-y-1.5">
                <div className="flex justify-between text-xs font-medium text-[#263B50]">
                  <span className="truncate">{t.category}</span>
                  <span className="tabular-nums">{t.accuracy}%</span>
                </div>
                <div className="h-1.5 rounded-full bg-[#C9D5E2] overflow-hidden">
                  <div className="h-full bg-[#526E88]" style={{ width: `${t.accuracy}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
