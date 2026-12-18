
import {
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  archiveConversation,
  createConversation,
  getConversation,
  getConversations,
  getMessages,
  sendChatMessage,
  updateConversation,
} from './conversation-api'

import type {
  ChatMessageCreateRequest,
  ConversationCreateRequest,
  ConversationListParams,
  ConversationUpdateRequest,
  MessageListParams,
} from './types'

import { queryKeys } from '../../lib/query/query-keys'

export function useConversations(
  workspaceId: string,
  params?: ConversationListParams,
) {
  return useQuery({
    queryKey: queryKeys.conversations.list(workspaceId, params),
    queryFn: () => getConversations(workspaceId, params),
    enabled: Boolean(workspaceId),
  })
}

export function useConversation(
  workspaceId: string,
  conversationId: string,
) {
  return useQuery({
    queryKey: queryKeys.conversations.detail(workspaceId, conversationId),
    queryFn: () => getConversation(workspaceId, conversationId),
    enabled: Boolean(workspaceId && conversationId),
  })
}

export function useCreateConversation(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: ConversationCreateRequest = {}) =>
      createConversation(workspaceId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['conversations', workspaceId],
      })
    },
  })
}

export function useUpdateConversation(
  workspaceId: string,
  conversationId: string,
) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: ConversationUpdateRequest) =>
      updateConversation(workspaceId, conversationId, data),
    onSuccess: (conversation) => {
      queryClient.setQueryData(
        queryKeys.conversations.detail(workspaceId, conversationId),
        conversation,
      )
      queryClient.invalidateQueries({
        queryKey: ['conversations', workspaceId],
      })
    },
  })
}

export function useArchiveConversation(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (conversationId: string) =>
      archiveConversation(workspaceId, conversationId),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['conversations', workspaceId],
      })
    },
  })
}

export function useMessages(
  workspaceId: string,
  conversationId: string,
  params?: MessageListParams,
) {
  return useQuery({
    queryKey: queryKeys.conversations.messages(
      workspaceId,
      conversationId,
      params,
    ),
    queryFn: () => getMessages(workspaceId, conversationId, params),
    enabled: Boolean(workspaceId && conversationId),
  })
}

export function useSendChatMessage(
  workspaceId: string,
  conversationId: string,
) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: ChatMessageCreateRequest) =>
      sendChatMessage(workspaceId, conversationId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['conversations', workspaceId, conversationId],
      })
      queryClient.invalidateQueries({
        queryKey: ['conversations', workspaceId],
      })
    },
  })
}
