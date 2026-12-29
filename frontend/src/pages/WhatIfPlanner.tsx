import { useState } from 'react';
import { useLearner } from '../contexts/LearnerContext';
import { useLazyApi } from '../hooks/useApi';
import { simulatePath } from '../api/paths';
import { LoadingState, Badge, FeasibilityBadge, GlassButton } from '../components/ui';
import type { PathSimulationRequest, PathSimulationResponse } from '../types';
import { GitBranch, ArrowUpRight, ArrowDownRight, AlertTriangle, Sliders, Brain, Gauge } from 'lucide-react';

const DURATION_PRESETS = [
  { label: '4 weeks', weeks: 4 },
  { label: '8 weeks', weeks: 8 },
  { label: '3 months', weeks: 13 },
  { label: '6 months', weeks: 26 },
  { label: '1 year', weeks: 52 },
];

export default function WhatIfPlanner() {
  const { learnerId } = useLearner();

  const [weeklyHours, setWeeklyHours] = useState<number>(10);
  const [durationWeeks, setDurationWeeks] = useState<number | null>(null);
  const [customWeeks, setCustomWeeks] = useState<string>('');
  const [includeOptional, setIncludeOptional] = useState(false);

  const { data: sim, loading, error, execute } = useLazyApi(
    (req: PathSimulationRequest) => simulatePath(learnerId!, req)
  );

  const handleSimulate = () => {
    const req: PathSimulationRequest = {
      weekly_learning_hours: weeklyHours,
      target_duration_weeks: durationWeeks,
      include_optional: includeOptional,
    };
    execute(req);
  };

  return (
    <div className="max-w-5xl mx-auto">
      <div className="mb-8 animate-fade-rise">
        <h1 className="text-3xl mb-2" style={{ fontFamily: 'var(--font-display)' }}>
          What-If Planner
        </h1>
        <p className="text-muted text-sm">Simulate alternative learning scenarios without changing your actual plan</p>
      </div>

      {/* Controls */}
      <div className="neu-card mb-8 animate-fade-rise-d1" style={{ padding: '24px 28px' }}>
        <div className="flex items-center gap-2 mb-6">
          <Sliders size={16} style={{ color: 'var(--accent)' }} />
          <h3 className="text-sm font-medium">Scenario Parameters</h3>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-8">
          {/* Weekly Hours */}
          <div>
            <label className="block text-xs text-muted mb-3" htmlFor="weekly-hours">
              Weekly Learning Hours
            </label>
            <div className="flex items-center gap-4">
              <input
                id="weekly-hours"
                type="range"
                min={2}
                max={30}
                value={weeklyHours}
                onChange={(e) => setWeeklyHours(Number(e.target.value))}
                className="flex-1 accent-[var(--accent)]"
              />
              <span className="text-lg font-light w-12 text-right" style={{ fontFamily: 'var(--font-display)' }}>
                {weeklyHours}h
              </span>
            </div>
          </div>

          {/* Include Optional */}
          <div>
            <label className="block text-xs text-muted mb-3">Options</label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={includeOptional}
                onChange={(e) => setIncludeOptional(e.target.checked)}
                className="accent-[var(--accent)]"
              />
              <span className="text-sm">Include optional skills</span>
            </label>
          </div>

          {/* Target Duration */}
          <div className="sm:col-span-2">
            <label className="block text-xs text-muted mb-3">
              Target Duration (optional)
            </label>
            <div className="flex flex-wrap items-center gap-2.5">
              {DURATION_PRESETS.map((opt) => (
                <button
                  key={opt.label}
                  onClick={() => { setDurationWeeks(durationWeeks === opt.weeks ? null : opt.weeks); setCustomWeeks(''); }}
                  className="neu-btn px-4 py-2 rounded-full text-xs"
                  style={{
                    boxShadow: durationWeeks === opt.weeks ? 'var(--shadow-in-sm)' : undefined,
                    background: durationWeeks === opt.weeks ? 'var(--accent-soft)' : undefined,
                    color: durationWeeks === opt.weeks ? 'var(--accent)' : 'var(--muted-foreground)',
                  }}
                >
                  {opt.label}
                </button>
              ))}
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={1}
                  max={520}
                  value={customWeeks}
                  onChange={(e) => {
                    setCustomWeeks(e.target.value);
                    const v = Number(e.target.value);
                    setDurationWeeks(v > 0 ? v : null);
                  }}
                  placeholder="Custom"
                  className="w-24 neu-pill text-center px-3 py-2 text-xs"
                  aria-label="Custom duration in weeks"
                />
                <span className="text-xs text-muted">weeks</span>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-8">
          <GlassButton variant="accent" onClick={handleSimulate} disabled={loading}>
            {loading ? 'Simulating...' : 'Run Simulation'}
            <GitBranch size={14} className="inline ml-2" />
          </GlassButton>
        </div>
      </div>

      {/* Simulation Label */}
      {(sim || loading) && (
        <div className="flex items-center gap-2 mb-5">
          <Badge variant="warning">
            <AlertTriangle size={10} className="mr-1" /> SIMULATION
          </Badge>
          <span className="text-xs text-muted">This does not change your actual learning plan</span>
        </div>
      )}

      {loading && <LoadingState message="Simulating scenario and generating AI analysis..." />}
      {error && <p className="text-danger text-sm mb-4">{error}</p>}

      {/* Comparison */}
      {sim && <SimulationResult sim={sim} />}
    </div>
  );
}

function FeasibilityGauge({ score, verdict }: { score: number; verdict?: string | null }) {
  const color = score >= 70 ? 'var(--success)' : score >= 45 ? 'var(--warning)' : 'var(--danger)';
  return (
    <div className="flex items-center gap-5">
      <div
        className="w-20 h-20 rounded-full flex flex-col items-center justify-center flex-shrink-0"
        style={{ background: `${color}18`, border: `2px solid ${color}` }}
      >
        <span className="text-xl font-light" style={{ fontFamily: 'var(--font-display)', color }}>
          {score}
        </span>
        <span className="text-[10px] text-muted">/100</span>
      </div>
      <div>
        <p className="text-sm font-medium mb-1 capitalize" style={{ color }}>
          {verdict === 'burnout' ? 'Needs a gentler pace' : (verdict || (score >= 70 ? 'Sustainable' : score >= 45 ? 'Ambitious' : 'Needs more time'))}
        </p>
        <p className="text-xs text-muted">Feasibility score — how realistic this schedule is for a human learner</p>
      </div>
    </div>
  );
}

function SimulationResult({ sim }: { sim: PathSimulationResponse }) {
  const { baseline, scenario, differences } = sim;

  return (
    <div className="space-y-6 animate-fade-rise">
      {/* LLM Feasibility Analysis */}
      {sim.llm_analysis && (
        <div
          className="neu-card animate-fade-rise"
          style={{ padding: '24px 28px' }}
        >
          <div className="flex items-center gap-2 mb-5">
            <Brain size={16} style={{ color: 'var(--accent)' }} />
            <h3 className="text-sm font-medium">AI Reality Check</h3>
            <Badge variant="accent"><Gauge size={10} className="mr-1" /> LLM Analysis</Badge>
          </div>
          {sim.feasibility_score != null && (
            <div className="mb-5">
              <FeasibilityGauge score={sim.feasibility_score} verdict={sim.feasibility_verdict} />
            </div>
          )}
          <p className="text-sm leading-relaxed" style={{ color: 'var(--foreground)' }}>
            {sim.llm_analysis}
          </p>
        </div>
      )}

      {/* Side-by-side stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* Baseline */}
        <div className="neu-card" style={{ padding: '24px 28px' }}>
          <div className="flex items-center gap-2 mb-5">
            <div className="w-3 h-3 rounded-full" style={{ background: 'var(--muted-foreground)' }} />
            <h3 className="text-sm font-medium">Current Plan</h3>
          </div>
          <div className="space-y-3.5">
            <StatRow label="Estimated Hours" value={`${Math.round(baseline.estimated_hours)}h`} />
            <StatRow label="Estimated Weeks" value={`${Math.round(baseline.estimated_weeks)}w`} />
            <StatRow label="Weekly Hours" value={`${baseline.weekly_learning_hours || '—'}h`} />
            <StatRow label="Skills" value={baseline.skill_count} />
            <StatRow label="Units" value={baseline.unit_count} />
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted">Feasibility</span>
              <FeasibilityBadge status={baseline.feasibility_status} />
            </div>
          </div>
        </div>

        {/* Scenario */}
        <div className="neu-card" style={{ padding: '24px 28px', outline: '2px solid var(--accent-soft)', outlineOffset: '-2px' }}>
          <div className="flex items-center gap-2 mb-5">
            <div className="w-3 h-3 rounded-full" style={{ background: 'var(--accent)' }} />
            <h3 className="text-sm font-medium" style={{ color: 'var(--accent)' }}>Scenario</h3>
          </div>
          <div className="space-y-3.5">
            <StatRow
              label="Estimated Hours"
              value={`${Math.round(scenario.estimated_hours)}h`}
              delta={differences.hours_delta}
            />
            <StatRow
              label="Estimated Weeks"
              value={`${Math.round(scenario.estimated_weeks)}w`}
              delta={differences.weeks_delta}
            />
            <StatRow label="Weekly Hours" value={`${scenario.weekly_learning_hours || '—'}h`} />
            <StatRow label="Skills" value={scenario.skill_count} />
            <StatRow label="Units" value={scenario.unit_count} />
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted">Feasibility</span>
              <FeasibilityBadge status={scenario.feasibility_status} />
            </div>
          </div>
        </div>
      </div>

      {/* Differences */}
      <div className="neu-card" style={{ padding: '24px 28px' }}>
        <h3 className="text-sm font-medium mb-5">Changes</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          {differences.added_skills.length > 0 && (
            <div>
              <p className="text-xs text-muted mb-2">Added Skills</p>
              <div className="flex flex-wrap gap-1.5">
                {differences.added_skills.map((s) => (
                  <Badge key={s} variant="success">+ {s}</Badge>
                ))}
              </div>
            </div>
          )}
          {differences.removed_skills.length > 0 && (
            <div>
              <p className="text-xs text-muted mb-2">Removed Skills</p>
              <div className="flex flex-wrap gap-1.5">
                {differences.removed_skills.map((s) => (
                  <Badge key={s} variant="danger">− {s}</Badge>
                ))}
              </div>
            </div>
          )}
          {differences.reordered_skills.length > 0 && (
            <div>
              <p className="text-xs text-muted mb-2">Reordered Skills</p>
              <div className="flex flex-wrap gap-1.5">
                {differences.reordered_skills.map((s) => (
                  <Badge key={s} variant="warning">↕ {s}</Badge>
                ))}
              </div>
            </div>
          )}
          {differences.changed_resources.length > 0 && (
            <div>
              <p className="text-xs text-muted mb-2">Changed Resources</p>
              <div className="flex flex-wrap gap-1.5">
                {differences.changed_resources.map((s) => (
                  <Badge key={s} variant="info">~ {s}</Badge>
                ))}
              </div>
            </div>
          )}
          {differences.feasibility_changed && (
            <div className="col-span-full">
              <Badge variant={differences.newly_feasible ? 'success' : 'info'}>
                {differences.newly_feasible ? '✓ This scenario fits your timeline' : 'This scenario needs extra time — see the AI Reality Check above'}
              </Badge>
            </div>
          )}
          {!differences.added_skills.length && !differences.removed_skills.length && !differences.reordered_skills.length && !differences.changed_resources.length && !differences.feasibility_changed && (
            <p className="text-sm text-muted col-span-full">No significant structural differences — see the AI Reality Check above for the human-factor analysis.</p>
          )}
        </div>
      </div>
    </div>
  );
}

function StatRow({ label, value, delta }: { label: string; value: string | number; delta?: number }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-sm text-muted">{label}</span>
      <div className="flex items-center gap-2">
        <span className="text-sm">{value}</span>
        {delta != null && delta !== 0 && (
          <span className="flex items-center text-xs" style={{ color: delta < 0 ? 'var(--success)' : 'var(--danger)' }}>
            {delta < 0 ? <ArrowDownRight size={12} /> : <ArrowUpRight size={12} />}
            {Math.abs(Math.round(delta))}
          </span>
        )}
      </div>
    </div>
  );
}
