
import { apiClient } from '../../lib/api/client'

import type {
  ChatMessageCreateRequest,
  ChatResponse,
  Conversation,
  ConversationCreateRequest,
  ConversationListParams,
  ConversationListResponse,
  ConversationUpdateRequest,
  MessageListParams,
  MessageListResponse,
} from './types'

export async function getConversations(
  workspaceId: string,
  params?: ConversationListParams,
): Promise<ConversationListResponse> {
  const response = await apiClient.get<ConversationListResponse>(
    `/workspaces/${workspaceId}/conversations`,
    { params },
  )
  return response.data
}

export async function createConversation(
  workspaceId: string,
  data: ConversationCreateRequest = {},
): Promise<Conversation> {
  const response = await apiClient.post<Conversation>(
    `/workspaces/${workspaceId}/conversations`,
    data,
  )
  return response.data
}

export async function getConversation(
  workspaceId: string,
  conversationId: string,
): Promise<Conversation> {
  const response = await apiClient.get<Conversation>(
    `/workspaces/${workspaceId}/conversations/${conversationId}`,
  )
  return response.data
}

export async function updateConversation(
  workspaceId: string,
  conversationId: string,
  data: ConversationUpdateRequest,
): Promise<Conversation> {
  const response = await apiClient.patch<Conversation>(
    `/workspaces/${workspaceId}/conversations/${conversationId}`,
    data,
  )
  return response.data
}

export async function archiveConversation(
  workspaceId: string,
  conversationId: string,
): Promise<void> {
  await apiClient.post(
    `/workspaces/${workspaceId}/conversations/${conversationId}/archive`,
  )
}

export async function getMessages(
  workspaceId: string,
  conversationId: string,
  params?: MessageListParams,
): Promise<MessageListResponse> {
  const response = await apiClient.get<MessageListResponse>(
    `/workspaces/${workspaceId}/conversations/${conversationId}/messages`,
    { params },
  )
  return response.data
}

export async function sendChatMessage(
  workspaceId: string,
  conversationId: string,
  data: ChatMessageCreateRequest,
): Promise<ChatResponse> {
  const response = await apiClient.post<ChatResponse>(
    `/workspaces/${workspaceId}/conversations/${conversationId}/messages`,
    data,
  )
  return response.data
}
