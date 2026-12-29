import { get, post } from './client';
import type { LearnerSummary, LearnerSkillState, SkillGapsResponse } from '../types';

export interface OnboardLearnerRequest {
  display_name?: string;
  goal_description: string;
  goal_details?: string;
  target_role_id?: string;
  experience_level?: string;
  weekly_learning_hours?: number;
  target_completion_date?: string;
  target_duration_weeks?: number;
  learning_preference?: string;
  known_skills: string[];
  interests: string[];
}

export interface OnboardLearnerResponse {
  learner_id: string;
  profile: any;
  goal_id: string;
}

export function createLearner(data: OnboardLearnerRequest): Promise<OnboardLearnerResponse> {
  return post<OnboardLearnerResponse>('/api/v1/learners', data);
}

export function getCurrentLearner(): Promise<OnboardLearnerResponse> {
  return get<OnboardLearnerResponse>('/api/v1/learners/me');
}

export function getLearnerSummary(learnerId: string): Promise<LearnerSummary> {
  return get<LearnerSummary>(`/api/v1/learners/${learnerId}`);
}

export function getLearnerSkills(learnerId: string): Promise<LearnerSkillState[]> {
  return get<LearnerSkillState[]>(`/api/v1/learners/${learnerId}/skills`);
}

export function getLearnerSkillGaps(learnerId: string): Promise<SkillGapsResponse> {
  return get<SkillGapsResponse>(`/api/v1/learners/${learnerId}/skill-gaps`);
}
