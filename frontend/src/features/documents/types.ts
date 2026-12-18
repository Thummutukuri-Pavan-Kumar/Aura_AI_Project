export type DocumentStatus =
  | 'uploaded'
  | 'queued'
  | 'processing'
  | 'completed'
  | 'failed'

export interface DocumentUploadResponse {
  id: string
  workspace_id: string
  original_filename: string
  content_type: string
  file_size_bytes: number
  sha256: string
  status: DocumentStatus
  chunk_count: number
  created_at: string
}

export interface Document {
  id: string
  workspace_id: string
  uploaded_by: string
  original_filename: string
  content_type: string
  file_size_bytes: number
  sha256: string
  status: DocumentStatus
  page_count: number | null
  chunk_count: number
  error_message: string | null
  created_at: string
  updated_at: string
}

export interface DocumentListResponse {
  items: Document[]
  total: number
}

export interface DocumentDeleteResponse {
  id: string
  message: string
}

export interface DocumentListParams {
  page?: number
  page_size?: number
}
