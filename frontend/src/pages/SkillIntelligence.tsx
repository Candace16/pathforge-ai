import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useLearner } from '../contexts/LearnerContext';
import { useApi } from '../hooks/useApi';
import { getLearnerSkillGaps } from '../api/learners';
import { getSkillPrerequisites, getSkillDependents } from '../api/skills';
import { LoadingState, ErrorState, EmptyState, Badge, PriorityBadge, ProgressBar, Drawer, GlassButton } from '../components/ui';
import type { SkillGap } from '../types';
import { Brain, ArrowDown, Info, Shield, Zap, ClipboardCheck } from 'lucide-react';

/**
 * Safely extract a display name from a prerequisite entry.
 * The API returns skill UUIDs; older versions may return objects.
 * Never renders "[object Object]" or raw UUIDs.
 */
function prereqDisplayName(entry: unknown, skillMap: Record<string, SkillGap>): { name: string; gap: SkillGap | null } {
  if (typeof entry === 'string') {
    const gap = skillMap[entry] || null;
    if (gap) return { name: gap.skill_name, gap };
    // UUID with no matching gap — labelled generically, not raw
    const looksLikeUuid = /^[0-9a-f-]{32,36}$/i.test(entry);
    return { name: looksLikeUuid ? 'Foundational skill (outside your goal)' : entry, gap: null };
  }
  if (entry && typeof entry === 'object') {
    const obj = entry as Record<string, unknown>;
    const name = (obj.name || obj.skill_name || obj.title) as string | undefined;
    const id = obj.skill_id as string | undefined;
    const gap = id ? skillMap[id] || null : null;
    return { name: name || gap?.skill_name || 'Related skill', gap };
  }
  return { name: 'Related skill', gap: null };
}

function prereqStatus(gap: SkillGap | null): { icon: string; label: string; color: string } {
  if (!gap) return { icon: '⬜', label: 'Not started', color: 'var(--muted-foreground)' };
  if (gap.current_mastery >= gap.target_mastery) return { icon: '✅', label: 'Mastered', color: 'var(--success)' };
  if (gap.current_mastery > 0) return { icon: '🔄', label: 'In progress', color: 'var(--accent)' };
  return { icon: '⬜', label: 'Not started', color: 'var(--muted-foreground)' };
}

export default function SkillIntelligence() {
  const { learnerId } = useLearner();
  const navigate = useNavigate();
  const [selectedSkill, setSelectedSkill] = useState<SkillGap | null>(null);
  const [prereqs, setPrereqs] = useState<string[]>([]);
  const [dependents, setDependents] = useState<string[]>([]);

  const { data, loading, error, refetch } = useApi(
    () => getLearnerSkillGaps(learnerId!),
    [learnerId]
  );

  const handleSkillClick = async (skill: SkillGap) => {
    setSelectedSkill(skill);
    try {
      const [p, d] = await Promise.all([
        getSkillPrerequisites(skill.skill_id),
        getSkillDependents(skill.skill_id),
      ]);
      setPrereqs(Array.isArray(p) ? p : []);
      setDependents(Array.isArray(d) ? d : []);
    } catch {
      setPrereqs([]);
      setDependents([]);
    }
  };

  if (loading) return <LoadingState message="Analyzing your skills..." />;
  if (error) return <ErrorState message={error} onRetry={refetch} />;
  if (!data || data.skill_gaps.length === 0) {
    return <EmptyState icon="🧠" title="No skill gaps identified" description="Set a goal to see your skill analysis." />;
  }

  const gaps = data.skill_gaps;

  // Build prerequisite chain visualization
  const skillMap = Object.fromEntries(gaps.map((g) => [g.skill_id, g]));

  return (
    <div className="max-w-6xl mx-auto">
      <div className="mb-8 animate-fade-rise">
        <h1 className="text-3xl mb-2" style={{ fontFamily: 'var(--font-display)' }}>
          Skill Intelligence
        </h1>
        <p className="text-muted text-sm">
          {gaps.length} skill gaps identified for{' '}
          <span className="text-accent">{data.goal?.target_role || data.goal?.title}</span>
        </p>
      </div>

      {/* Skill Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5 stagger-children">
        {gaps.map((g) => {
          const gapPct = Math.round(g.gap * 100);
          const statusColor = !g.assessed
            ? 'var(--muted-foreground)'
            : g.knowledge_status === 'proficient' ? 'var(--success)'
            : g.knowledge_status === 'developing' ? 'var(--accent)'
            : g.knowledge_status === 'learning' ? 'var(--warning)'
            : 'var(--accent)';

          return (
            <button
              key={g.skill_id}
              onClick={() => handleSkillClick(g)}
              className="neu-card text-left cursor-pointer"
              style={{ padding: '20px 24px' }}
            >
              <div className="flex items-start justify-between mb-4 gap-3">
                <div>
                  <h3 className="text-base font-medium mb-2">{g.skill_name}</h3>
                  <div className="flex gap-1.5 flex-wrap">
                    <PriorityBadge priority={g.priority_v2} />
                    {!g.assessed && <Badge>Unassessed</Badge>}
                  </div>
                </div>
                <div className="text-right flex-shrink-0">
                  <span className="text-2xl font-light" style={{ fontFamily: 'var(--font-display)', color: statusColor }}>
                    {gapPct}%
                  </span>
                  <span className="block text-xs text-muted">gap</span>
                </div>
              </div>

              {/* Mastery bar */}
              <div className="mb-4">
                <div className="flex justify-between text-xs text-muted mb-1.5">
                  <span>{g.assessed ? `Current: ${Math.round(g.current_mastery * 100)}%` : 'Not yet assessed'}</span>
                  <span>Target: {Math.round(g.target_mastery * 100)}%</span>
                </div>
                <div className="relative">
                  <ProgressBar value={g.current_mastery} size="sm" />
                  <div
                    className="absolute top-0 h-1.5 w-0.5"
                    style={{ left: `${g.target_mastery * 100}%`, background: 'var(--accent-warm)' }}
                  />
                </div>
              </div>

              {/* Metrics — importance emphasized, confidence de-emphasized */}
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="neu-inset text-center p-2.5 rounded-[10px]">
                  <span className="text-muted block mb-0.5">Importance</span>
                  <span>{(g.importance * 100).toFixed(0)}%</span>
                </div>
                <div className="neu-inset text-center p-2.5 rounded-[10px]">
                  <span className="text-muted block mb-0.5">Confidence</span>
                  {g.assessed ? (
                    <span>{(g.confidence * 100).toFixed(0)}%</span>
                  ) : (
                    <span className="text-muted">Unassessed</span>
                  )}
                </div>
              </div>

              {!g.assessed && (
                <div className="mt-4 pt-4" style={{ borderTop: '1px solid var(--border-light)' }}>
                  <span
                    role="link"
                    className="text-xs inline-flex items-center gap-1.5 text-accent hover:underline"
                    onClick={(e) => { e.stopPropagation(); navigate('/assessments'); }}
                  >
                    <ClipboardCheck size={12} /> Take Assessment
                  </span>
                </div>
              )}
            </button>
          );
        })}
      </div>

      {/* Prerequisite Chain Visualization */}
      <div className="mt-10 neu-card animate-fade-rise-d2" style={{ padding: '24px 28px' }}>
        <div className="flex items-center gap-2 mb-6">
          <ArrowDown size={16} style={{ color: 'var(--accent)' }} />
          <h3 className="text-lg" style={{ fontFamily: 'var(--font-display)' }}>Prerequisite Chain</h3>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {gaps
            .slice()
            .sort((a, b) => b.prerequisite_impact - a.prerequisite_impact)
            .map((g, i) => (
              <div key={g.skill_id} className="flex items-center gap-2">
                <div
                  className="px-4 py-2.5 rounded-[14px] text-sm cursor-pointer hover:scale-[1.02] transition-transform"
                  style={{
                    background: g.current_mastery >= g.target_mastery ? 'var(--success-soft)' : 'var(--surface)',
                    boxShadow: g.current_mastery >= g.target_mastery ? 'var(--shadow-in-sm)' : 'var(--shadow-out-sm)',
                  }}
                  onClick={() => handleSkillClick(g)}
                >
                  {g.skill_name}
                  <span className="block text-xs text-muted">
                    {g.assessed ? `${Math.round(g.current_mastery * 100)}%` : 'Unassessed'}
                  </span>
                </div>
                {i < gaps.length - 1 && (
                  <ArrowDown size={14} className="text-muted" style={{ transform: 'rotate(-90deg)' }} />
                )}
              </div>
            ))}
        </div>
      </div>

      {/* Skill Detail Drawer */}
      <Drawer
        open={!!selectedSkill}
        onClose={() => setSelectedSkill(null)}
        title={selectedSkill?.skill_name}
      >
        {selectedSkill && (
          <div className="space-y-6">
            {/* Unassessed callout */}
            {!selectedSkill.assessed && (
              <div className="neu-inset" style={{ padding: '16px 20px', borderRadius: '16px' }}>
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <Badge>Unassessed</Badge>
                    <p className="text-xs text-muted mt-2">
                      This skill hasn't been assessed yet — take a quick quiz to establish your real mastery.
                    </p>
                  </div>
                  <GlassButton variant="accent" size="sm" onClick={() => navigate('/assessments')}>
                    Take Assessment
                  </GlassButton>
                </div>
              </div>
            )}

            {/* Mastery Detail */}
            <div>
              <h4 className="text-sm text-muted mb-3 flex items-center gap-1.5">
                <Brain size={14} /> Mastery Analysis
              </h4>
              <div className="space-y-3">
                <div className="flex justify-between">
                  <span className="text-sm">Current Mastery</span>
                  <span className="text-accent">
                    {selectedSkill.assessed ? `${Math.round(selectedSkill.current_mastery * 100)}%` : 'Unassessed'}
                  </span>
                </div>
                <ProgressBar value={selectedSkill.current_mastery} />
                <div className="flex justify-between">
                  <span className="text-sm">Target Mastery</span>
                  <span className="text-warm">{Math.round(selectedSkill.target_mastery * 100)}%</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-sm">Gap</span>
                  <span className="text-danger">{Math.round(selectedSkill.gap * 100)}%</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-sm">Confidence</span>
                  <span>
                    {selectedSkill.assessed ? `${Math.round(selectedSkill.confidence * 100)}%` : '—'}
                  </span>
                </div>
              </div>
            </div>

            {/* Priority Explanation */}
            <div className="neu-inset" style={{ padding: '16px 20px', borderRadius: '16px' }}>
              <h4 className="text-sm text-muted mb-2 flex items-center gap-1.5">
                <Info size={14} /> Why This Priority?
              </h4>
              <p className="text-sm mb-2">
                Priority Score: <span className="text-accent font-medium">{(selectedSkill.priority_v2 * 10).toFixed(2)}</span>
              </p>
              <ul className="text-xs text-muted space-y-1.5">
                <li>• Importance to role: {(selectedSkill.importance * 100).toFixed(0)}%</li>
                <li>• Prerequisite impact: {(selectedSkill.prerequisite_impact * 100).toFixed(0)}%</li>
                <li>• Gap severity: {(selectedSkill.gap * 100).toFixed(0)}%</li>
                {selectedSkill.impacting_downstream_skills.length > 0 && (
                  <li>• Blocks {selectedSkill.impacting_downstream_skills.length} downstream skill(s): {selectedSkill.impacting_downstream_skills.join(', ')}</li>
                )}
              </ul>
            </div>

            {/* Prerequisites */}
            <div>
              <h4 className="text-sm text-muted mb-3 flex items-center gap-1.5">
                <Shield size={14} /> Prerequisites
              </h4>
              {prereqs.length === 0 ? (
                <p className="text-xs text-muted px-1">
                  No prerequisites — this is a foundational skill you can start right away.
                </p>
              ) : (
                <div className="space-y-2">
                  {prereqs.map((p, idx) => {
                    const { name, gap } = prereqDisplayName(p, skillMap);
                    const status = prereqStatus(gap);
                    return (
                      <div
                        key={typeof p === 'string' ? p : idx}
                        className="flex items-center justify-between text-sm px-4 py-3 rounded-[14px]"
                        style={{ background: 'var(--surface)', boxShadow: 'var(--shadow-in-sm)' }}
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <span aria-hidden>{status.icon}</span>
                          <span className="truncate">{name}</span>
                        </div>
                        <div className="flex items-center gap-3 flex-shrink-0">
                          {gap && (
                            <span className="text-xs text-muted">
                              {gap.assessed ? `${Math.round(gap.current_mastery * 100)}%` : 'Unassessed'}
                            </span>
                          )}
                          <span className="text-xs" style={{ color: status.color }}>{status.label}</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Dependents */}
            {dependents.length > 0 && (
              <div>
                <h4 className="text-sm text-muted mb-3 flex items-center gap-1.5">
                  <Zap size={14} /> Enables
                </h4>
                <div className="space-y-2">
                  {dependents.map((d, idx) => {
                    const { name, gap } = prereqDisplayName(d, skillMap);
                    return (
                      <div
                        key={typeof d === 'string' ? d : idx}
                        className="flex items-center justify-between text-sm px-4 py-3 rounded-[14px]"
                        style={{ background: 'var(--surface)', boxShadow: 'var(--shadow-in-sm)' }}
                      >
                        <span className="truncate">{name}</span>
                        {gap && (
                          <span className="text-xs text-muted flex-shrink-0">
                            {gap.assessed ? `${Math.round(gap.current_mastery * 100)}%` : 'Unassessed'}
                          </span>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </Drawer>
    </div>
  );
}
