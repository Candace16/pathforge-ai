import { get, post } from './client';
import type { LearningPathResponse, PathSummary, PathSimulationRequest, PathSimulationResponse } from '../types';

export function createLearningPath(learnerId: string): Promise<LearningPathResponse> {
  return post<LearningPathResponse>(`/api/v1/learners/${learnerId}/paths`);
}

export function getCurrentPath(learnerId: string): Promise<LearningPathResponse> {
  return get<LearningPathResponse>(`/api/v1/learners/${learnerId}/paths/current`);
}

export function getPathVersions(learnerId: string): Promise<PathSummary[]> {
  return get<PathSummary[]>(`/api/v1/learners/${learnerId}/paths`);
}

export function getPathById(learnerId: string, pathId: string): Promise<LearningPathResponse> {
  return get<LearningPathResponse>(`/api/v1/learners/${learnerId}/paths/${pathId}`);
}

export function simulatePath(
  learnerId: string,
  request: PathSimulationRequest
): Promise<PathSimulationResponse> {
  return post<PathSimulationResponse>(`/api/v1/learners/${learnerId}/paths/simulate`, request);
}
