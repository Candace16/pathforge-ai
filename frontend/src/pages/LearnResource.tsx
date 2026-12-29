import { useParams, useNavigate } from 'react-router-dom';
import { useLearner } from '../contexts/LearnerContext';
import { useApi } from '../hooks/useApi';
import { getLearnerRecommendations } from '../api/recommendations';
import { LoadingState, ErrorState, EmptyState, Badge, ProgressBar, GlassButton } from '../components/ui';
import type { RecommendedResource } from '../types';
import { ExternalLink, Clock, ArrowLeft, ThumbsUp, ThumbsDown, SkipForward, CheckCircle, Sparkles } from 'lucide-react';
import { useState } from 'react';

export default function LearnResource() {
  const { resourceId } = useParams<{ resourceId: string }>();
  const { learnerId } = useLearner();
  const navigate = useNavigate();
  const [feedback, setFeedback] = useState<string | null>(null);

  const { data, loading, error } = useApi(
    () => getLearnerRecommendations(learnerId!, 10, 5),
    [learnerId]
  );

  if (loading) return <LoadingState message="Loading resource..." />;
  if (error) return <ErrorState message={error} />;

  // Find the resource across all recommendation groups
  let resource: RecommendedResource | null = null;
  if (data) {
    for (const group of data) {
      const found = group.recommendations.find((r) => r.resource_id === resourceId);
      if (found) { resource = found; break; }
    }
  }

  if (!resource) {
    return <EmptyState icon="📚" title="Resource not found" description="This resource may no longer be in your recommendations." action={
      <GlassButton onClick={() => navigate('/recommendations')}>Back to Recommendations</GlassButton>
    } />;
  }

  const feedbackOptions = [
    { key: 'helpful', label: 'Helpful', icon: ThumbsUp },
    { key: 'too_easy', label: 'Too Easy', icon: SkipForward },
    { key: 'too_hard', label: 'Too Hard', icon: ThumbsDown },
    { key: 'already_known', label: 'Already Know This', icon: CheckCircle },
  ];

  return (
    <div className="max-w-3xl mx-auto animate-fade-rise">
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-1 text-sm text-muted hover:text-[var(--foreground)] mb-6 transition-colors duration-300 cursor-pointer"
      >
        <ArrowLeft size={14} /> Back
      </button>

      <div className="neu-card p-7 md:p-9">
        {/* Header */}
        <div className="mb-6">
          <div className="flex flex-wrap gap-2 mb-3">
            <Badge>{resource.resource_type}</Badge>
            {resource.provider && <Badge variant="accent">{resource.provider}</Badge>}
            {resource.difficulty != null && <Badge>Difficulty: {(resource.difficulty * 100).toFixed(0)}%</Badge>}
          </div>
          <h1 className="text-2xl md:text-3xl mb-2" style={{ fontFamily: 'var(--font-display)' }}>
            {resource.title}
          </h1>
          <div className="flex items-center gap-4 text-sm text-muted">
            {resource.estimated_hours && (
              <span className="flex items-center gap-1"><Clock size={14} />{resource.estimated_hours} hours</span>
            )}
            <span>Skill: <span className="text-accent">{resource.matched_skill}</span></span>
          </div>
        </div>

        {/* Score */}
        <div className="neu-inset p-5 mb-6 rounded-[16px]">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-muted flex items-center gap-1">
              <Sparkles size={14} /> Recommendation Score
            </span>
            <span className="text-2xl font-light" style={{ fontFamily: 'var(--font-display)', color: 'var(--accent)' }}>
              {(resource.score * 100).toFixed(1)}
            </span>
          </div>
          <ProgressBar value={resource.score} />
        </div>

        {/* Why Recommended */}
        <div className="mb-6">
          <h3 className="text-sm text-muted mb-3" style={{ fontFamily: 'var(--font-body)' }}>Why Recommended</h3>
          <div className="space-y-2">
            {resource.reasons.map((r, i) => (
              <div key={i} className="neu-inset p-4 rounded-[12px]">
                <span className="text-xs font-medium" style={{ color: 'var(--accent)' }}>{r.factor}</span>
                <p className="text-sm text-muted mt-0.5">{r.message}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Actions */}
        <div className="flex flex-wrap gap-3 mb-6">
          {resource.url && (
            <a href={resource.url} target="_blank" rel="noopener noreferrer">
              <GlassButton variant="accent" size="lg">
                Start Learning <ExternalLink size={14} className="inline ml-2" />
              </GlassButton>
            </a>
          )}
          <GlassButton size="lg">
            <CheckCircle size={14} className="inline mr-1" /> Mark Complete
          </GlassButton>
        </div>

        {/* Feedback */}
        <div className="border-t pt-6" style={{ borderColor: 'var(--border-light)' }}>
          <h3 className="text-sm text-muted mb-3">How was this resource?</h3>
          <div className="flex flex-wrap gap-2">
            {feedbackOptions.map((f) => (
              <GlassButton
                key={f.key}
                size="sm"
                variant={feedback === f.key ? 'accent' : 'ghost'}
                onClick={() => setFeedback(f.key)}
              >
                <f.icon size={12} className="inline mr-1" /> {f.label}
              </GlassButton>
            ))}
          </div>
          {feedback && (
            <p className="text-xs text-accent mt-3 animate-fade-in">
              Feedback recorded. PathForge will adapt your recommendations.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
