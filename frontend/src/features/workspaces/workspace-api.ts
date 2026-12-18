
import { apiClient } from '../../lib/api/client'

import type {
  AddWorkspaceMemberRequest,
  PaginationParams,
  UpdateWorkspaceMemberRoleRequest,
  Workspace,
  WorkspaceCreateRequest,
  WorkspaceListResponse,
  WorkspaceMember,
  WorkspaceMemberListResponse,
  WorkspaceUpdateRequest,
} from './types'

export async function getWorkspaces(
  params?: PaginationParams,
): Promise<WorkspaceListResponse> {
  const response = await apiClient.get<WorkspaceListResponse>(
    '/workspaces',
    { params },
  )
  return response.data
}

export async function createWorkspace(
  data: WorkspaceCreateRequest,
): Promise<Workspace> {
  const response = await apiClient.post<Workspace>('/workspaces', data)
  return response.data
}

export async function getWorkspace(
  workspaceId: string,
): Promise<Workspace> {
  const response = await apiClient.get<Workspace>(
    `/workspaces/${workspaceId}`,
  )
  return response.data
}

export async function updateWorkspace(
  workspaceId: string,
  data: WorkspaceUpdateRequest,
): Promise<Workspace> {
  const response = await apiClient.patch<Workspace>(
    `/workspaces/${workspaceId}`,
    data,
  )
  return response.data
}

export async function getWorkspaceMembers(
  workspaceId: string,
): Promise<WorkspaceMemberListResponse> {
  const response = await apiClient.get<WorkspaceMemberListResponse>(
    `/workspaces/${workspaceId}/members`,
  )
  return response.data
}

export async function addWorkspaceMember(
  workspaceId: string,
  data: AddWorkspaceMemberRequest,
): Promise<WorkspaceMember> {
  const response = await apiClient.post<WorkspaceMember>(
    `/workspaces/${workspaceId}/members`,
    data,
  )
  return response.data
}

export async function updateWorkspaceMemberRole(
  workspaceId: string,
  userId: string,
  data: UpdateWorkspaceMemberRoleRequest,
): Promise<WorkspaceMember> {
  const response = await apiClient.patch<WorkspaceMember>(
    `/workspaces/${workspaceId}/members/${userId}/role`,
    data,
  )
  return response.data
}

export async function removeWorkspaceMember(
  workspaceId: string,
  userId: string,
): Promise<void> {
  await apiClient.delete(
    `/workspaces/${workspaceId}/members/${userId}`,
  )
}
