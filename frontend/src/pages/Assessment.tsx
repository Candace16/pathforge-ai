import { useState, useCallback, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { useLearner } from '../contexts/LearnerContext';
import { useApi, useLazyApi } from '../hooks/useApi';
import { listAssessments, getAssessment, gradeAssessment, generateAssessment } from '../api/assessments';
import { getLearnerSkillGaps } from '../api/learners';
import { getCurrentPath } from '../api/paths';
import { LoadingState, ErrorState, EmptyState, Badge, GlassButton, ProgressBar } from '../components/ui';
import type { AssessmentSummary, AssessmentDetail, AssessmentQuestionOption, GradedSubmissionResponse, LearningPathResponse } from '../types';
import { ClipboardCheck, ArrowRight, Check, X, Brain, Route, RefreshCw, Sparkles } from 'lucide-react';

type Phase = 'list' | 'quiz' | 'result' | 'adaptive';

const QUESTION_COUNT_OPTIONS = [10, 12, 15];

export default function Assessment() {
  const { learnerId } = useLearner();
  const location = useLocation();
  const [phase, setPhase] = useState<Phase>('list');
  const [activeAssessment, setActiveAssessment] = useState<AssessmentDetail | null>(null);
  const [currentQ, setCurrentQ] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<GradedSubmissionResponse | null>(null);
  const [oldPath, setOldPath] = useState<LearningPathResponse | null>(null);
  const [newPath, setNewPath] = useState<LearningPathResponse | null>(null);
  const [startTime] = useState(Date.now());

  // Generation panel state
  const [genSkill, setGenSkill] = useState<string>('');
  const [genCount, setGenCount] = useState<number>(12);
  const [genLoading, setGenLoading] = useState(false);
  const [genError, setGenError] = useState<string | null>(null);

  const assessments = useApi(() => listAssessments(learnerId), [learnerId]);
  const gaps = useApi(() => getLearnerSkillGaps(learnerId!), [learnerId]);

  const fetchAssessment = useLazyApi(getAssessment);

  // Auto-start an assessment when navigated from a mini-assessment checkpoint
  useEffect(() => {
    const autoStartId = (location.state as { autoStartId?: string } | null)?.autoStartId;
    if (autoStartId) {
      (async () => {
        const detail = await fetchAssessment.execute(autoStartId);
        if (detail) {
          setActiveAssessment(detail);
          setCurrentQ(0);
          setAnswers({});
          setPhase('quiz');
        }
      })();
      // Clear state so a refresh doesn't re-trigger
      window.history.replaceState({}, '');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleGenerate = async () => {
    if (!genSkill) return;
    setGenLoading(true);
    setGenError(null);
    try {
      const detail = await generateAssessment({
        skill_name: genSkill,
        question_count: genCount,
      });
      setActiveAssessment(detail);
      setCurrentQ(0);
      setAnswers({});
      setPhase('quiz');
    } catch (e) {
      setGenError(e instanceof Error ? e.message : 'Generation failed. Please try again.');
    } finally {
      setGenLoading(false);
    }
  };
  const submitGrade = useLazyApi(
    useCallback(
      (args: { assessmentId: string; answers: { question_id: string; selected_answer: string }[]; time: number }) =>
        gradeAssessment(args.assessmentId, learnerId!, args.answers, args.time),
      [learnerId]
    )
  );

  const handleStartAssessment = async (summary: AssessmentSummary) => {
    const detail = await fetchAssessment.execute(summary.id);
    if (detail) {
      setActiveAssessment(detail);
      setCurrentQ(0);
      setAnswers({});
      setPhase('quiz');
    }
  };

  const handleSelectAnswer = (questionId: string, answer: string) => {
    setAnswers((prev) => ({ ...prev, [questionId]: answer }));
  };

  const handleNext = () => {
    if (activeAssessment && currentQ < activeAssessment.questions.length - 1) {
      setCurrentQ(currentQ + 1);
    }
  };

  const handleSubmit = async () => {
    if (!activeAssessment || !learnerId) return;

    const answerList = Object.entries(answers).map(([question_id, selected_answer]) => ({
      question_id,
      selected_answer,
    }));

    const timeSpent = Math.round((Date.now() - startTime) / 1000);

    // Fetch old path before submission
    try {
      const currentPath = await getCurrentPath(learnerId);
      setOldPath(currentPath);
    } catch { /* no path yet */ }

    const res = await submitGrade.execute({
      assessmentId: activeAssessment.id,
      answers: answerList,
      time: timeSpent,
    });

    if (res) {
      setResult(res);
      setPhase('result');

      // If replanned, fetch new path
      if (res.replanned && res.new_path_version) {
        try {
          const updatedPath = await getCurrentPath(learnerId);
          setNewPath(updatedPath);
        } catch { /* couldn't fetch new path */ }
      }
    }
  };

  const handleViewAdaptive = () => {
    setPhase('adaptive');
  };

  const handleReset = () => {
    setPhase('list');
    setActiveAssessment(null);
    setResult(null);
    setOldPath(null);
    setNewPath(null);
    assessments.refetch();
  };

  // ── Phase: Assessment List ─────────────────────────────────
  if (phase === 'list') {
    if (assessments.loading) return <LoadingState message="Loading assessments..." />;
    if (assessments.error) return <ErrorState message={assessments.error} onRetry={assessments.refetch} />;

    const gapSkills = gaps.data?.skill_gaps?.map((g) => g.skill_name) || [];

    return (
      <div className="max-w-4xl mx-auto animate-fade-rise">
        <div className="mb-8">
          <h1 className="text-3xl mb-2" style={{ fontFamily: 'var(--font-display)' }}>
            Assessments
          </h1>
          <p className="text-muted text-sm">Test your knowledge and adapt your learning path</p>
        </div>

        {/* Generate new assessment */}
        <div className="neu-card mb-8 animate-fade-rise-d1" style={{ padding: '24px 28px' }}>
          <div className="flex items-center gap-2 mb-5">
            <Sparkles size={16} style={{ color: 'var(--accent)' }} />
            <h3 className="text-sm font-medium">Generate a New Assessment</h3>
            <Badge variant="accent">AI</Badge>
          </div>
          <div className="flex flex-col sm:flex-row gap-4 sm:items-end">
            <div className="flex-1">
              <label className="block text-xs text-muted mb-2" htmlFor="gen-skill">Skill</label>
              {gapSkills.length > 0 ? (
                <select
                  id="gen-skill"
                  value={genSkill}
                  onChange={(e) => setGenSkill(e.target.value)}
                  className="w-full neu-pill px-5 py-3 text-sm cursor-pointer"
                >
                  <option value="" disabled>Select a skill to assess...</option>
                  {gapSkills.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              ) : (
                <input
                  id="gen-skill"
                  type="text"
                  value={genSkill}
                  onChange={(e) => setGenSkill(e.target.value)}
                  placeholder="e.g. Python, Statistics..."
                  className="w-full neu-pill px-5 py-3 text-sm"
                />
              )}
            </div>
            <div>
              <label className="block text-xs text-muted mb-2">Questions</label>
              <div className="flex gap-2">
                {QUESTION_COUNT_OPTIONS.map((n) => (
                  <button
                    key={n}
                    onClick={() => setGenCount(n)}
                    className="neu-btn px-4 py-2.5 rounded-[14px] text-sm"
                    style={{
                      boxShadow: genCount === n ? 'var(--shadow-in-sm)' : undefined,
                      background: genCount === n ? 'var(--accent-soft)' : undefined,
                      color: genCount === n ? 'var(--accent-strong)' : 'var(--muted-foreground)',
                    }}
                  >
                    {n}
                  </button>
                ))}
              </div>
            </div>
            <GlassButton variant="accent" onClick={handleGenerate} disabled={!genSkill || genLoading}>
              {genLoading ? 'Generating...' : 'Generate & Start'}
            </GlassButton>
          </div>
          {genLoading && (
            <p className="text-xs text-muted mt-4 animate-fade-in">
              Our AI is writing {genCount} questions with progressive difficulty — this takes a few seconds.
            </p>
          )}
          {genError && <p className="text-danger text-xs mt-3">{genError}</p>}
        </div>

        {(!assessments.data || assessments.data.length === 0) ? (
          <EmptyState icon="📝" title="No saved assessments yet" description="Generate one above to test your knowledge — questions progress from easy to hard." />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5 stagger-children">
            {assessments.data.map((a: AssessmentSummary) => (
              <button
                key={a.id}
                onClick={() => handleStartAssessment(a)}
                className="neu-card text-left cursor-pointer"
                style={{ padding: '20px 24px' }}
              >
                <div className="flex items-start justify-between mb-4">
                  <div className="neu-inset w-10 h-10 rounded-[14px] flex items-center justify-center">
                    <ClipboardCheck size={18} style={{ color: 'var(--accent)' }} />
                  </div>
                  <Badge variant="accent">{a.question_count} questions</Badge>
                </div>
                <h3 className="text-base font-medium mb-2">{a.title}</h3>
                {a.description && <p className="text-xs text-muted mb-3 line-clamp-2">{a.description}</p>}
                <div className="flex gap-1.5">
                  <Badge>{a.skill_name}</Badge>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }

  // ── Phase: Quiz ────────────────────────────────────────────
  if (phase === 'quiz' && activeAssessment) {
    const questions = activeAssessment.questions;
    const q = questions[currentQ];
    const isLast = currentQ === questions.length - 1;
    const allAnswered = questions.every((qq) => answers[qq.id]);

    return (
      <div className="max-w-2xl mx-auto animate-fade-rise">
        {/* Progress */}
        <div className="mb-8">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-lg" style={{ fontFamily: 'var(--font-display)' }}>{activeAssessment.title}</h2>
            <span className="text-sm text-muted">Question {currentQ + 1} of {questions.length}</span>
          </div>
          <ProgressBar value={(currentQ + 1) / questions.length} />
        </div>

        {/* Question */}
        <div className="neu-card mb-8" style={{ padding: '24px 28px' }}>
          {q.difficulty != null && (
            <div className="mb-4">
              <Badge variant={q.difficulty >= 0.65 ? 'danger' : q.difficulty >= 0.35 ? 'warning' : 'success'}>
                {q.difficulty >= 0.65 ? 'Hard' : q.difficulty >= 0.35 ? 'Medium' : 'Easy'}
              </Badge>
            </div>
          )}
          <p className="text-base mb-6">{q.question}</p>

          <div className="space-y-2">
            {q.options?.map((opt: AssessmentQuestionOption) => {
              const selected = answers[q.id] === opt.key;
              return (
                <button
                  key={opt.key}
                  onClick={() => handleSelectAnswer(q.id, opt.key)}
                  className="w-full p-4 rounded-lg text-left text-sm transition-all cursor-pointer"
                  style={{
                    background: selected ? 'var(--accent-soft)' : 'var(--surface)',
                    boxShadow: selected ? 'var(--shadow-in-sm)' : 'var(--shadow-out-sm)',
                  }}
                >
                  <span className="inline-flex items-center justify-center w-6 h-6 rounded-full text-xs mr-3"
                    style={{ background: selected ? 'var(--accent)' : 'var(--surface)', boxShadow: selected ? 'none' : 'var(--shadow-in-sm)', color: selected ? '#ffffff' : 'var(--muted-foreground)' }}>
                    {opt.key.toUpperCase()}
                  </span>
                  {opt.text}
                </button>
              );
            })}
          </div>
        </div>

        {/* Navigation */}
        <div className="flex justify-between">
          <GlassButton size="sm" onClick={() => setCurrentQ(Math.max(0, currentQ - 1))} disabled={currentQ === 0}>
            Previous
          </GlassButton>
          {isLast ? (
            <GlassButton
              variant="accent"
              onClick={handleSubmit}
              disabled={!allAnswered || submitGrade.loading}
            >
              {submitGrade.loading ? 'Submitting...' : 'Submit Assessment'}
            </GlassButton>
          ) : (
            <GlassButton variant="accent" size="sm" onClick={handleNext} disabled={!answers[q.id]}>
              Next <ArrowRight size={12} className="inline ml-1" />
            </GlassButton>
          )}
        </div>
        {submitGrade.error && <p className="text-danger text-sm mt-4">{submitGrade.error}</p>}
      </div>
    );
  }

  // ── Phase: Result ──────────────────────────────────────────
  if (phase === 'result' && result) {
    const mu = result.mastery_update;
    const scorePct = Math.round(result.score * 100);
    const scoreColor = scorePct >= 80 ? 'var(--success)' : scorePct >= 50 ? 'var(--warning)' : 'var(--danger)';

    return (
      <div className="max-w-2xl mx-auto animate-fade-rise">
        <div className="text-center mb-8">
          <div className="w-20 h-20 rounded-full mx-auto mb-4 flex items-center justify-center"
            style={{ background: `${scoreColor}20`, border: `2px solid ${scoreColor}` }}>
            <span className="text-3xl font-light" style={{ fontFamily: 'var(--font-display)', color: scoreColor }}>
              {scorePct}%
            </span>
          </div>
          <h2 className="text-2xl mb-1" style={{ fontFamily: 'var(--font-display)' }}>
            {scorePct >= 80 ? 'Excellent!' : scorePct >= 50 ? 'Good Progress' : 'Keep Learning'}
          </h2>
          <p className="text-muted text-sm">{result.correct_count} of {result.total_count} correct</p>
        </div>

        {/* Mastery Update */}
        <div className="neu-card p-6 mb-6">
          <div className="flex items-center gap-2 mb-4">
            <Brain size={16} style={{ color: 'var(--accent)' }} />
            <h3 className="text-sm font-medium">Mastery Update</h3>
          </div>
          <div className="space-y-3">
            <div className="flex justify-between text-sm">
              <span className="text-muted">Previous Mastery</span>
              <span>{Math.round(mu.previous_mastery * 100)}%</span>
            </div>
            <div className="flex items-center gap-3">
              <ProgressBar value={mu.previous_mastery} size="sm" className="flex-1" color="var(--muted-foreground)" />
              <ArrowRight size={14} className="text-muted" />
              <ProgressBar value={mu.new_mastery} size="sm" className="flex-1" />
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-muted">New Mastery</span>
              <span style={{ color: 'var(--accent)' }}>{Math.round(mu.new_mastery * 100)}%</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-muted">Target</span>
              <span>{Math.round(mu.target_mastery * 100)}%</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-muted">Confidence</span>
              <span>{Math.round(mu.confidence * 100)}%</span>
            </div>
          </div>
        </div>

        {/* Question Results */}
        <div className="neu-card p-6 mb-6">
          <h3 className="text-sm font-medium mb-4">Question Results</h3>
          <div className="space-y-2">
            {result.question_results.map((qr, i) => (
              <div key={qr.question_id} className="neu-inset flex items-start gap-3 p-3.5 rounded-[12px]">
                <div className="flex-shrink-0 mt-0.5">
                  {qr.is_correct ? (
                    <Check size={16} style={{ color: 'var(--success)' }} />
                  ) : (
                    <X size={16} style={{ color: 'var(--danger)' }} />
                  )}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm">Question {i + 1}</p>
                  {!qr.is_correct && (
                    <p className="text-xs text-muted mt-1">
                      Correct: <span className="text-accent">{qr.correct_answer}</span>
                    </p>
                  )}
                  {qr.explanation && (
                    <p className="text-xs text-muted mt-1 italic">{qr.explanation}</p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Adaptive CTA */}
        <div className="flex gap-3">
          {result.replanned && (
            <GlassButton variant="accent" onClick={handleViewAdaptive}>
              <RefreshCw size={14} className="inline mr-1" /> View Path Changes
            </GlassButton>
          )}
          <GlassButton onClick={handleReset}>
            Back to Assessments
          </GlassButton>
        </div>

        {result.replanned && (
          <div className="neu-inset p-4 mt-4 rounded-[14px]">
            <p className="text-sm">
              <span className="text-accent font-medium">Path Updated!</span>{' '}
              <span className="text-muted">{result.replan_reason.replace(/_/g, ' ')}</span>
            </p>
          </div>
        )}
      </div>
    );
  }

  // ── Phase: Adaptive ────────────────────────────────────────
  if (phase === 'adaptive' && result) {
    return (
      <div className="max-w-4xl mx-auto animate-fade-rise">
        <div className="mb-6">
          <h1 className="text-3xl mb-1" style={{ fontFamily: 'var(--font-display)' }}>
            Path Adaptation
          </h1>
          <p className="text-muted text-sm">Your learning path has been updated based on your assessment</p>
        </div>

        {/* Change explanation */}
        <div className="neu-card p-6 mb-6">
          <div className="flex items-center gap-2 mb-2">
            <RefreshCw size={16} style={{ color: 'var(--accent)' }} />
            <h3 className="text-sm font-medium">Why did the path change?</h3>
          </div>
          <p className="text-sm text-muted">
            {result.replan_reason === 'skill_crossed_target_mastery'
              ? `Your mastery crossed the required threshold (${Math.round(result.mastery_update.target_mastery * 100)}%), so related content was adjusted.`
              : result.replan_reason === 'significant_mastery_change'
              ? `A significant mastery change of ${Math.round(result.mastery_update.mastery_delta * 100)}% triggered a path reoptimization.`
              : result.replan_reason.replace(/_/g, ' ')}
          </p>
        </div>

        {/* Version Comparison */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
          <div className="neu-card p-6">
            <div className="flex items-center gap-2 mb-4">
              <div className="w-3 h-3 rounded-full" style={{ background: 'var(--muted-foreground)' }} />
              <h3 className="text-sm font-medium">Path v{result.old_path_version || '?'}</h3>
              <Badge>Previous</Badge>
            </div>
            {oldPath ? (
              <div className="space-y-2">
                <p className="text-sm text-muted">{oldPath.unit_count} units • {Math.round(oldPath.feasibility.estimated_hours)}h</p>
                <div className="flex flex-wrap gap-1">
                  {oldPath.skills_learning.map((s) => (
                    <Badge key={s}>{s}</Badge>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-sm text-muted">Previous path data not available</p>
            )}
          </div>

          <div className="neu-card p-6" style={{ outline: '2px solid var(--accent-soft)', outlineOffset: '-2px' }}>
            <div className="flex items-center gap-2 mb-4">
              <div className="w-3 h-3 rounded-full" style={{ background: 'var(--accent)' }} />
              <h3 className="text-sm font-medium" style={{ color: 'var(--accent)' }}>Path v{result.new_path_version || '?'}</h3>
              <Badge variant="success">Current</Badge>
            </div>
            {newPath ? (
              <div className="space-y-2">
                <p className="text-sm text-muted">{newPath.unit_count} units • {Math.round(newPath.feasibility.estimated_hours)}h</p>
                <div className="flex flex-wrap gap-1">
                  {newPath.skills_learning.map((s) => (
                    <Badge key={s} variant="accent">{s}</Badge>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-sm text-muted">Loading updated path...</p>
            )}
          </div>
        </div>

        <div className="flex gap-3">
          <GlassButton variant="accent" onClick={() => { handleReset(); }}>
            <Route size={14} className="inline mr-1" /> View Updated Path
          </GlassButton>
          <GlassButton onClick={handleReset}>Back to Assessments</GlassButton>
        </div>
      </div>
    );
  }

  return <LoadingState />;
}
