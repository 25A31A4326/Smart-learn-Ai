import React, { useEffect, useState } from 'react';
import {
  BrainCircuit,
  Route,
  Zap,
  Sparkles,
  ArrowRight,
  Loader2,
  BarChart2,
  TrendingUp,
} from 'lucide-react';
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
import CodingAnalyticsSection from '../components/CodingAnalyticsSection';

export default function DashboardPage({ user, onNavigate, onStartTopicDiagnose }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    setLoading(true);
    api
      .getDashboard()
      .then((res) => {
        if (mounted) setData(res);
      })
      .catch(() => {})
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [user?.id]);

  const firstName = data?.first_name || (user?.full_name ? user.full_name.split(' ')[0] : 'Rahul');
  const progress = data?.progress || {
    overall_learning_progress: 0,
    questions_completed: 0,
    accuracy_percentage: 0,
  };
  const insight = data?.insight;
  const trendData = (data?.graphs?.learning_progress_trend || []).map((pt) => ({
    ...pt,
    label: pt.date ? pt.date.slice(5) : '',
  }));
  const masteryData = data?.graphs?.subject_mastery || [];

  const cards = [
    {
      id: 'diagnose',
      title: 'Diagnose My Knowledge',
      description: 'Discover your strengths and weaknesses through an intelligent assessment.',
      button: 'Start Now',
      icon: BrainCircuit,
      accent: 'text-[#3C5873] bg-[#E8EDF3] border-[#B8C6D6]',
    },
    {
      id: 'learning-path',
      title: 'My Learning Path',
      description: 'Follow your personalised learning journey based on your knowledge level.',
      button: 'Explore',
      icon: Route,
      accent: 'text-[#3C5873] bg-[#E8EDF3] border-[#B8C6D6]',
    },
    {
      id: 'daily-challenge',
      title: 'Daily Smart Challenge',
      description: 'Challenge yourself with questions selected according to your learning level.',
      button: 'Take Challenge',
      icon: Zap,
      accent: 'text-[#3C5873] bg-[#E8EDF3] border-[#B8C6D6]',
    },
  ];

  return (
    <div className="max-w-6xl mx-auto space-y-7">
      {/* Welcome Heading */}
      <section className="space-y-1.5">
        <h1 className="text-2xl md:text-3xl font-bold text-[#263B50] tracking-tight">
          Welcome back, {firstName}!
        </h1>
        <p className="text-sm md:text-base text-[#50667C]">
          Your personal AI learning journey starts here.
        </p>
      </section>

      {/* Exactly THREE Primary Feature Cards */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.id}
              onClick={() => onNavigate(card.id)}
              className="sl-card-hover p-6 md:p-7 flex flex-col justify-between gap-6 cursor-pointer group"
            >
              <div className="space-y-5">
                <div className={`w-12 h-12 rounded-xl border flex items-center justify-center ${card.accent}`}>
                  <Icon className="w-6 h-6" />
                </div>
                <div className="space-y-2">
                  <h2 className="text-lg font-semibold text-[#263B50] transition-colors">
                    {card.title}
                  </h2>
                  <p className="text-sm text-[#50667C] leading-relaxed">
                    {card.description}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onNavigate(card.id);
                }}
                className="sl-btn-primary w-full justify-between px-4"
              >
                <span className="sl-on-accent">{card.button}</span>
                <ArrowRight className="w-4 h-4 sl-on-accent transition-transform group-hover:translate-x-0.5" />
              </button>
            </div>
          );
        })}
      </section>

      {/* Compact Today's AI Learning Insight */}
      <section className="sl-card px-5 py-4 md:px-6 md:py-5 border-[#9FB3C7] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-start gap-3.5">
          <div className="w-9 h-9 rounded-xl bg-[#526E88]/15 border border-[#526E88]/25 flex items-center justify-center shrink-0 mt-0.5">
            <Sparkles className="w-4 h-4 text-[#3C5873]" />
          </div>
          <div className="space-y-0.5">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#3C5873]">
              Today&apos;s AI Learning Insight
            </p>
            {loading ? (
              <p className="text-sm text-[#50667C] inline-flex items-center gap-2">
                <Loader2 className="w-3.5 h-3.5 animate-spin" /> Analysing your recent performance...
              </p>
            ) : (
              <p className="text-sm text-[#263B50] leading-relaxed">
                {insight?.message}
              </p>
            )}
          </div>
        </div>
        {insight?.topic_id && insight?.subject_id && (
          <button
            type="button"
            onClick={() => onStartTopicDiagnose(insight.subject_id, insight.topic_id)}
            className="sl-btn-secondary text-xs whitespace-nowrap self-start sm:self-center"
          >
            Practise Now
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        )}
      </section>

      {/* Compact Learning Progress */}
      <section className="sl-card p-5 md:p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-[#263B50]">Learning Progress</h2>
          <button
            type="button"
            onClick={() => onNavigate('profile')}
            className="text-xs font-medium text-[#3C6487] hover:text-[#263B50] transition-colors"
          >
            View Detailed Analytics
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-6">
          <div className="space-y-2">
            <div className="flex items-baseline justify-between">
              <span className="text-xs text-[#50667C]">Overall learning progress</span>
              <span className="text-sm font-semibold text-[#263B50] tabular-nums">
                {progress.overall_learning_progress}%
              </span>
            </div>
            <div className="h-2.5 rounded-full bg-[#E8EDF3] overflow-hidden border border-[#B8C6D6]">
              <div
                className="h-full rounded-full bg-[#526E88] transition-all duration-500"
                style={{ width: `${Math.min(100, Math.max(0, progress.overall_learning_progress))}%` }}
              />
            </div>
          </div>

          <div className="sm:border-l sm:border-[#B8C6D6] sm:pl-6">
            <p className="text-xs text-[#50667C]">Questions completed</p>
            <p className="text-2xl font-bold text-[#263B50] mt-0.5 tabular-nums">
              {progress.questions_completed}
            </p>
          </div>

          <div className="sm:border-l sm:border-[#B8C6D6] sm:pl-6">
            <p className="text-xs text-[#50667C]">Accuracy percentage</p>
            <p className="text-2xl font-bold text-[#3C5873] mt-0.5 tabular-nums">
              {progress.accuracy_percentage}%
            </p>
          </div>
        </div>
      </section>

      {/* EXACTLY TWO Graphs Below Learning Progress */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Graph 1: Learning Progress Trend (Line Graph) */}
        <div className="sl-card p-5 md:p-6 space-y-4">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-[#526E88]" />
            <h2 className="text-sm font-semibold text-[#263B50]">Learning Progress Trend</h2>
          </div>

          {loading ? (
            <div className="h-56 flex items-center justify-center text-xs text-[#50667C] gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-[#526E88]" />
              Loading performance trend...
            </div>
          ) : trendData.length === 0 ? (
            <div className="h-56 flex flex-col items-center justify-center text-center px-4 rounded-xl bg-[#E8EDF3] border border-dashed border-[#B8C6D6]">
              <TrendingUp className="w-6 h-6 text-[#6E8296] mb-2" />
              <p className="text-sm font-medium text-[#263B50]">No assessment trend yet</p>
              <p className="text-xs text-[#50667C] mt-1">
                Complete your first diagnostic assessment to see your learning progress over time.
              </p>
            </div>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData} margin={{ top: 10, right: 14, left: -16, bottom: 4 }}>
                  <CartesianGrid stroke="#C1CFDD" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="label"
                    tick={{ fill: '#50667C', fontSize: 11 }}
                    axisLine={{ stroke: '#B8C6D6' }}
                    tickLine={false}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tickFormatter={(v) => `${v}%`}
                    tick={{ fill: '#50667C', fontSize: 11 }}
                    axisLine={{ stroke: '#B8C6D6' }}
                    tickLine={false}
                  />
                  <Tooltip
                    formatter={(val) => [`${val}%`, 'Performance']}
                    labelFormatter={(lbl, payload) => payload?.[0]?.payload?.date || lbl}
                    contentStyle={{
                      backgroundColor: '#F3F6FA',
                      borderColor: '#9FB3C7',
                      borderRadius: 10,
                      color: '#263B50',
                      fontSize: 12,
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="accuracy"
                    stroke="#526E88"
                    strokeWidth={2.5}
                    dot={{ r: 4, fill: '#526E88', stroke: '#E8EDF3', strokeWidth: 2 }}
                    activeDot={{ r: 6, fill: '#3B556E' }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Graph 2: Subject Mastery (Vertical Bar Graph) */}
        <div className="sl-card p-5 md:p-6 space-y-4">
          <div className="flex items-center gap-2">
            <BarChart2 className="w-4 h-4 text-[#526E88]" />
            <h2 className="text-sm font-semibold text-[#263B50]">Subject Mastery</h2>
          </div>

          {loading ? (
            <div className="h-56 flex items-center justify-center text-xs text-[#50667C] gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-[#526E88]" />
              Loading subject mastery...
            </div>
          ) : masteryData.length === 0 ? (
            <div className="h-56 flex flex-col items-center justify-center text-center px-4 rounded-xl bg-[#E8EDF3] border border-dashed border-[#B8C6D6]">
              <BarChart2 className="w-6 h-6 text-[#6E8296] mb-2" />
              <p className="text-sm font-medium text-[#263B50]">No subject mastery data yet</p>
              <p className="text-xs text-[#50667C] mt-1">
                Complete an assessment in any subject to compare your mastery here.
              </p>
            </div>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={masteryData} margin={{ top: 10, right: 14, left: -16, bottom: 4 }}>
                  <CartesianGrid stroke="#C1CFDD" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="subject"
                    tick={{ fill: '#50667C', fontSize: 11 }}
                    axisLine={{ stroke: '#B8C6D6' }}
                    tickLine={false}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tickFormatter={(v) => `${v}%`}
                    tick={{ fill: '#50667C', fontSize: 11 }}
                    axisLine={{ stroke: '#B8C6D6' }}
                    tickLine={false}
                  />
                  <Tooltip
                    formatter={(val) => [`${val}%`, 'Mastery']}
                    contentStyle={{
                      backgroundColor: '#F3F6FA',
                      borderColor: '#9FB3C7',
                      borderRadius: 10,
                      color: '#263B50',
                      fontSize: 12,
                    }}
                  />
                  <Bar
                    dataKey="mastery"
                    fill="#526E88"
                    radius={[8, 8, 0, 0]}
                    maxBarSize={56}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </section>

      {/* Coding Performance Analytics (metrics + 2 muted-blue graphs) */}
      <CodingAnalyticsSection
        userId={user?.id}
        onOpenCoding={() => onNavigate('diagnose-coding')}
      />
    </div>
  );
}
