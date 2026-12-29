import { createContext, useContext, useState, useEffect, type ReactNode } from 'react';
import type { LearnerSummary, OnboardingState } from '../types';
import { getLearnerSummary, getCurrentLearner } from '../api/learners';
import { useAuth } from './AuthContext';

// Demo learner ID — derived from seed_demo.py via uuid5(NAMESPACE_OID, auth_user_id)
// This is the Profile.id for Alex, NOT the auth user ID.
// In production, this would come from auth flow → profile resolution.
const DEMO_LEARNER_ID = import.meta.env.VITE_DEMO_LEARNER_ID || '';
const DEMO_MODE = import.meta.env.VITE_DEMO_MODE === 'true';

interface LearnerContextValue {
  learnerId: string | null;
  setLearnerId: (id: string) => void;
  learner: LearnerSummary | null;
  loading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  onboardingComplete: boolean;
  setOnboardingComplete: (v: boolean) => void;
  onboardingState: OnboardingState;
  setOnboardingState: (s: OnboardingState) => void;
  isDemoMode: boolean;
}

const defaultOnboarding: OnboardingState = {
  goal: '',
  experience: '',
  skills: [],
  interests: [],
  learningPreference: '',
  weeklyHours: 8,
  targetDate: '',
  durationWeeks: null,
};

const LearnerContext = createContext<LearnerContextValue>({
  learnerId: null,
  setLearnerId: () => {},
  learner: null,
  loading: false,
  error: null,
  refetch: async () => {},
  onboardingComplete: false,
  setOnboardingComplete: () => {},
  onboardingState: defaultOnboarding,
  setOnboardingState: () => {},
  isDemoMode: DEMO_MODE,
});

export function LearnerProvider({ children }: { children: ReactNode }) {
  const { user, signOut } = useAuth();
  
  const [learnerId, setLearnerId] = useState<string | null>(
    DEMO_MODE ? DEMO_LEARNER_ID : null
  );
  const [learner, setLearner] = useState<LearnerSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [onboardingComplete, setOnboardingComplete] = useState(DEMO_MODE && Boolean(DEMO_LEARNER_ID));
  const [onboardingState, setOnboardingState] =
    useState<OnboardingState>(defaultOnboarding);

  const [lookup, setLookup] = useState<'pending' | 'ready' | 'failed'>(user && !DEMO_MODE ? 'pending' : 'ready');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!user?.id || DEMO_MODE) return;
    let active = true;
    const timeout = window.setTimeout(() => {
      active = false;
      setLookup('failed');
    }, 18000);
    getCurrentLearner().then(res => {
      if (!active) return;
      setLearnerId(res.learner_id);
      setOnboardingComplete(true);
      setLookup('ready');
    }).catch(err => {
      if (active) setLookup(err.status === 404 ? 'ready' : 'failed');
    }).finally(() => window.clearTimeout(timeout));
    return () => { active = false; window.clearTimeout(timeout); };
  }, [user?.id, attempt]);

  const fetchLearner = async () => {
    if (!learnerId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getLearnerSummary(learnerId);
      setLearner(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load learner');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (learnerId) fetchLearner();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [learnerId]);

  if (lookup === 'pending') return <p role="status" className="p-8 text-center">Opening your learning profile…</p>;
  if (lookup === 'failed') return (
    <main className="p-8 max-w-md mx-auto text-center">
      <p role="alert">You’re signed in, but your profile couldn’t load.</p>
      <button type="button" className="neu-btn p-4 mt-6 rounded-xl" onClick={() => { setLookup('pending'); setAttempt(a => a + 1); }}>Retry</button>
      <button type="button" className="p-4" onClick={() => void signOut()}>Sign out</button>
    </main>
  );
  return (
    <LearnerContext.Provider
      value={{
        learnerId,
        setLearnerId,
        learner,
        loading,
        error,
        refetch: fetchLearner,
        onboardingComplete,
        setOnboardingComplete,
        onboardingState,
        setOnboardingState,
        isDemoMode: DEMO_MODE,
      }}
    >
      {children}
    </LearnerContext.Provider>
  );
}

export function useLearner() {
  return useContext(LearnerContext);
}
