import { get } from './client';

export function getSkillPrerequisites(skillId: string): Promise<string[]> {
  return get<string[]>(`/api/v1/skills/${skillId}/prerequisites`);
}

export function getSkillDependents(skillId: string): Promise<string[]> {
  return get<string[]>(`/api/v1/skills/${skillId}/dependents`);
}
