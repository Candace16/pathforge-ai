import { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { LearnerProvider, useLearner } from './contexts/LearnerContext';
import AppShell from './components/layout/AppShell';
import Onboarding from './pages/Onboarding';
const Dashboard = lazy(() => import('./pages/Dashboard'));
const SkillIntelligence = lazy(() => import('./pages/SkillIntelligence'));
const Recommendations = lazy(() => import('./pages/Recommendations'));
const LearningPath = lazy(() => import('./pages/LearningPath'));
const LearnResource = lazy(() => import('./pages/LearnResource'));
const DomainInsights = lazy(() => import('./pages/DomainInsights'));
const WhatIfPlanner = lazy(() => import('./pages/WhatIfPlanner'));
const Assessment = lazy(() => import('./pages/Assessment'));
const AIGuide = lazy(() => import('./pages/AIGuide'));

function AppRoutes() {
  const { onboardingComplete, learnerId, isDemoMode } = useLearner();

  return (
    <Suspense fallback={<div role="status" className="p-6">Loading…</div>}>
    <Routes>
      <Route path="/onboarding" element={onboardingComplete && learnerId && !isDemoMode ? <Navigate to="/dashboard" replace /> : <Onboarding />} />

      {/* Protected app routes */}
      {onboardingComplete && learnerId ? (
        <Route element={<AppShell />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/skills" element={<SkillIntelligence />} />
          <Route path="/recommendations" element={<Recommendations />} />
          <Route path="/path" element={<LearningPath />} />
          <Route path="/learn/:resourceId" element={<LearnResource />} />
          <Route path="/insights" element={<DomainInsights />} />
          <Route path="/what-if" element={<WhatIfPlanner />} />
          <Route path="/assessments" element={<Assessment />} />
          <Route path="/guide" element={<AIGuide />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Route>
      ) : (
        <Route path="*" element={<Navigate to="/onboarding" replace />} />
      )}
    </Routes>
    </Suspense>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AccountRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}

function AccountRoutes() {
  const { user } = useAuth();
  return (
        <LearnerProvider key={user?.id ?? "guest"}>
          <AppRoutes />
        </LearnerProvider>
  );
}

