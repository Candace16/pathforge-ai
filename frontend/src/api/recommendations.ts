import { get } from './client';
import type { RecommendationsResponse } from '../types';

export function getLearnerRecommendations(
  learnerId: string,
  topK: number = 8,
  topSkills: number = 3,
  mode: 'baseline' | 'hybrid' = 'hybrid'
): Promise<RecommendationsResponse[]> {
  return get<RecommendationsResponse[]>(
    `/api/v1/learners/${learnerId}/recommendations?top_k=${topK}&top_skills=${topSkills}&mode=${mode}`
  );
}
