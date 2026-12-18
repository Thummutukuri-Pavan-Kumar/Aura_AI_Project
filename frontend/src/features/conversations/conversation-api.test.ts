
import type {
  AxiosAdapter,
  AxiosResponse,
  InternalAxiosRequestConfig,
} from 'axios'
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
} from 'vitest'

import { apiClient } from '../../lib/api/client'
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
  ChatResponse,
  Conversation,
  ConversationListResponse,
  Message,
  MessageListResponse,
} from './types'

const originalAdapter = apiClient.defaults.adapter

const workspaceId = 'workspace-123'
const conversationId = 'conversation-456'

const mockConversation: Conversation = {
  id: conversationId,
  workspace_id: workspaceId,
  created_by: 'user-789',
  title: 'AURA Knowledge Assistant',
  visibility: 'private',
  is_archived: false,
  created_at: '2026-12-18T10:00:00Z',
  updated_at: '2026-12-18T10:05:00Z',
}

const mockUserMessage: Message = {
  id: 'message-user-001',
  conversation_id: conversationId,
  role: 'user',
  content: 'When was NovaTech founded?',
  provider: null,
  model: null,
  prompt_tokens: null,
  completion_tokens: null,
  tool_name: null,
  created_at: '2026-12-18T10:10:00Z',
}

const mockAssistantMessage: Message = {
  id: 'message-assistant-001',
  conversation_id: conversationId,
  role: 'assistant',
  content: 'NovaTech Solutions was founded in 2018.',
  provider: 'gemini',
  model: 'gemini-3.5-flash-lite',
  prompt_tokens: 120,
  completion_tokens: 35,
  tool_name: null,
  created_at: '2026-12-18T10:10:05Z',
}

function createAdapter(
  data: unknown,
  onRequest?: (config: InternalAxiosRequestConfig) => void,
): AxiosAdapter {
  return async (config) => {
    onRequest?.(config)

    const response: AxiosResponse = {
      data,
      status: 200,
      statusText: 'OK',
      headers: {},
      config,
    }

    return response
  }
}

function getRequestBody(
  config: InternalAxiosRequestConfig | undefined,
): unknown {
  if (!config?.data) {
    return undefined
  }

  return typeof config.data === 'string'
    ? JSON.parse(config.data)
    : config.data
}

describe('Conversation API', () => {
  beforeEach(() => {
    apiClient.defaults.adapter = createAdapter({})
  })

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter
  })

  it('fetches conversations with pagination and archive filters', async () => {
    const responseData: ConversationListResponse = {
      items: [mockConversation],
      total: 1,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getConversations(workspaceId, {
      limit: 20,
      offset: 10,
      include_archived: true,
    })

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/conversations`,
    )
    expect(requestConfig?.params).toEqual({
      limit: 20,
      offset: 10,
      include_archived: true,
    })
  })

  it('fetches conversations without optional parameters', async () => {
    const responseData: ConversationListResponse = {
      items: [mockConversation],
      total: 1,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getConversations(workspaceId)

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.params).toBeUndefined()
  })

  it('creates a conversation with the requested visibility', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      mockConversation,
      (config) => {
        requestConfig = config
      },
    )

    const requestData = {
      title: 'AURA Knowledge Assistant',
      visibility: 'workspace' as const,
    }

    const result = await createConversation(
      workspaceId,
      requestData,
    )

    expect(result).toEqual(mockConversation)
    expect(requestConfig?.method).toBe('post')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/conversations`,
    )
    expect(getRequestBody(requestConfig)).toEqual(requestData)
  })

  it('creates a conversation using default request data', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      mockConversation,
      (config) => {
        requestConfig = config
      },
    )

    const result = await createConversation(workspaceId)

    expect(result).toEqual(mockConversation)
    expect(getRequestBody(requestConfig)).toEqual({})
  })

  it('fetches a conversation by workspace and conversation ID', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      mockConversation,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getConversation(
      workspaceId,
      conversationId,
    )

    expect(result).toEqual(mockConversation)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/conversations/${conversationId}`,
    )
  })

  it('updates a conversation title and visibility', async () => {
    const updatedConversation: Conversation = {
      ...mockConversation,
      title: 'Updated AURA Conversation',
      visibility: 'workspace',
    }

    const requestData = {
      title: 'Updated AURA Conversation',
      visibility: 'workspace' as const,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      updatedConversation,
      (config) => {
        requestConfig = config
      },
    )

    const result = await updateConversation(
      workspaceId,
      conversationId,
      requestData,
    )

    expect(result).toEqual(updatedConversation)
    expect(requestConfig?.method).toBe('patch')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/conversations/${conversationId}`,
    )
    expect(getRequestBody(requestConfig)).toEqual(requestData)
  })

  it('archives a conversation', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      {},
      (config) => {
        requestConfig = config
      },
    )

    const result = await archiveConversation(
      workspaceId,
      conversationId,
    )

    expect(result).toBeUndefined()
    expect(requestConfig?.method).toBe('post')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/conversations/${conversationId}/archive`,
    )
  })

  it('fetches conversation messages with pagination', async () => {
    const responseData: MessageListResponse = {
      items: [mockUserMessage, mockAssistantMessage],
      total: 2,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getMessages(
      workspaceId,
      conversationId,
      {
        limit: 50,
        offset: 0,
      },
    )

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/conversations/${conversationId}/messages`,
    )
    expect(requestConfig?.params).toEqual({
      limit: 50,
      offset: 0,
    })
  })

  it('sends a chat message and returns the assistant response with citations', async () => {
    const responseData: ChatResponse = {
      user_message: mockUserMessage,
      assistant_message: mockAssistantMessage,
      sources: [
        {
          document_id: 'document-123',
          document_name: 'novatech-knowledge.pdf',
          chunk_id: 'chunk-001',
          page_start: 1,
          page_end: 2,
          similarity: 0.92,
        },
      ],
    }

    const requestData = {
      content: 'When was NovaTech founded?',
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await sendChatMessage(
      workspaceId,
      conversationId,
      requestData,
    )

    expect(result).toEqual(responseData)
    expect(result.user_message.content).toBe(
      'When was NovaTech founded?',
    )
    expect(result.assistant_message.role).toBe('assistant')
    expect(result.sources).toHaveLength(1)
    expect(result.sources[0]).toMatchObject({
      document_name: 'novatech-knowledge.pdf',
      page_start: 1,
      page_end: 2,
    })

    expect(requestConfig?.method).toBe('post')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/conversations/${conversationId}/messages`,
    )
    expect(getRequestBody(requestConfig)).toEqual(requestData)
  })

  it('propagates API errors when sending a chat message fails', async () => {
    apiClient.defaults.adapter = async () => {
      throw new Error('AI conversation request failed')
    }

    await expect(
      sendChatMessage(
        workspaceId,
        conversationId,
        { content: 'Test message' },
      ),
    ).rejects.toThrow('AI conversation request failed')
  })
})
