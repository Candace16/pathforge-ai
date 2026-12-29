import { post } from './client';
import type { AssistantChatRequest, AssistantChatResponse } from '../types';

export function chatWithAssistant(
  message: string,
  learnerId?: string | null,
  conversationId?: string | null
): Promise<AssistantChatResponse> {
  const body: AssistantChatRequest = { message };
  if (learnerId) body.learner_id = learnerId;
  if (conversationId) body.conversation_id = conversationId;
  return post<AssistantChatResponse>('/api/v1/assistant/chat', body);
}
