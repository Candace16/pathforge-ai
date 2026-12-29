import { get } from './client';

export interface FamousPerson {
  name: string;
  title: string;
  known_for: string;
}

export interface AdjacentDomain {
  name: string;
  why_relevant: string;
  transferable_skills: string[];
}

export interface DomainInsightsResponse {
  domain_name: string;
  domain_summary: string;
  famous_people: FamousPerson[];
  adjacent_domains: AdjacentDomain[];
}

export function getDomainInsights(learnerId: string): Promise<DomainInsightsResponse> {
  return get<DomainInsightsResponse>(`/api/v1/learners/${learnerId}/domain-insights`);
}
