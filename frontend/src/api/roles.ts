import { get, post } from './client';

export interface Role {
  id: string;
  name: string;
  description?: string;
}

export interface RoleResolveRequest {
  goal_description: string;
}

export interface RoleResolveResponse {
  candidate_role: Role | null;
  confidence: number;
  reason: string;
  multiple_candidates: Role[];
}

export function getRoles(): Promise<Role[]> {
  return get<Role[]>('/api/v1/roles');
}

export function resolveRole(data: RoleResolveRequest): Promise<RoleResolveResponse> {
  return post<RoleResolveResponse>('/api/v1/roles/resolve', data);
}
