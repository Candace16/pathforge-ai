import { useLearner } from '../contexts/LearnerContext';
import { useApi, useLazyApi } from '../hooks/useApi';
import { getCurrentPath, createLearningPath, getPathVersions } from '../api/paths';
import { generateAssessment } from '../api/assessments';
import { LoadingState, ErrorState, EmptyState, Badge, FeasibilityBadge, GlassButton, Modal } from '../components/ui';
import type { PathUnit } from '../types';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Route, Check, ArrowRight, Play, BookOpen, ClipboardCheck, Flag, Clock, Sparkles, History, ExternalLink, Info, Brain } from 'lucide-react';

function getUnitIcon(itemType: string) {
  switch (itemType) {
    case 'resource': return BookOpen;
    case 'assessment': return ClipboardCheck;
    case 'milestone': return Flag;
    case 'project': return Play;
    default: return BookOpen;
  }
}

function groupByMilestone(units: PathUnit[]): { milestone: PathUnit | null; items: PathUnit[] }[] {
  const groups: { milestone: PathUnit | null; items: PathUnit[] }[] = [];
  let current: { milestone: PathUnit | null; items: PathUnit[] } = { milestone: null, items: [] };

  for (const u of units) {
    if (u.is_milestone) {
      if (current.items.length > 0 || current.milestone) {
        groups.push(current);
      }
      current = { milestone: u, items: [] };
    } else {
      current.items.push(u);
    }
  }
  if (current.items.length > 0 || current.milestone) {
    groups.push(current);
  }
  return groups;
}

export default function LearningPath() {
  const { learnerId } = useLearner();
  const navigate = useNavigate();
  const [selectedUnit, setSelectedUnit] = useState<PathUnit | null>(null);
  const [showVersions, setShowVersions] = useState(false);
  const [miniLoadingGroup, setMiniLoadingGroup] = useState<number | null>(null);
  const [miniError, setMiniError] = useState<string | null>(null);

  const { data: path, loading, error, refetch } = useApi(
    () => getCurrentPath(learnerId!),
    [learnerId]
  );

  const versions = useApi(
    () => getPathVersions(learnerId!),
    [learnerId]
  );

  const generate = useLazyApi(createLearningPath);

  const handleGenerate = async () => {
    await generate.execute(learnerId!);
    refetch();
  };

  /** Navigate based on unit type — resources open their URL, skills go to
      Skill Intelligence, assessments go to the Assessment page. */
  const handleUnitOpen = (unit: PathUnit) => {
    if (unit.item_type === 'assessment') {
      navigate('/assessments');
      return;
    }
    if ((unit.item_type === 'resource' || unit.item_type === 'project')) {
      if (unit.url) {
        window.open(unit.url, '_blank', 'noopener,noreferrer');
        return;
      }
      if (unit.resource_id) {
        navigate(`/learn/${unit.resource_id}`);
        return;
      }
    }
    if (unit.skill_id) {
      navigate('/skills');
      return;
    }
    setSelectedUnit(unit);
  };

  /** Generate a 4-question mini-assessment for a phase's first skill. */
  const handleMiniAssessment = async (groupIndex: number, items: PathUnit[]) => {
    const skillName = items.find((u) => u.skill_name)?.skill_name;
    if (!skillName) return;
    setMiniLoadingGroup(groupIndex);
    setMiniError(null);
    try {
      const detail = await generateAssessment({
        skill_name: skillName,
        question_count: 4,
        mini: true,
        title: `Checkpoint: ${skillName}`,
      });
      navigate('/assessments', { state: { autoStartId: detail.id } });
    } catch (e) {
      setMiniError(e instanceof Error ? e.message : 'Could not generate checkpoint quiz.');
    } finally {
      setMiniLoadingGroup(null);
    }
  };

  if (loading) {
    return <LoadingState message="Building your learning path — this can take a few seconds..." />;
  }

  if (error && (error.includes('404') || error.includes('No learning path'))) {
    return (
      <div className="max-w-2xl mx-auto text-center py-20 animate-fade-rise">
        <div className="neu-circle w-20 h-20 mx-auto mb-8 flex items-center justify-center" style={{ borderRadius: '20px' }}>
          <Route size={32} style={{ color: 'var(--accent)' }} />
        </div>
        <h1 className="text-3xl mb-4" style={{ fontFamily: 'var(--font-display)' }}>
          No Learning Path Yet
        </h1>
        <p className="text-muted mb-10 max-w-md mx-auto">
          PathForge will analyze your skills, goals, and prerequisites to generate a personalized learning journey.
        </p>
        <GlassButton variant="accent" size="lg" onClick={handleGenerate} disabled={generate.loading}>
          {generate.loading ? 'Generating (this may take a moment)...' : 'Generate My Path'}
          <Sparkles size={14} className="inline ml-2" />
        </GlassButton>
        {generate.error && <p className="text-danger text-sm mt-4">{generate.error}</p>}
      </div>
    );
  }

  if (error) return <ErrorState message={error} onRetry={refetch} />;
  if (!path) return <EmptyState icon="🗺️" title="No path data" />;

  const groups = groupByMilestone(path.units);

  return (
    <div className="max-w-4xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between mb-8 gap-4 animate-fade-rise">
        <div>
          <h1 className="text-3xl mb-2" style={{ fontFamily: 'var(--font-display)' }}>
            Learning Path
          </h1>
          <div className="flex items-center gap-3 text-sm text-muted flex-wrap">
            <span>{path.goal_title}</span>
            <span>•</span>
            <span>v{path.version}</span>
            <FeasibilityBadge status={path.feasibility.status} />
          </div>
        </div>
        <div className="flex gap-3">
          <GlassButton size="sm" onClick={() => setShowVersions(true)}>
            <History size={12} className="inline mr-1" /> Versions
          </GlassButton>
          <GlassButton size="sm" variant="accent" onClick={handleGenerate} disabled={generate.loading}>
            {generate.loading ? 'Regenerating...' : 'Regenerate'}
          </GlassButton>
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-10 animate-fade-rise-d1">
        {[
          { label: 'Est. Hours', value: `${Math.round(path.feasibility.estimated_hours)}h`, icon: Clock },
          { label: 'Est. Weeks', value: `${Math.round(path.feasibility.estimated_weeks)}w`, icon: Clock },
          { label: 'Units', value: path.unit_count, icon: BookOpen },
          { label: 'Milestones', value: path.milestone_count, icon: Flag },
        ].map((s) => (
          <div key={s.label} className="neu-card text-center" style={{ padding: '16px 20px' }}>
            <s.icon size={14} className="mx-auto mb-1.5" style={{ color: 'var(--accent)' }} />
            <p className="text-xl font-light" style={{ fontFamily: 'var(--font-display)' }}>{s.value}</p>
            <p className="text-xs text-muted">{s.label}</p>
          </div>
        ))}
      </div>

      {/* Skills Overview */}
      <div className="flex flex-wrap gap-2 mb-10 animate-fade-rise-d1">
        {path.skills_mastered.map((s) => (
          <Badge key={s} variant="success"><Check size={10} className="mr-1" />{s}</Badge>
        ))}
        {path.skills_learning.map((s) => (
          <Badge key={s} variant="accent"><ArrowRight size={10} className="mr-1" />{s}</Badge>
        ))}
        {path.skills_unavailable.map((s) => (
          <Badge key={s}>{s}</Badge>
        ))}
      </div>

      {miniError && <p className="text-danger text-sm mb-4">{miniError}</p>}

      {/* Journey Roadmap */}
      <div className="relative animate-fade-rise-d2">
        {/* Vertical line */}
        <div
          className="absolute left-6 top-0 bottom-0 w-px"
          style={{ background: 'linear-gradient(180deg, var(--accent), var(--accent-warm), var(--neu-dark))' }}
        />

        <div className="space-y-8">
          {groups.map((group, gi) => (
            <div key={gi} className="space-y-4">
              {/* Milestone header */}
              {group.milestone && (
                <div className="relative flex items-center gap-4 py-5 animate-node-reveal" style={{ animationDelay: `${gi * 0.1}s` }}>
                  <div
                    className="neu-circle w-12 h-12 rounded-[14px] flex items-center justify-center flex-shrink-0 z-10"
                    style={{ borderRadius: '14px' }}
                  >
                    <Flag size={18} style={{ color: 'var(--accent-warm)' }} />
                  </div>
                  <div>
                    <h3 className="text-lg font-medium" style={{ fontFamily: 'var(--font-display)' }}>
                      {group.milestone.resource_title || group.milestone.skill_name || `Milestone ${gi + 1}`}
                    </h3>
                    <p className="text-xs text-muted mt-0.5">{group.milestone.rationale}</p>
                  </div>
                </div>
              )}

              {/* Items */}
              {group.items.map((unit) => {
                const Icon = getUnitIcon(unit.item_type);
                const isOpenable = unit.item_type === 'assessment'
                  || unit.url
                  || unit.resource_id
                  || unit.skill_id;

                return (
                  <div
                    key={unit.sequence}
                    className="relative flex items-start gap-6 py-5 pl-0 pr-6 w-full text-left hover:bg-black/[0.03] rounded-[16px] transition-all duration-300 ease-in-out cursor-pointer group"
                    onClick={() => handleUnitOpen(unit)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => e.key === 'Enter' && handleUnitOpen(unit)}
                  >
                    {/* Node */}
                    <div
                      className="w-12 h-12 rounded-[14px] flex items-center justify-center flex-shrink-0 z-10 transition-all group-hover:scale-105"
                      style={{ background: 'var(--surface)', boxShadow: 'var(--shadow-out-sm)' }}
                    >
                      <Icon size={16} className="text-muted" />
                    </div>

                    {/* Content */}
                    <div className="flex-1 min-w-0 pt-1">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <h4 className="text-base font-medium flex items-center gap-2 text-foreground/90">
                            {unit.resource_title || unit.skill_name || `Unit ${unit.sequence}`}
                            {unit.url && <ExternalLink size={11} className="text-accent opacity-0 group-hover:opacity-100 transition-opacity" />}
                          </h4>
                          <div className="flex flex-wrap gap-2 mt-2">
                            <Badge>{unit.item_type}</Badge>
                            {unit.skill_name && <Badge variant="accent">{unit.skill_name}</Badge>}
                            {unit.estimated_hours != null && <Badge><Clock size={10} className="mr-0.5" />{unit.estimated_hours}h</Badge>}
                          </div>
                        </div>
                        <div className="flex items-center gap-2 flex-shrink-0">
                          <button
                            onClick={(e) => { e.stopPropagation(); setSelectedUnit(unit); }}
                            className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-black/[0.05] transition-colors duration-300 cursor-pointer"
                            aria-label="Unit details"
                            title="Details"
                          >
                            <Info size={13} className="text-muted" />
                          </button>
                          {isOpenable && (
                            <ArrowRight size={14} className="text-muted opacity-0 group-hover:opacity-100 transition-opacity" />
                          )}
                        </div>
                      </div>

                      {unit.rationale && (
                        <p className="text-xs text-muted mt-2 line-clamp-2">{unit.rationale}</p>
                      )}

                      {unit.covers_additional_skills.length > 0 && (
                        <div className="flex flex-wrap gap-1 mt-2">
                          {unit.covers_additional_skills.map((s) => (
                            <span key={s} className="text-xs px-2 py-0.5 rounded-full" style={{ background: 'var(--accent-soft)', color: 'var(--accent-strong)' }}>
                              +{s}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}

              {/* Check-your-understanding checkpoint after each phase */}
              {group.items.some((u) => u.skill_name) && (
                <div className="relative flex items-center gap-4 py-4 pl-16 mt-2">
                  <GlassButton
                    size="sm"
                    onClick={() => handleMiniAssessment(gi, group.items)}
                    disabled={miniLoadingGroup !== null}
                  >
                    <Brain size={12} className="inline mr-1.5" />
                    {miniLoadingGroup === gi ? 'Generating checkpoint quiz...' : 'Check Your Understanding'}
                  </GlassButton>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Feasibility Message */}
      <div className="neu-card mt-10 animate-fade-rise-d3" style={{ padding: '20px 24px' }}>
        <p className="text-sm text-muted">{path.feasibility.message}</p>
      </div>

      {/* Unit Detail Modal */}
      <Modal open={!!selectedUnit} onClose={() => setSelectedUnit(null)} title={selectedUnit?.resource_title || selectedUnit?.skill_name || 'Unit Detail'}>
        {selectedUnit && (
          <div className="space-y-5">
            <div className="flex flex-wrap gap-2">
              <Badge>{selectedUnit.item_type}</Badge>
              {selectedUnit.skill_name && <Badge variant="accent">{selectedUnit.skill_name}</Badge>}
              {selectedUnit.estimated_hours != null && <Badge><Clock size={10} className="mr-0.5" />{selectedUnit.estimated_hours}h</Badge>}
            </div>
            {selectedUnit.url && (
              <a href={selectedUnit.url} target="_blank" rel="noopener noreferrer">
                <GlassButton variant="accent">
                  Open Resource <ExternalLink size={13} className="inline ml-2" />
                </GlassButton>
              </a>
            )}
            {selectedUnit.rationale && (
              <div className="neu-inset p-4 rounded-[14px]">
                <p className="text-xs text-muted mb-1">Rationale</p>
                <p className="text-sm">{selectedUnit.rationale}</p>
              </div>
            )}
            {selectedUnit.recommendation_reasons && selectedUnit.recommendation_reasons.length > 0 && (
              <div>
                <p className="text-xs text-muted mb-2">Recommendation Reasons</p>
                <ul className="space-y-1.5">
                  {selectedUnit.recommendation_reasons.map((r, i) => (
                    <li key={i} className="text-sm text-muted">• {r}</li>
                  ))}
                </ul>
              </div>
            )}
            {selectedUnit.covers_additional_skills.length > 0 && (
              <div>
                <p className="text-xs text-muted mb-2">Also Covers</p>
                <div className="flex flex-wrap gap-1.5">
                  {selectedUnit.covers_additional_skills.map((s) => (
                    <Badge key={s} variant="accent">{s}</Badge>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Versions Modal */}
      <Modal open={showVersions} onClose={() => setShowVersions(false)} title="Path Versions">
        <div className="space-y-2.5">
          {versions.data?.map((v) => (
            <div
              key={v.path_id}
              className="flex items-center justify-between p-4 rounded-[14px]"
              style={{ background: v.status === 'active' ? 'var(--accent-soft)' : 'var(--surface)', boxShadow: 'var(--shadow-in-sm)' }}
            >
              <div>
                <span className="text-sm font-medium">Version {v.version}</span>
                <span className="text-xs text-muted ml-2">{new Date(v.created_at).toLocaleDateString()}</span>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant={v.status === 'active' ? 'success' : 'default'}>{v.status}</Badge>
                <span className="text-xs text-muted">{v.unit_count} units</span>
              </div>
            </div>
          )) || <p className="text-muted text-sm">No versions found.</p>}
        </div>
      </Modal>
    </div>
  );
}
