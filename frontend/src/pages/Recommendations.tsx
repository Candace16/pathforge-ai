import { useState, useEffect } from 'react';
import { useLearner } from '../contexts/LearnerContext';
import { useApi } from '../hooks/useApi';
import { getLearnerRecommendations } from '../api/recommendations';
import { LoadingState, ErrorState, EmptyState, Badge, GlassButton, Drawer, ProgressBar } from '../components/ui';
import type { RecommendedResource, RecommendationsResponse } from '../types';
import { Star, Clock, BarChart3, Sparkles, BookOpen, Video, Code, FileText, Check } from 'lucide-react';

const TYPE_ICONS: Record<string, typeof BookOpen> = {
  course: BookOpen,
  video: Video,
  tutorial: Code,
  project: Code,
  article: FileText,
  documentation: FileText,
  book: BookOpen,
};

export default function Recommendations() {
  const { learnerId } = useLearner();
  const [mode, setMode] = useState<'hybrid' | 'baseline'>('hybrid');
  const [selected, setSelected] = useState<RecommendedResource | null>(null);
  const [picked, setPicked] = useState<Set<string>>(new Set());

  // Persist "added to my plan" selections locally
  const storageKey = `pathforge_selected_resources_${learnerId}`;
  useEffect(() => {
    try {
      const raw = localStorage.getItem(storageKey);
      if (raw) setPicked(new Set(JSON.parse(raw) as string[]));
    } catch { /* ignore corrupt storage */ }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [storageKey]);

  const togglePick = (resourceId: string) => {
    setPicked((prev) => {
      const next = new Set(prev);
      if (next.has(resourceId)) next.delete(resourceId);
      else next.add(resourceId);
      try {
        localStorage.setItem(storageKey, JSON.stringify([...next]));
      } catch { /* storage full/unavailable */ }
      return next;
    });
  };

  const { data, loading, error, refetch } = useApi(
    () => getLearnerRecommendations(learnerId!, 8, 3, mode),
    [learnerId, mode]
  );

  if (loading) return <LoadingState message="Finding your best resources..." />;
  if (error) return <ErrorState message={error} onRetry={refetch} />;
  if (!data || data.length === 0) {
    return <EmptyState icon="⭐" title="No recommendations yet" description="Complete your skill analysis to receive personalized recommendations." />;
  }

  const pickedCount = picked.size;

  return (
    <div className="max-w-6xl mx-auto">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between mb-9 gap-4 animate-fade-rise">
        <div>
          <h1 className="text-3xl mb-2" style={{ fontFamily: 'var(--font-display)' }}>
            Recommendations
          </h1>
          <p className="text-muted text-sm">Personalized resources ranked for your learning path</p>
        </div>
        <div className="flex items-center gap-3 flex-wrap">
          {pickedCount > 0 && (
            <Badge variant="accent">
              <Check size={10} className="mr-1" /> {pickedCount} resource{pickedCount === 1 ? '' : 's'} selected
            </Badge>
          )}
          <GlassButton
            size="sm"
            variant={mode === 'hybrid' ? 'accent' : 'ghost'}
            onClick={() => setMode('hybrid')}
            className={mode === 'hybrid' ? 'neu-pressed' : ''}
          >
            <Sparkles size={12} className="inline mr-1" /> Smart Ranking
          </GlassButton>
          <GlassButton
            size="sm"
            variant={mode === 'baseline' ? 'accent' : 'ghost'}
            onClick={() => setMode('baseline')}
          >
            Baseline
          </GlassButton>
        </div>
      </div>

      {/* Grouped by target skill */}
      <div className="space-y-14 stagger-children">
        {data.map((group: RecommendationsResponse) => (
          <div key={group.target_skill.skill_id}>
            <div className="flex items-center gap-4 mb-6">
              <div className="neu-raised-sm w-11 h-11 rounded-[14px] flex items-center justify-center">
                <Star size={16} style={{ color: 'var(--accent-strong)' }} />
              </div>
              <div>
                <h2 className="text-lg" style={{ fontFamily: 'var(--font-display)' }}>{group.target_skill.skill_name}</h2>
                {group.target_skill.priority_v2 != null && (
                  <span className="text-xs text-muted">Priority: {(group.target_skill.priority_v2 * 10).toFixed(1)}</span>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-7">
              {group.recommendations.map((rec) => {
                const Icon = TYPE_ICONS[rec.resource_type.toLowerCase()] || BookOpen;
                const isPicked = picked.has(rec.resource_id);

                return (
                  <div
                    key={rec.resource_id}
                    className={`neu-card text-left cursor-pointer relative ${isPicked ? 'card-selected' : ''}`}
                    style={{ padding: '22px 24px' }}
                    onClick={() => setSelected(rec)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => e.key === 'Enter' && setSelected(rec)}
                  >
                    {/* Selection tick */}
                    <button
                      onClick={(e) => { e.stopPropagation(); togglePick(rec.resource_id); }}
                      className="absolute top-4 right-4 w-7 h-7 rounded-[9px] flex items-center justify-center transition-all duration-300 ease-in-out cursor-pointer"
                      style={{
                        background: isPicked ? 'var(--accent)' : 'var(--surface)',
                        boxShadow: isPicked ? 'var(--shadow-in-sm)' : 'var(--shadow-out-sm)',
                      }}
                      aria-label={isPicked ? 'Remove from my plan' : 'Add to my plan'}
                      title={isPicked ? 'Remove from my plan' : 'Add to my plan'}
                    >
                      {isPicked && <Check size={14} color="#ffffff" />}
                    </button>

                    <div className="flex items-center gap-3 mb-4 pr-9">
                      <div className="neu-inset w-8 h-8 rounded-[10px] flex items-center justify-center flex-shrink-0">
                        <Icon size={13} className="text-muted" />
                      </div>
                      <div>
                        <span className="text-sm font-semibold" style={{ color: 'var(--accent-strong)' }}>
                          {(rec.score * 100).toFixed(0)}
                        </span>
                        <span className="text-xs text-muted ml-1">match</span>
                      </div>
                    </div>

                    <h4 className="text-sm font-semibold mb-3 line-clamp-2 pr-4 leading-snug">{rec.title}</h4>

                    <div className="flex flex-wrap gap-1.5 mb-1">
                      <Badge>{rec.resource_type}</Badge>
                      {rec.provider && <Badge variant="accent">{rec.provider}</Badge>}
                      {rec.estimated_hours != null && (
                        <Badge>
                          <Clock size={10} className="mr-1" />{rec.estimated_hours}h
                        </Badge>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {/* Resource Detail Drawer */}
      <Drawer open={!!selected} onClose={() => setSelected(null)} title={selected?.title}>
        {selected && (
          <div className="space-y-7">
            <div className="flex flex-wrap gap-2">
              <Badge>{selected.resource_type}</Badge>
              {selected.provider && <Badge variant="accent">{selected.provider}</Badge>}
              {selected.estimated_hours != null && <Badge><Clock size={10} className="mr-1" />{selected.estimated_hours}h</Badge>}
              {selected.difficulty != null && <Badge>Difficulty: {(selected.difficulty * 100).toFixed(0)}%</Badge>}
            </div>

            {/* Primary action */}
            <GlassButton
              size="lg"
              variant={picked.has(selected.resource_id) ? 'accent' : 'default'}
              onClick={() => togglePick(selected.resource_id)}
              className={picked.has(selected.resource_id) ? 'neu-pressed' : ''}
            >
              <Check size={14} className="inline mr-1.5" />
              {picked.has(selected.resource_id) ? 'Added to Plan' : 'Add to My Plan'}
            </GlassButton>

            {/* Score */}
            <div className="neu-inset" style={{ padding: '18px 20px', borderRadius: '16px' }}>
              <div className="flex items-center justify-between mb-2.5">
                <span className="text-sm text-muted">Recommendation Score</span>
                <span className="text-xl font-light" style={{ fontFamily: 'var(--font-display)', color: 'var(--accent-strong)' }}>
                  {(selected.score * 100).toFixed(1)}
                </span>
              </div>
              <ProgressBar value={selected.score} />
            </div>

            {/* Feature Scores */}
            <div>
              <h4 className="text-sm text-muted mb-4 flex items-center gap-1.5">
                <BarChart3 size={14} /> Scoring Breakdown
              </h4>
              <div className="space-y-3">
                {Object.entries(selected.features).map(([key, value]) => (
                  <div key={key} className="flex items-center gap-3">
                    <span className="text-xs text-muted w-32 capitalize">{key.replace(/_/g, ' ')}</span>
                    <ProgressBar value={value as number} size="sm" className="flex-1" />
                    <span className="text-xs w-10 text-right font-medium">{((value as number) * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Reasons */}
            <div>
              <h4 className="text-sm text-muted mb-4 flex items-center gap-1.5">
                <Sparkles size={14} /> Why Recommended
              </h4>
              <div className="space-y-3">
                {selected.reasons.map((r, i) => (
                  <div key={i} className="neu-inset text-sm" style={{ padding: '14px 18px', borderRadius: '14px' }}>
                    <span className="text-xs font-semibold capitalize" style={{ color: 'var(--accent-strong)' }}>{r.factor.replace(/_/g, ' ')}</span>
                    <p className="text-muted mt-1">{r.message}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
