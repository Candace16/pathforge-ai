/* ============================================================
   PathForge AI — TypeScript Types
   Matches FastAPI backend schemas exactly.
   ============================================================ */

// ── Learner ──────────────────────────────────────────────────

export interface LearnerProfile {
  id: string;
  user_id: string;
  display_name: string | null;
  experience_level: string | null;
  weekly_learning_hours: number | null;
  target_completion_date: string | null;
  learning_preference: string | null;
}

export interface GoalSummary {
  id: string;
  title: string;
  target_role_id: string | null;
  target_role: string | null;
  status: string;
}

export interface LearnerSummary {
  profile: LearnerProfile;
  active_goal: GoalSummary | null;
}

// ── Skills ───────────────────────────────────────────────────

export interface LearnerSkillState {
  skill_id: string;
  skill_name: string;
  mastery: number;
  confidence: number;
  target_mastery: number;
  evidence_count: number;
  last_assessed_at: string | null;
}

export interface SkillGap {
  skill_id: string;
  skill_name: string;
  current_mastery: number;
  target_mastery: number;
  gap: number;
  importance: number;
  confidence: number;
  prerequisite_impact: number;
  priority_v1: number;
  priority_v2: number;
  impacting_downstream_skills: string[];
  knowledge_status: string;
  assessed: boolean;
}

export interface SkillGapsResponse {
  learner_id: string;
  goal: GoalSummary | null;
  skill_gaps: SkillGap[];
}

// ── Recommendations ──────────────────────────────────────────

export interface RecommendationFeatures {
  semantic_similarity: number;
  skill_coverage: number;
  prerequisite_fit: number;
  difficulty_fit: number;
  time_fit: number;
  quality: number;
  preference_fit: number;
  redundancy_penalty: number;
}

export interface RecommendationReason {
  factor: string;
  value: number;
  message: string;
}

export interface RecommendedResource {
  resource_id: string;
  title: string;
  resource_type: string;
  provider: string | null;
  url: string | null;
  estimated_hours: number | null;
  difficulty: number | null;
  matched_skill: string;
  skill_coverage: number;
  similarity: number;
  score: number;
  features: RecommendationFeatures;
  reasons: RecommendationReason[];
}

export interface RecommendationTargetSkill {
  skill_id: string;
  skill_name: string;
  priority_v2: number | null;
}

export interface RecommendationsResponse {
  learner_id: string;
  target_skill: RecommendationTargetSkill;
  mode: string;
  recommendations: RecommendedResource[];
}

// ── Learning Path ────────────────────────────────────────────

export interface PathUnit {
  sequence: number;
  skill_id: string | null;
  skill_name: string | null;
  resource_id: string | null;
  resource_title: string | null;
  url: string | null;
  item_type: string;
  estimated_hours: number | null;
  is_milestone: boolean;
  rationale: string;
  covers_additional_skills: string[];
  recommendation_score: number | null;
  recommendation_reasons: string[] | null;
}

export interface PathFeasibility {
  status: string;
  estimated_hours: number;
  estimated_weeks: number;
  available_weeks: number | null;
  weekly_hours: number | null;
  message: string;
}

export interface LearningPathResponse {
  path_id: string;
  learner_id: string;
  goal_id: string;
  goal_title: string;
  role_name: string | null;
  version: number;
  status: string;
  feasibility: PathFeasibility;
  milestone_count: number;
  unit_count: number;
  units: PathUnit[];
  skills_mastered: string[];
  skills_learning: string[];
  skills_unavailable: string[];
}

export interface PathSummary {
  path_id: string;
  version: number;
  status: string;
  estimated_hours: number | null;
  estimated_weeks: number | null;
  unit_count: number;
  created_at: string;
}

// ── Simulation ───────────────────────────────────────────────

export interface PathSimulationRequest {
  weekly_learning_hours?: number | null;
  target_date?: string | null;
  target_duration_weeks?: number | null;
  include_optional?: boolean;
  skill_scope?: string[] | null;
}

export interface PathSummaryStats {
  estimated_hours: number;
  estimated_weeks: number;
  weekly_learning_hours: number | null;
  target_date: string | null;
  feasibility_status: string;
  skill_count: number;
  unit_count: number;
}

export interface PathDifferences {
  hours_delta: number;
  weeks_delta: number;
  feasibility_changed: boolean;
  newly_feasible: boolean;
  newly_infeasible: boolean;
  added_skills: string[];
  removed_skills: string[];
  reordered_skills: string[];
  changed_resources: string[];
}

export interface PathSimulationResponse {
  learner_id: string;
  goal: { id: string; title: string; target_role: string };
  baseline: PathSummaryStats;
  scenario: PathSummaryStats;
  differences: PathDifferences;
  scenario_parameters: PathSimulationRequest;
  llm_analysis?: string | null;
  feasibility_score?: number | null;
  feasibility_verdict?: string | null;
  baseline_path?: LearningPathResponse | null;
  scenario_path?: LearningPathResponse | null;
}

// ── Assessment ───────────────────────────────────────────────

export interface AssessmentQuestionOption {
  key: string;
  text: string;
}

export interface AssessmentQuestion {
  id: string;
  question: string;
  options: AssessmentQuestionOption[] | null;
  difficulty: number | null;
}

export interface AssessmentSummary {
  id: string;
  title: string;
  description: string | null;
  skill_id: string;
  skill_name: string | null;
  difficulty: number | null;
  question_count: number;
  created_at: string;
}

export interface AssessmentDetail {
  id: string;
  title: string;
  description: string | null;
  skill_id: string;
  skill_name: string | null;
  difficulty: number | null;
  questions: AssessmentQuestion[];
  created_at: string;
}

export interface QuestionResult {
  question_id: string;
  selected_answer: string;
  correct_answer: string;
  is_correct: boolean;
  explanation: string | null;
}

export interface MasteryUpdateDetail {
  previous_mastery: number;
  new_mastery: number;
  mastery_delta: number;
  target_mastery: number;
  confidence: number;
  evidence_count: number;
}

export interface GradedSubmissionResponse {
  assessment_id: string;
  skill_id: string;
  score: number;
  correct_count: number;
  total_count: number;
  question_results: QuestionResult[];
  mastery_update: MasteryUpdateDetail;
  replanned: boolean;
  replan_reason: string;
  active_path_version: number;
  old_path_version: number | null;
  new_path_version: number | null;
}

// ── Assistant ────────────────────────────────────────────────

export interface AssistantChatRequest {
  message: string;
  conversation_id?: string | null;
  learner_id?: string | null;
}

export interface AssistantChatResponse {
  message: string;
  tool_calls_used: string[];
  action_taken: string | null;
  conversation_id: string | null;
}

// ── Adaptive ─────────────────────────────────────────────────

export interface AdaptResponse {
  replanned: boolean;
  old_path_id: string | null;
  new_path_id: string | null;
  old_version: number | null;
  new_version: number | null;
  replan_reason: string;
}

// ── Onboarding (frontend-only state) ─────────────────────────

export interface OnboardingState {
  goal: string;
  experience: string;
  skills: string[];
  interests: string[];
  learningPreference: string;
  weeklyHours: number;
  targetDate: string;
  durationWeeks: number | null;
}

// ── UI State ─────────────────────────────────────────────────

export interface ApiState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  toolCalls?: string[];
  timestamp: Date;
}
