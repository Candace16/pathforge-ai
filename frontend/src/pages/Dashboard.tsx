import { useLearner } from '../contexts/LearnerContext';
import { useApi } from '../hooks/useApi';
import { getLearnerSkillGaps } from '../api/learners';
import { getCurrentPath } from '../api/paths';
import { getLearnerRecommendations } from '../api/recommendations';
import { LoadingState, ErrorState, Badge, FeasibilityBadge, ProgressBar, GlassButton } from '../components/ui';
import { useNavigate } from 'react-router-dom';
import type { PathUnit } from '../types';
import { ArrowRight, Brain, Route, Star, MessageCircle, Target, Clock, Flag, Check, Lock, GraduationCap, CalendarDays, Heart } from 'lucide-react';

interface Milestone {
  name: string;
  skillCount: number;
  estimatedHours: number;
  status: 'completed' | 'current' | 'upcoming';
}

/** Derive milestone phases from path units (milestone units are phase boundaries). */
function deriveMilestones(units: PathUnit[], skillsMastered: string[]): Milestone[] {
  const mastered = new Set(skillsMastered);
  const milestones: Milestone[] = [];
  let phaseSkills = new Set<string>();
  let phaseHours = 0;

  for (const u of units) {
    if (u.is_milestone) {
      const name = u.resource_title || u.skill_name || `Milestone ${milestones.length + 1}`;
      const allMastered = phaseSkills.size > 0 && [...phaseSkills].every((s) => mastered.has(s));
      milestones.push({
        name,
        skillCount: phaseSkills.size,
        estimatedHours: Math.round(phaseHours),
        status: allMastered ? 'completed' : 'upcoming',
      });
      phaseSkills = new Set();
      phaseHours = 0;
    } else {
      if (u.skill_name) phaseSkills.add(u.skill_name);
      phaseHours += u.estimated_hours || 0;
    }
  }

  const firstUpcoming = milestones.findIndex((m) => m.status === 'upcoming');
  if (firstUpcoming >= 0) milestones[firstUpcoming].status = 'current';
  return milestones;
}

export default function Dashboard() {
  const { learnerId, learner, loading: learnerLoading, onboardingState, onboardingComplete } = useLearner();
  const navigate = useNavigate();

  const isDemoMode = import.meta.env.VITE_DEMO_MODE === 'true';

  const gaps = useApi(
    () => getLearnerSkillGaps(learnerId!),
    [learnerId]
  );

  const path = useApi(
    () => getCurrentPath(learnerId!),
    [learnerId]
  );

  const recs = useApi(
    () => getLearnerRecommendations(learnerId!, 3, 1),
    [learnerId]
  );

  if (learnerLoading || gaps.loading) return <LoadingState message="Preparing your dashboard..." />;
  if (gaps.error) return <ErrorState message={gaps.error} onRetry={gaps.refetch} />;
  if (!learner) return <ErrorState message="Unable to load learner profile" />;

  const topGaps = gaps.data?.skill_gaps?.slice(0, 4) || [];
  const nextRec = recs.data?.[0]?.recommendations?.[0];
  const pathData = path.data;

  const totalSkills = (pathData?.skills_mastered?.length || 0) + (pathData?.skills_learning?.length || 0) + (pathData?.skills_unavailable?.length || 0);
  const masteredCount = pathData?.skills_mastered?.length || 0;
  const overallProgress = totalSkills > 0 ? masteredCount / totalSkills : 0;

  const milestones = pathData ? deriveMilestones(pathData.units, pathData.skills_mastered) : [];

  const displayGoal = (isDemoMode && onboardingComplete && onboardingState.goal)
    ? onboardingState.goal
    : (learner.active_goal?.title || 'No goal set');

  const displayExperience = (isDemoMode && onboardingComplete && onboardingState.experience)
    ? onboardingState.experience
    : learner.profile.experience_level;

  const displayHours = (isDemoMode && onboardingComplete && onboardingState.weeklyHours)
    ? onboardingState.weeklyHours
    : learner.profile.weekly_learning_hours;

  const displayPreference = (isDemoMode && onboardingComplete && onboardingState.learningPreference)
    ? onboardingState.learningPreference
    : learner.profile.learning_preference;

  const displayDate = (isDemoMode && onboardingComplete && onboardingState.targetDate)
    ? onboardingState.targetDate
    : learner.profile.target_completion_date;

  const displayName = learner.profile.display_name || 'Learner';

  return (
    <div className="max-w-6xl mx-auto space-y-7 animate-fade-rise">
      {/* ═══ Top Row: Elevated Profile (focal) + Goal Progress ═══ */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-7">
        {/* Profile — the primary focal card */}
        <div
          className="neu-card lg:row-span-1 flex flex-col items-center text-center animate-fade-rise"
          style={{ padding: '32px 28px', boxShadow: 'var(--shadow-out-lg)' }}
        >
          {/* Big neumorphic avatar */}
          <div className="neu-inset-deep w-24 h-24 rounded-full flex items-center justify-center mb-5">
            <div
              className="w-[74px] h-[74px] rounded-full flex items-center justify-center text-3xl font-bold"
              style={{
                background: 'linear-gradient(135deg, var(--accent), var(--accent-strong))',
                color: '#ffffff',
                fontFamily: 'var(--font-display)',
              }}
            >
              {displayName[0]?.toUpperCase()}
            </div>
          </div>

          <h2 className="text-xl font-semibold mb-1" style={{ fontFamily: 'var(--font-display)' }}>
            {displayName}
          </h2>
          {learner.active_goal?.target_role && (
            <p className="text-sm text-accent font-medium mb-1">{learner.active_goal.target_role}</p>
          )}
          <div className="mb-6">
            <Badge variant="accent">{displayExperience || 'Learner'}</Badge>
          </div>

          {/* Profile stats — inset wells */}
          <div className="w-full space-y-3">
            <div className="neu-inset flex items-center justify-between px-4 py-3">
              <span className="text-xs text-muted flex items-center gap-2"><Clock size={13} /> Weekly Hours</span>
              <span className="text-sm font-semibold">{displayHours || '—'}h</span>
            </div>
            <div className="neu-inset flex items-center justify-between px-4 py-3">
              <span className="text-xs text-muted flex items-center gap-2"><Heart size={13} /> Preference</span>
              <span className="text-sm font-semibold truncate ml-2">{displayPreference || '—'}</span>
            </div>
            <div className="neu-inset flex items-center justify-between px-4 py-3">
              <span className="text-xs text-muted flex items-center gap-2"><CalendarDays size={13} /> Target</span>
              <span className="text-sm font-semibold">{displayDate || 'Open-ended'}</span>
            </div>
            <div className="neu-inset flex items-center justify-between px-4 py-3">
              <span className="text-xs text-muted flex items-center gap-2"><GraduationCap size={13} /> Skills Mastered</span>
              <span className="text-sm font-semibold">{masteredCount} / {totalSkills || '—'}</span>
            </div>
          </div>
        </div>

        {/* Goal + Progress */}
        <div className="neu-card xl:col-span-2 flex flex-col justify-between animate-fade-rise-d1" style={{ padding: '32px 36px' }}>
          <div>
            <p className="text-muted text-sm mb-2">Your Goal</p>
            <h1 className="text-3xl md:text-4xl mb-3" style={{ fontFamily: 'var(--font-display)' }}>
              {displayGoal}
            </h1>
            <div className="flex items-center gap-3 flex-wrap">
              {pathData && <FeasibilityBadge status={pathData.feasibility.status} />}
              {pathData && (
                <span className="text-xs text-muted">
                  ~{Math.round(pathData.feasibility.estimated_hours)}h total · {pathData.unit_count} units
                </span>
              )}
            </div>
          </div>

          <div className="mt-8">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm text-muted">Overall Progress</span>
              <span className="text-2xl font-light" style={{ fontFamily: 'var(--font-display)', color: 'var(--accent-strong)' }}>
                {Math.round(overallProgress * 100)}%
              </span>
            </div>
            <ProgressBar value={overallProgress} />
            {pathData?.feasibility.message && (
              <p className="text-xs text-muted mt-4 leading-relaxed">{pathData.feasibility.message}</p>
            )}
          </div>
        </div>
      </div>

      {/* ═══ Milestone Timeline ═══ */}
      {milestones.length > 0 && (
        <div className="neu-card animate-fade-rise-d1" style={{ padding: '24px 28px' }}>
          <div className="flex items-center justify-between mb-7">
            <div className="flex items-center gap-2">
              <Flag size={16} style={{ color: 'var(--accent-warm)' }} />
              <h3 className="text-base font-semibold">Milestone Journey</h3>
            </div>
            <GlassButton size="sm" onClick={() => navigate('/path')}>
              Full Path <ArrowRight size={12} className="inline ml-1" />
            </GlassButton>
          </div>

          <div className="overflow-x-auto pb-2">
            <div className="flex items-stretch gap-0 min-w-max">
              {milestones.map((m, i) => {
                const isCompleted = m.status === 'completed';
                const isCurrent = m.status === 'current';
                return (
                  <div key={i} className="flex items-start">
                    <div className="flex flex-col items-center" style={{ width: '150px' }}>
                      {/* Node */}
                      <div
                        className={`neu-circle w-12 h-12 flex items-center justify-center mb-3 transition-all duration-300 ease-in-out ${isCurrent ? 'animate-pulse-glow' : ''}`}
                        style={{
                          boxShadow: isCompleted || isCurrent ? 'var(--shadow-in-sm)' : 'var(--shadow-out-sm)',
                          opacity: m.status === 'upcoming' ? 0.6 : 1,
                        }}
                      >
                        {isCompleted ? (
                          <Check size={17} style={{ color: 'var(--success)' }} />
                        ) : isCurrent ? (
                          <Flag size={15} style={{ color: 'var(--accent-strong)' }} />
                        ) : (
                          <Lock size={14} className="text-muted" />
                        )}
                      </div>
                      {/* Label */}
                      <p
                        className="text-xs font-semibold text-center px-2 leading-snug"
                        style={{
                          color: isCurrent ? 'var(--accent-strong)' : isCompleted ? 'var(--success)' : 'var(--muted-foreground)',
                        }}
                      >
                        {m.name}
                      </p>
                      <p className="text-[11px] text-muted mt-1 text-center">
                        {m.skillCount > 0 ? `${m.skillCount} skill${m.skillCount === 1 ? '' : 's'}` : 'Goal'}
                        {m.estimatedHours > 0 && ` · ~${m.estimatedHours}h`}
                      </p>
                    </div>
                    {/* Connector */}
                    {i < milestones.length - 1 && (
                      <div
                        className="h-1.5 mt-[22px] flex-shrink-0 rounded-full"
                        style={{
                          width: '34px',
                          background: isCompleted ? 'var(--success)' : 'var(--surface)',
                          boxShadow: isCompleted ? 'none' : 'var(--shadow-in-sm)',
                        }}
                      />
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* ═══ Secondary Grid ═══ */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-7">
        {/* Top Skill Gaps */}
        <div className="neu-card xl:col-span-2 animate-fade-rise-d2" style={{ padding: '24px 28px' }}>
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-2">
              <Brain size={16} style={{ color: 'var(--accent-strong)' }} />
              <h3 className="text-base font-semibold">Top Skill Gaps</h3>
            </div>
            <GlassButton size="sm" onClick={() => navigate('/skills')}>
              View All <ArrowRight size={12} className="inline ml-1" />
            </GlassButton>
          </div>
          <div className="space-y-5">
            {topGaps.map((g) => (
              <div key={g.skill_id} className="flex items-center gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-sm font-medium truncate">{g.skill_name}</span>
                    <span className="text-xs text-muted ml-2">
                      {g.assessed ? `${Math.round(g.current_mastery * 100)}%` : 'Unassessed'} → {Math.round(g.target_mastery * 100)}%
                    </span>
                  </div>
                  <ProgressBar value={g.current_mastery} size="sm" />
                </div>
                <Badge variant={g.priority_v2 >= 0.7 ? 'danger' : g.priority_v2 >= 0.4 ? 'warning' : 'default'}>
                  P {(g.priority_v2 * 10).toFixed(1)}
                </Badge>
              </div>
            ))}
            {topGaps.length === 0 && (
              <p className="text-muted text-sm py-4 text-center">No skill gaps identified yet.</p>
            )}
          </div>
        </div>

        {/* Next Action */}
        <div className="neu-card animate-fade-rise-d2" style={{ padding: '24px 28px' }}>
          <div className="flex items-center gap-2 mb-5">
            <Target size={16} style={{ color: 'var(--accent-warm)' }} />
            <h3 className="text-base font-semibold">Next Step</h3>
          </div>
          {nextRec ? (
            <div>
              <p className="text-sm font-medium mb-3">{nextRec.title}</p>
              <div className="flex flex-wrap gap-1.5 mb-5">
                <Badge>{nextRec.resource_type}</Badge>
                {nextRec.provider && <Badge variant="accent">{nextRec.provider}</Badge>}
              </div>
              <GlassButton variant="accent" size="sm" onClick={() => navigate('/recommendations')}>
                View Recommendations
              </GlassButton>
            </div>
          ) : (
            <div>
              <p className="text-sm text-muted mb-4">Generate your learning path to get started.</p>
              <GlassButton variant="accent" size="sm" onClick={() => navigate('/path')}>
                Go to Path
              </GlassButton>
            </div>
          )}
        </div>

        {/* Path Status */}
        <div className="neu-card animate-fade-rise-d3" style={{ padding: '24px 28px' }}>
          <div className="flex items-center gap-2 mb-5">
            <Route size={16} style={{ color: 'var(--accent-strong)' }} />
            <h3 className="text-base font-semibold">Learning Path</h3>
          </div>
          {pathData ? (
            <div className="space-y-3">
              <div className="flex justify-between text-sm">
                <span className="text-muted">Units</span>
                <span className="font-medium">{pathData.unit_count}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-muted">Milestones</span>
                <span className="font-medium">{pathData.milestone_count}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-muted">Est. Hours</span>
                <span className="font-medium">{Math.round(pathData.feasibility.estimated_hours)}h</span>
              </div>
              <GlassButton size="sm" className="w-full mt-3" onClick={() => navigate('/path')}>
                View Path <ArrowRight size={12} className="inline ml-1" />
              </GlassButton>
            </div>
          ) : (
            <div>
              <p className="text-sm text-muted mb-4">No learning path generated yet.</p>
              <GlassButton variant="accent" size="sm" onClick={() => navigate('/path')}>
                Generate Path
              </GlassButton>
            </div>
          )}
        </div>

        {/* Domain Insights CTA */}
        <div className="neu-card flex flex-col justify-between animate-fade-rise-d3" style={{ padding: '24px 28px' }}>
          <div>
            <div className="flex items-center gap-2 mb-3">
              <Star size={16} style={{ color: 'var(--accent-warm)' }} />
              <h3 className="text-base font-semibold">Domain Insights</h3>
            </div>
            <p className="text-sm text-muted mb-5">
              Meet the leaders of your field and discover adjacent industries where your skills apply.
            </p>
          </div>
          <GlassButton variant="warm" size="sm" onClick={() => navigate('/insights')}>
            Explore Your Domain
          </GlassButton>
        </div>

        {/* AI Guide CTA */}
        <div className="neu-card xl:col-span-2 flex flex-col sm:flex-row sm:items-center justify-between gap-4 animate-fade-rise-d4" style={{ padding: '24px 28px' }}>
          <div>
            <div className="flex items-center gap-2 mb-2">
              <MessageCircle size={16} style={{ color: 'var(--accent-strong)' }} />
              <h3 className="text-base font-semibold">AI Tutor</h3>
            </div>
            <p className="text-sm text-muted">
              Ask your personal tutor to explain concepts, review progress, or plan next steps.
            </p>
          </div>
          <GlassButton variant="accent" onClick={() => navigate('/guide')}>
            Ask PathForge <ArrowRight size={13} className="inline ml-1" />
          </GlassButton>
        </div>
      </div>
    </div>
  );
}
