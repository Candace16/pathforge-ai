import { device } from '../contexts/DeviceLogin';
import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useLearner } from '../contexts/LearnerContext';
import { useAuth, supabase } from '../contexts/AuthContext';
import { GlassButton } from '../components/ui';
import { Route, ArrowRight, Sparkles, PenLine } from 'lucide-react';
import { resolveRole, type RoleResolveResponse } from '../api/roles';
import { createLearner } from '../api/learners';

const STEPS = [
  { key: 'welcome', prompt: "Let's figure out your direction." },
  { key: 'goal', prompt: 'What are you hoping to become or achieve?' },
  { key: 'role', prompt: 'Is this what you meant?' },
  { key: 'experience', prompt: 'What\'s your current experience level?' },
  { key: 'skills', prompt: 'What skills do you already have?' },
  { key: 'interests', prompt: 'What topics interest you most?' },
  { key: 'preference', prompt: 'How do you prefer to learn?' },
  { key: 'hours', prompt: 'How many hours per week can you dedicate?' },
  { key: 'target', prompt: 'How long do you want to take to reach your goal?' },
  { key: 'auth', prompt: 'Sign in to PathForge' },
  { key: 'ready', prompt: '' },
] as const;

type StepKey = (typeof STEPS)[number]['key'];

const EXPERIENCE_OPTIONS = ['Beginner', 'Intermediate', 'Advanced', 'Expert'];
const PREFERENCE_OPTIONS = ['Online Courses', 'Books & Articles', 'Hands-on Projects', 'Video Tutorials', 'Mixed'];
const HOUR_OPTIONS = [4, 6, 8, 10, 15, 20];

// Wide catalogue of goals across 20+ fields — any freeform goal also works,
// the backend dynamically generates a role for unmatched goals.
const GOAL_SUGGESTIONS = [
  'Become a Machine Learning Engineer',
  'Transition into Data Science',
  'Become a Full-Stack Web Developer',
  'Master Deep Learning',
  'Become a UX/UI Designer',
  'Become a Product Manager',
  'Become a Cloud Solutions Architect',
  'Become a Cybersecurity Analyst',
  'Become a DevOps Engineer',
  'Become a Mobile App Developer',
  'Become a Game Developer',
  'Become a Data Engineer',
  'Become a Digital Marketing Specialist',
  'Become a Financial Analyst',
  'Become a Registered Nurse Informaticist',
  'Become a Technical Writer',
  'Become a Graphic Designer / Illustrator',
  'Become a Music Producer',
  'Become a Project Manager (Agile/Scrum)',
  'Become a Business Intelligence Analyst',
  'Become a Blockchain Developer',
  'Become a Robotics Engineer',
  'Become an AI Prompt Engineer',
  'Become a Sustainability Consultant',
  'Learn Photography Professionally',
  'Start a Career in Biotech Research',
];

const DURATION_OPTIONS = [
  { label: '4 weeks', weeks: 4 },
  { label: '8 weeks', weeks: 8 },
  { label: '3 months', weeks: 13 },
  { label: '6 months', weeks: 26 },
  { label: '1 year', weeks: 52 },
];

export default function Onboarding() {
  const navigate = useNavigate();
  const { onboardingComplete, learnerId, setOnboardingComplete, setLearnerId, onboardingState, setOnboardingState, isDemoMode, refetch } = useLearner();
  const { user: session, waitForDevice } = useAuth();
  const beginWaiting = async () => {
    if (import.meta.env.PROD) {
      try {
        const {code} = await device('start', {email:email.trim()});
        if (code) { waitForDevice(code); return; }
      } catch { /* The email link still works on the device that opens it. */ }
    }
    setAuthError('Open the email on this device to sign in. Pairing is temporarily unavailable.');
  };

  const returning = new URLSearchParams(window.location.search).has('login');
  const [stepIndex, setStepIndex] = useState(session ? 1 : returning ? STEPS.findIndex(s => s.key === 'auth') : 0);
  const [goalInput, setGoalInput] = useState('');
  const [skillInput, setSkillInput] = useState('');
  const [interestInput, setInterestInput] = useState('');
  const [customDuration, setCustomDuration] = useState(0);
  const [customUnit, setCustomUnit] = useState<'weeks' | 'months'>('weeks');
  const inputRef = useRef<HTMLInputElement>(null);

  // Role Resolution State
  const [roleResponse, setRoleResponse] = useState<RoleResolveResponse | null>(null);
  const [selectedRoleId, setSelectedRoleId] = useState<string>('');
  const [roleDescription, setRoleDescription] = useState<string>('');
  const [isResolving, setIsResolving] = useState(false);

  // Auth State
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [authMode, setAuthMode] = useState<'signup'|'login'>(returning ? 'login' : 'signup');
  const [authError, setAuthError] = useState<string|null>(null);
  const [isAuthenticating, setIsAuthenticating] = useState(false);
  const [isCreatingLearner, setIsCreatingLearner] = useState(false);

  const step = STEPS[stepIndex];
  useEffect(() => {
    if (session && onboardingComplete && learnerId) navigate('/dashboard', { replace: true });
  }, [session, onboardingComplete, learnerId, navigate]);
  const openAuth = (mode: 'login'|'signup') => {
    setAuthMode(mode);
    setAuthError(null);
    setStepIndex(STEPS.findIndex(s => s.key === 'auth'));
  };
  const sendLink = async () => {
    if (!email.trim()) { setAuthError('Enter your email first.'); return; }
    setIsAuthenticating(true);
    try {
      const { error } = await supabase.auth.signInWithOtp({
        email: email.trim(), options: { emailRedirectTo: window.location.origin, shouldCreateUser: authMode === 'signup' }
      });
      setAuthError(error?.message ?? 'Open the newest link in your email. You’ll be signed in on the device and browser that opens it.');
    } catch { setAuthError('Could not send the link. Please try again.'); }
    finally { setIsAuthenticating(false); }
  };

  useEffect(() => {
    if (inputRef.current) inputRef.current.focus();
  }, [stepIndex]);

  // Skip auth step if already logged in or in demo mode
  useEffect(() => {
    if (step.key === 'auth') {
      if (isDemoMode || session) {
        if (!onboardingState.goal) setStepIndex(1); else advance();
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stepIndex, session, isDemoMode]);

  const advance = () => {
    if (stepIndex < STEPS.length - 1) setStepIndex(stepIndex + 1);
  };

  const handleGoalSubmit = async () => {
    if (!goalInput.trim()) return;
    setOnboardingState({ ...onboardingState, goal: goalInput.trim() });

    setIsResolving(true);
    try {
      const res = await resolveRole({ goal_description: goalInput.trim() });
      setRoleResponse(res);
      if (res.candidate_role) {
        setSelectedRoleId(res.candidate_role.id);
        setRoleDescription(res.candidate_role.description || '');
      }
      advance();
    } catch (e) {
      console.error(e);
      advance();
    } finally {
      setIsResolving(false);
    }
  };

  const handleRoleConfirm = (roleId: string) => {
    setSelectedRoleId(roleId);
    advance();
  };

  const handleExperience = (level: string) => {
    setOnboardingState({ ...onboardingState, experience: level });
    advance();
  };

  const handleSkillAdd = () => {
    if (!skillInput.trim()) return;
    if (onboardingState.skills.includes(skillInput.trim())) {
      setSkillInput('');
      return;
    }
    setOnboardingState({
      ...onboardingState,
      skills: [...onboardingState.skills, skillInput.trim()],
    });
    setSkillInput('');
  };

  const handleSkillRemove = (skill: string) => {
    setOnboardingState({
      ...onboardingState,
      skills: onboardingState.skills.filter(s => s !== skill),
    });
  };

  const handleInterestAdd = () => {
    if (!interestInput.trim()) return;
    if (onboardingState.interests.includes(interestInput.trim())) {
      setInterestInput('');
      return;
    }
    setOnboardingState({
      ...onboardingState,
      interests: [...onboardingState.interests, interestInput.trim()],
    });
    setInterestInput('');
  };

  const handleInterestRemove = (interest: string) => {
    setOnboardingState({
      ...onboardingState,
      interests: onboardingState.interests.filter(i => i !== interest),
    });
  };

  const handlePreference = (pref: string) => {
    setOnboardingState({ ...onboardingState, learningPreference: pref });
    advance();
  };

  const handleHours = (h: number) => {
    setOnboardingState({ ...onboardingState, weeklyHours: h });
    advance();
  };

  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsAuthenticating(true);
    setAuthError(null);
    try {
      if (authMode === 'signup') {
        const { data, error } = await supabase.auth.signUp({ email, password, options: { emailRedirectTo: window.location.origin } });
        if (!error && !data.session) {
          setAuthMode('login');
          await beginWaiting();
          return;
        }
        if (error) {
          if (error.message.toLowerCase().includes('already') || error.message.toLowerCase().includes('registered')) {
            const loginRes = await supabase.auth.signInWithPassword({ email, password });
            if (loginRes.error) throw loginRes.error;
          } else {
            throw error;
          }
        }
      } else {
        const { error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) throw error;
      }
    } catch (err: any) {
      setAuthError(err.message || 'Authentication failed');
    } finally {
      setIsAuthenticating(false);
    }
  };

  const handleComplete = async () => {
    setIsCreatingLearner(true);
    try {
      if (isDemoMode) {
        const demoId = import.meta.env.VITE_DEMO_LEARNER_ID;
        if (demoId) setLearnerId(demoId);
      } else {
        const currentSession = session;
        if (!currentSession) {
          setStepIndex(STEPS.findIndex(s => s.key === 'auth'));
          setIsCreatingLearner(false);
          return;
        }

        const displayName = email ? email.split('@')[0] : (currentSession?.email ? currentSession.email.split('@')[0] : 'Learner');
        const res = await createLearner({
          display_name: displayName,
          goal_description: onboardingState.goal,
          goal_details: roleDescription.trim() || undefined,
          target_role_id: selectedRoleId || undefined,
          experience_level: onboardingState.experience,
          weekly_learning_hours: onboardingState.weeklyHours,
          target_completion_date: onboardingState.targetDate || undefined,
          target_duration_weeks: onboardingState.durationWeeks || undefined,
          learning_preference: onboardingState.learningPreference,
          known_skills: onboardingState.skills,
          interests: onboardingState.interests
        });
        setLearnerId(res.learner_id);
      }
      await refetch();
      setOnboardingComplete(true);
      navigate('/dashboard');
    } catch (err: any) {
      console.error(err);
      alert("Failed to create profile: " + (err.detail || err.message));
    } finally {
      setIsCreatingLearner(false);
    }
  };

  const renderStep = (key: StepKey) => {
    switch (key) {
      case 'welcome':
        return (
          <div className="text-center animate-fade-rise">
            <div className="neu-circle w-20 h-20 mx-auto mb-10 flex items-center justify-center">
              <Route size={30} style={{ color: 'var(--accent)' }} />
            </div>
            <h1 className="text-4xl md:text-6xl mb-5" style={{ fontFamily: 'var(--font-display)', lineHeight: '1.05', letterSpacing: '-2px' }}>
              Your path,{' '}
              <em className="not-italic" style={{ color: 'var(--accent-strong)' }}>forged by intelligence.</em>
            </h1>
            <p className="text-muted text-lg max-w-xl mx-auto mt-6 mb-12" style={{ lineHeight: '1.7' }}>
              PathForge understands where you are, where you want to go, and builds a personalized learning journey to get you there.
            </p>
            <GlassButton variant="accent" size="lg" onClick={() => session || isDemoMode ? advance() : openAuth('signup')}>
              Begin Your Journey <ArrowRight size={16} className="inline ml-2" />
            </GlassButton>
            {!session && !isDemoMode && <div className="mt-5"><button type="button" onClick={() => openAuth('login')}>Already have an account? Log in</button></div>}
          </div>
        );

      case 'goal': {
        const query = goalInput.trim().toLowerCase();
        const filtered = query
          ? GOAL_SUGGESTIONS.filter((s) => s.toLowerCase().includes(query)).slice(0, 6)
          : GOAL_SUGGESTIONS.slice(0, 6);
        return (
          <div className="max-w-2xl mx-auto animate-fade-rise w-full">
            <div className="mb-10">
              <input
                ref={inputRef}
                type="text"
                value={goalInput}
                onChange={(e) => setGoalInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleGoalSubmit()}
                placeholder="Type any goal — e.g. become a game developer..."
                disabled={isResolving}
                className="w-full neu-pill text-lg px-8 py-5 disabled:opacity-50"
                style={{ fontFamily: 'var(--font-display)' }}
                aria-label="Your career or learning goal"
              />
            </div>
            <div className="flex flex-wrap gap-3 mb-12">
              {filtered.map((s) => (
                <button
                  key={s}
                  onClick={() => { setGoalInput(s); }}
                  disabled={isResolving}
                  className="neu-btn px-5 py-2.5 rounded-full text-sm disabled:opacity-50"
                  style={{ color: 'var(--muted-foreground)' }}
                >
                  <Sparkles size={12} className="inline mr-1.5" style={{ color: 'var(--accent)' }} />
                  {s}
                </button>
              ))}
              {filtered.length === 0 && (
                <p className="text-muted text-sm px-2">
                  No matching suggestions — that's fine! PathForge will craft a custom role for "{goalInput}".
                </p>
              )}
            </div>
            <GlassButton variant="accent" size="lg" onClick={handleGoalSubmit} disabled={!goalInput.trim() || isResolving}>
              {isResolving ? 'Crafting your custom role...' : 'Continue'} <ArrowRight size={14} className="inline ml-1" />
            </GlassButton>
            {isResolving && (
              <p className="text-muted text-xs mt-4 animate-fade-in">
                Our AI is matching (or creating) the perfect role for your goal — this can take a few seconds.
              </p>
            )}
          </div>
        );
      }

      case 'role':
        if (!roleResponse) return null;
        if (!roleResponse.candidate_role) {
          // No role resolved — continue; the backend will generate one at profile creation
          return (
            <div className="max-w-xl mx-auto animate-fade-rise text-center">
              <p className="text-muted mb-8 text-sm">
                We'll craft a custom role for your goal when your profile is created.
              </p>
              <GlassButton variant="accent" onClick={advance}>
                Continue <ArrowRight size={14} className="inline ml-1" />
              </GlassButton>
            </div>
          );
        }
        return (
          <div className="max-w-xl mx-auto animate-fade-rise w-full">
            <p className="text-muted mb-7 text-sm text-center">{roleResponse.reason}</p>

            <div className="neu-card w-full" style={{ padding: '28px 32px' }}>
              <h3 className="text-2xl font-semibold mb-4 text-center" style={{ color: 'var(--accent-strong)', fontFamily: 'var(--font-display)' }}>
                {roleResponse.candidate_role.name}
              </h3>

              {/* Editable AI-generated description */}
              <label className="flex items-center gap-1.5 text-xs text-muted mb-2" htmlFor="role-description">
                <PenLine size={12} /> Role description — edit it to make it truly yours
              </label>
              <textarea
                id="role-description"
                value={roleDescription}
                onChange={(e) => setRoleDescription(e.target.value)}
                rows={5}
                placeholder="Describe this role in your own words — what you want it to mean for you..."
                className="w-full neu-inset text-sm px-5 py-4 outline-none resize-y leading-relaxed"
                style={{ color: 'var(--foreground)', borderRadius: '16px', minHeight: '120px' }}
              />
              <p className="text-[11px] text-muted mt-2">
                Your edits shape how PathForge frames this goal throughout your journey.
              </p>
            </div>

            <div className="flex justify-center mt-8">
              <GlassButton variant="accent" size="lg" onClick={() => handleRoleConfirm(roleResponse.candidate_role!.id)}>
                Yes, that sounds right <ArrowRight size={14} className="inline ml-1" />
              </GlassButton>
            </div>
          </div>
        );

      case 'experience':
        return (
          <div className="max-w-lg mx-auto animate-fade-rise w-full">
            <div className="grid grid-cols-2 gap-3 sm:gap-6">
              {EXPERIENCE_OPTIONS.map((level) => (
                <button
                  key={level}
                  onClick={() => handleExperience(level)}
                  className="neu-btn p-6 text-center rounded-[20px]"
                >
                  <span className="text-sm font-semibold">{level}</span>
                </button>
              ))}
            </div>
          </div>
        );

      case 'skills':
        return (
          <div className="max-w-lg mx-auto animate-fade-rise w-full">
            <div className="flex gap-3 mb-6">
              <input
                ref={inputRef}
                type="text"
                value={skillInput}
                onChange={(e) => setSkillInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSkillAdd()}
                placeholder="Add a skill you already have..."
                className="flex-1 neu-pill text-base px-6 py-3.5"
                aria-label="Add a skill"
              />
              <GlassButton size="sm" onClick={handleSkillAdd}>Add</GlassButton>
            </div>
            <div className="flex flex-wrap gap-2.5 mb-8 min-h-[44px]">
              {onboardingState.skills.map((s, i) => (
                <span
                  key={i}
                  className="px-4 py-1.5 rounded-full text-xs font-medium flex items-center gap-1.5"
                  style={{ background: 'var(--accent-soft)', color: 'var(--accent-strong)', boxShadow: 'var(--shadow-in-sm)' }}
                >
                  {s}
                  <button onClick={() => handleSkillRemove(s)} className="hover:opacity-70 ml-0.5 rounded-full p-0.5 cursor-pointer" aria-label={`Remove ${s}`}>
                    <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
                  </button>
                </span>
              ))}
              {onboardingState.skills.length === 0 && (
                <p className="text-muted text-xs px-1 self-center">
                  A clean slate is perfectly fine — add anything you already know, in your own words.
                </p>
              )}
            </div>
            <GlassButton variant="accent" onClick={advance}>
              {onboardingState.skills.length === 0 ? 'Skip for now' : 'Continue'} <ArrowRight size={14} className="inline ml-1" />
            </GlassButton>
          </div>
        );

      case 'interests':
        return (
          <div className="max-w-lg mx-auto animate-fade-rise w-full">
            <div className="flex gap-3 mb-6">
              <input
                ref={inputRef}
                type="text"
                value={interestInput}
                onChange={(e) => setInterestInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleInterestAdd()}
                placeholder="Add a topic that excites you..."
                className="flex-1 neu-pill text-base px-6 py-3.5"
                aria-label="Add an interest"
              />
              <GlassButton size="sm" onClick={handleInterestAdd}>Add</GlassButton>
            </div>
            <div className="flex flex-wrap gap-2.5 mb-8 min-h-[44px]">
              {onboardingState.interests.map((s, i) => (
                <span
                  key={i}
                  className="px-4 py-1.5 rounded-full text-xs font-medium flex items-center gap-1.5"
                  style={{ background: 'var(--accent-warm-soft)', color: 'var(--accent-warm)', boxShadow: 'var(--shadow-in-sm)' }}
                >
                  {s}
                  <button onClick={() => handleInterestRemove(s)} className="hover:opacity-70 ml-0.5 rounded-full p-0.5 cursor-pointer" aria-label={`Remove ${s}`}>
                    <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
                  </button>
                </span>
              ))}
            </div>
            <GlassButton variant="accent" onClick={advance}>
              Continue <ArrowRight size={14} className="inline ml-1" />
            </GlassButton>
          </div>
        );

      case 'preference':
        return (
          <div className="max-w-lg mx-auto animate-fade-rise w-full">
            <div className="space-y-4">
              {PREFERENCE_OPTIONS.map((p) => (
                <button
                  key={p}
                  onClick={() => handlePreference(p)}
                  className="w-full neu-btn p-5 text-left rounded-[16px]"
                >
                  <span className="text-sm font-medium">{p}</span>
                </button>
              ))}
            </div>
          </div>
        );

      case 'hours':
        return (
          <div className="max-w-lg mx-auto animate-fade-rise w-full">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 sm:gap-6">
              {HOUR_OPTIONS.map((h) => (
                <button
                  key={h}
                  onClick={() => handleHours(h)}
                  className="neu-btn p-6 text-center rounded-[20px]"
                >
                  <span className="text-2xl font-light" style={{ fontFamily: 'var(--font-display)', color: 'var(--accent-strong)' }}>{h}</span>
                  <span className="block text-xs text-muted mt-1">hrs/week</span>
                </button>
              ))}
            </div>
          </div>
        );

      case 'target': {
        const selectedWeeks = onboardingState.durationWeeks;
        const setWeeks = (weeks: number | null) =>
          setOnboardingState({ ...onboardingState, durationWeeks: weeks, targetDate: '' });
        return (
          <div className="max-w-lg mx-auto animate-fade-rise text-center w-full">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 sm:gap-6 mb-10">
              {DURATION_OPTIONS.map((opt) => (
                <button
                  key={opt.label}
                  onClick={() => setWeeks(opt.weeks)}
                  className={`neu-btn p-5 text-center rounded-[20px] ${selectedWeeks === opt.weeks ? 'card-selected' : ''}`}
                >
                  <span className="text-base font-semibold" style={{ fontFamily: 'var(--font-display)' }}>
                    {opt.label}
                  </span>
                </button>
              ))}
            </div>

            {/* Custom duration */}
            <div className="flex items-center justify-center gap-3 mb-10">
              <span className="text-sm text-muted">Or custom:</span>
              <input
                type="number"
                min={1}
                max={99}
                value={customDuration || ''}
                onChange={(e) => {
                  const v = Number(e.target.value);
                  setCustomDuration(v > 0 ? v : 0);
                  if (v > 0) setWeeks(customUnit === 'months' ? Math.round(v * 4.345) : v);
                }}
                placeholder="12"
                className="w-20 neu-pill text-center px-4 py-2.5 text-sm"
                aria-label="Custom duration"
              />
              <div className="neu-inset flex rounded-full overflow-hidden">
                {(['weeks', 'months'] as const).map((unit) => (
                  <button
                    key={unit}
                    onClick={() => {
                      setCustomUnit(unit);
                      if (customDuration > 0) {
                        setWeeks(unit === 'months' ? Math.round(customDuration * 4.345) : customDuration);
                      }
                    }}
                    className="px-4 py-2 text-xs transition-all duration-300 ease-in-out cursor-pointer"
                    style={{
                      background: customUnit === unit ? 'var(--accent-soft)' : 'transparent',
                      color: customUnit === unit ? 'var(--accent-strong)' : 'var(--muted-foreground)',
                      fontWeight: customUnit === unit ? 600 : 400,
                    }}
                  >
                    {unit}
                  </button>
                ))}
              </div>
            </div>

            {selectedWeeks && (
              <p className="text-sm text-accent mb-8 animate-fade-in font-medium">
                Target: about {selectedWeeks} weeks from today
              </p>
            )}

            <GlassButton variant="accent" onClick={advance} disabled={!selectedWeeks}>
              Continue <ArrowRight size={14} className="inline ml-1" />
            </GlassButton>
          </div>
        );
      }

      case 'auth':
        return (
          <div className="max-w-md mx-auto animate-fade-rise w-full">
            <form onSubmit={handleAuth} className="neu-card flex flex-col gap-5" style={{ padding: '28px 32px' }}>
              <div>
                <label className="block text-xs text-muted mb-2">Email</label>
                <input
                  type="email"
                  value={email}
                  onChange={e => setEmail(e.target.value)}
                  className="w-full neu-inset px-4 py-3 outline-none text-sm"
                  style={{ borderRadius: '14px' }}
                  required
                />
              </div>
              <div>
                <label className="block text-xs text-muted mb-2">Password</label>
                <input
                  type="password"
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                  className="w-full neu-inset px-4 py-3 outline-none text-sm"
                  style={{ borderRadius: '14px' }}
                  required
                />
              </div>
              <button type="button" disabled={isAuthenticating} onClick={sendLink}>Email me a sign-in link</button>
              {authError && <div className="text-danger text-xs">{authError}</div>}
              <GlassButton variant="accent" type="submit" disabled={isAuthenticating}>
                {isAuthenticating ? 'Authenticating...' : (authMode === 'signup' ? 'Create Account' : 'Log In')}
              </GlassButton>

              <button
                type="button"
                onClick={() => setAuthMode(m => m === 'signup' ? 'login' : 'signup')}
                className="text-xs text-muted mt-1 hover:text-[var(--foreground)] transition-colors duration-300 cursor-pointer"
              >
                {authMode === 'signup' ? 'Already have an account? Log in' : 'Need an account? Sign up'}
              </button>
            </form>
          </div>
        );

      case 'ready':
        return (
          <div className="text-center animate-fade-rise">
            <div className="neu-circle w-20 h-20 mx-auto mb-8 flex items-center justify-center">
              <Sparkles size={26} style={{ color: 'var(--accent)' }} />
            </div>
            <h2 className="text-3xl mb-4" style={{ fontFamily: 'var(--font-display)' }}>
              Your path is ready.
            </h2>
            <p className="text-muted max-w-md mx-auto mb-5">
              <strong style={{ color: 'var(--foreground)' }}>{onboardingState.goal || 'Your goal'}</strong>
            </p>
            <div className="flex flex-wrap gap-2.5 justify-center mb-10">
              {onboardingState.experience && (
                <span className="neu-inset px-4 py-1.5 rounded-full text-xs">
                  {onboardingState.experience}
                </span>
              )}
              <span className="neu-inset px-4 py-1.5 rounded-full text-xs">
                {onboardingState.weeklyHours}h/week
              </span>
              {onboardingState.durationWeeks && (
                <span className="neu-inset px-4 py-1.5 rounded-full text-xs">
                  ~{onboardingState.durationWeeks} weeks
                </span>
              )}
              {onboardingState.skills.slice(0, 3).map((s) => (
                <span key={s} className="px-4 py-1.5 rounded-full text-xs font-medium" style={{ background: 'var(--accent-soft)', color: 'var(--accent-strong)', boxShadow: 'var(--shadow-in-sm)' }}>
                  {s}
                </span>
              ))}
            </div>
            <GlassButton variant="accent" size="lg" onClick={handleComplete} disabled={isCreatingLearner}>
              {isCreatingLearner ? 'Building Path...' : 'Enter PathForge'} <ArrowRight size={16} className="inline ml-2" />
            </GlassButton>
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <div className="onboarding relative min-h-dvh flex flex-col" style={{ background: 'var(--background)' }}>
      {/* Soft decorative neumorphic circles */}
      <div className="fixed pointer-events-none neu-circle" style={{ width: 260, height: 260, top: '-80px', right: '-70px', opacity: 0.7 }} aria-hidden />
      <div className="fixed pointer-events-none neu-inset-deep rounded-full" style={{ width: 200, height: 200, bottom: '-60px', left: '-50px', opacity: 0.7 }} aria-hidden />

      {/* Navigation */}
      <nav className="relative z-10 flex items-center justify-between px-4 md:px-8 py-4 sm:py-6 max-w-7xl mx-auto w-full">
        <div className="flex items-center gap-3">
          <div className="neu-raised-sm w-9 h-9 rounded-[12px] flex items-center justify-center">
            <Route size={16} style={{ color: 'var(--accent)' }} />
          </div>
          <span className="text-xl sm:text-2xl tracking-tight font-semibold" style={{ fontFamily: 'var(--font-display)' }}>
            PathForge
          </span>
        </div>
        {stepIndex > 0 && step.key !== 'auth' && stepIndex < STEPS.length - 1 && (
          <div className="neu-inset flex items-center gap-1 sm:gap-1.5 px-2 sm:px-4 py-2.5 rounded-full">
            {STEPS.slice(1, -1).map((_, i) => (
              <div
                key={i}
                className="h-1.5 rounded-full transition-all duration-300 ease-in-out"
                style={{
                  background: i <= stepIndex - 1 ? 'var(--accent)' : 'var(--muted)',
                  width: i === stepIndex - 1 ? '18px' : '6px',
                }}
              />
            ))}
          </div>
        )}
      </nav>

      {/* Content */}
      <div className="relative z-10 flex-1 flex flex-col items-center justify-center px-4 sm:px-6 py-6 sm:py-12">
        {step.prompt && step.key !== 'welcome' && (
          <p className="text-lg mb-10 animate-fade-rise text-center" style={{ fontFamily: 'var(--font-display)', fontSize: '1.5rem', color: 'var(--foreground)' }}>
            {step.prompt}
          </p>
        )}
        {renderStep(step.key)}
      </div>
    </div>
  );
}
