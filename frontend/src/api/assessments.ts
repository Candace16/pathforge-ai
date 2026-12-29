import { get, post } from './client';
import type { AssessmentSummary, AssessmentDetail, GradedSubmissionResponse, AdaptResponse } from '../types';

export function listAssessments(learnerId?: string | null): Promise<AssessmentSummary[]> {
  const qs = learnerId ? `?learner_id=${learnerId}` : '';
  return get<AssessmentSummary[]>(`/api/v1/assessments${qs}`);
}

export function getAssessment(assessmentId: string): Promise<AssessmentDetail> {
  return get<AssessmentDetail>(`/api/v1/assessments/${assessmentId}`);
}

export interface GenerateAssessmentRequest {
  skill_id?: string;
  skill_name?: string;
  question_count?: number;
  title?: string;
  mini?: boolean;
}

export function generateAssessment(req: GenerateAssessmentRequest): Promise<AssessmentDetail> {
  return post<AssessmentDetail>('/api/v1/assessments/generate', req);
}

export function gradeAssessment(
  assessmentId: string,
  learnerId: string,
  answers: { question_id: string; selected_answer: string }[],
  timeSpentSeconds?: number
): Promise<GradedSubmissionResponse> {
  return post<GradedSubmissionResponse>(
    `/api/v1/assessments/${assessmentId}/grade?learner_id=${learnerId}`,
    {
      answers,
      time_spent_seconds: timeSpentSeconds || null,
    }
  );
}

export function adaptPath(learnerId: string): Promise<AdaptResponse> {
  return post<AdaptResponse>(`/api/v1/learners/${learnerId}/adapt`);
}
