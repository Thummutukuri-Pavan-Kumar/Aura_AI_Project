export interface Project {
  id: string
  workspace_id: string
  name: string
  description: string | null
  created_by: string
  is_archived: boolean
  created_at: string
  updated_at: string
}

export interface ProjectListResponse {
  items: Project[]
  total: number
}

export interface ProjectCreateRequest {
  name: string
  description?: string | null
}

export interface ProjectUpdateRequest {
  name?: string
  description?: string | null
}

export interface ProjectListParams {
  limit?: number
  offset?: number
  include_archived?: boolean
}
