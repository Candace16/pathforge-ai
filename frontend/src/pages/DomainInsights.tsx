import { useLearner } from '../contexts/LearnerContext';
import { useApi } from '../hooks/useApi';
import { getDomainInsights } from '../api/insights';
import { LoadingState, ErrorState, Badge } from '../components/ui';
import { Compass, Users, Network, Quote } from 'lucide-react';

export default function DomainInsights() {
  const { learnerId } = useLearner();

  const { data, loading, error, refetch } = useApi(
    () => getDomainInsights(learnerId!),
    [learnerId]
  );

  if (loading) return <LoadingState message="Exploring your domain — gathering leaders and adjacent industries..." />;
  if (error) return <ErrorState message={error} onRetry={refetch} />;
  if (!data) return <ErrorState message="No insights available yet." onRetry={refetch} />;

  return (
    <div className="max-w-5xl mx-auto animate-fade-rise">
      {/* Header */}
      <div className="flex items-center gap-4 mb-8">
        <div className="neu-circle w-12 h-12 flex items-center justify-center" style={{ borderRadius: '16px' }}>
          <Compass size={20} style={{ color: 'var(--accent)' }} />
        </div>
        <div>
          <h1 className="text-3xl mb-1" style={{ fontFamily: 'var(--font-display)' }}>
            Domain Insights
          </h1>
          <p className="text-muted text-sm">Industry context and inspiration for your journey</p>
        </div>
      </div>

      {/* Domain summary */}
      <div className="neu-card mb-9" style={{ padding: '28px 32px' }}>
        <div className="flex items-start gap-4">
          <div className="neu-inset w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0">
            <Quote size={15} style={{ color: 'var(--accent-warm)' }} />
          </div>
          <div>
            <h2 className="text-xl mb-2" style={{ fontFamily: 'var(--font-display)', color: 'var(--accent-strong)' }}>
              {data.domain_name}
            </h2>
            <p className="text-sm leading-relaxed" style={{ color: 'var(--foreground)' }}>
              {data.domain_summary}
            </p>
          </div>
        </div>
      </div>

      {/* Famous personalities */}
      <div className="mb-10">
        <div className="flex items-center gap-2.5 mb-6">
          <Users size={17} style={{ color: 'var(--accent-strong)' }} />
          <h3 className="text-lg font-semibold" style={{ fontFamily: 'var(--font-display)' }}>
            Leaders Working in {data.domain_name}
          </h3>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-7 stagger-children">
          {data.famous_people.map((p, i) => (
            <div key={i} className="neu-card flex items-start gap-4" style={{ padding: '22px 26px' }}>
              {/* Initials avatar */}
              <div className="neu-inset-deep w-14 h-14 rounded-full flex items-center justify-center flex-shrink-0">
                <span
                  className="text-lg font-bold"
                  style={{ fontFamily: 'var(--font-display)', color: 'var(--accent-strong)' }}
                >
                  {p.name.split(' ').map((w) => w[0]).slice(0, 2).join('')}
                </span>
              </div>
              <div className="min-w-0">
                <h4 className="text-base font-semibold mb-0.5">{p.name}</h4>
                <p className="text-xs font-medium mb-2" style={{ color: 'var(--accent-strong)' }}>{p.title}</p>
                <p className="text-xs text-muted leading-relaxed">{p.known_for}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Adjacent domains */}
      <div>
        <div className="flex items-center gap-2.5 mb-6">
          <Network size={17} style={{ color: 'var(--accent-warm)' }} />
          <h3 className="text-lg font-semibold" style={{ fontFamily: 'var(--font-display)' }}>
            Where Else Your Skills Apply
          </h3>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-7 stagger-children">
          {data.adjacent_domains.map((d, i) => (
            <div key={i} className="neu-card flex flex-col" style={{ padding: '22px 26px' }}>
              <h4 className="text-base font-semibold mb-2">{d.name}</h4>
              <p className="text-xs text-muted leading-relaxed mb-4 flex-1">{d.why_relevant}</p>
              <div className="flex flex-wrap gap-1.5">
                {d.transferable_skills.map((s) => (
                  <Badge key={s} variant="accent">{s}</Badge>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
