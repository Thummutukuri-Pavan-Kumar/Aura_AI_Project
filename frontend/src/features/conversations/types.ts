export type ConversationVisibility = 'private' | 'workspace'

export type MessageRole = 'user' | 'assistant' | 'tool'

export interface Conversation {
  id: string
  workspace_id: string
  created_by: string
  title: string
  visibility: ConversationVisibility
  is_archived: boolean
  created_at: string
  updated_at: string
}

export interface ConversationListResponse {
  items: Conversation[]
  total: number
}

export interface ConversationCreateRequest {
  title?: string
  visibility?: ConversationVisibility
}

export interface ConversationUpdateRequest {
  title?: string
  visibility?: ConversationVisibility
}

export interface Message {
  id: string
  conversation_id: string
  role: MessageRole
  content: string
  provider: string | null
  model: string | null
  prompt_tokens: number | null
  completion_tokens: number | null
  tool_name: string | null
  created_at: string
}

export interface MessageListResponse {
  items: Message[]
  total: number
}

export interface ChatMessageCreateRequest {
  content: string
}

export interface ChatSource {
  document_id: string
  document_name: string
  chunk_id: string
  page_start: number | null
  page_end: number | null
  similarity: number
}

export interface ChatResponse {
  user_message: Message
  assistant_message: Message
  sources: ChatSource[]
}

export interface ConversationListParams {
  limit?: number
  offset?: number
  include_archived?: boolean
}

export interface MessageListParams {
  limit?: number
  offset?: number
}
