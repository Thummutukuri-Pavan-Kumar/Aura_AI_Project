export type WorkspaceRole = 'owner' | 'admin' | 'member'

export interface Workspace {
  id: string
  name: string
  owner_id: string
  created_at: string
  updated_at: string
}

export interface WorkspaceMember {
  id: string
  user_id: string
  role: WorkspaceRole
  joined_at: string
  email: string
}

export interface WorkspaceListResponse {
  items: Workspace[]
  total: number
}

export interface WorkspaceMemberListResponse {
  items: WorkspaceMember[]
  total: number
}

export interface WorkspaceCreateRequest {
  name: string
}

export interface WorkspaceUpdateRequest {
  name: string
}

export interface AddWorkspaceMemberRequest {
  email: string
}

export interface UpdateWorkspaceMemberRoleRequest {
  role: Exclude<WorkspaceRole, 'owner'>
}

export interface PaginationParams {
  limit?: number
  offset?: number
}
