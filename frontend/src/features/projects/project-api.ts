
import { apiClient } from '../../lib/api/client'

import type {
  Project,
  ProjectCreateRequest,
  ProjectListParams,
  ProjectListResponse,
  ProjectUpdateRequest,
} from './types'

export async function getProjects(
  workspaceId: string,
  params?: ProjectListParams,
): Promise<ProjectListResponse> {
  const response = await apiClient.get<ProjectListResponse>(
    `/workspaces/${workspaceId}/projects`,
    { params },
  )
  return response.data
}

export async function createProject(
  workspaceId: string,
  data: ProjectCreateRequest,
): Promise<Project> {
  const response = await apiClient.post<Project>(
    `/workspaces/${workspaceId}/projects`,
    data,
  )
  return response.data
}

export async function getProject(
  workspaceId: string,
  projectId: string,
): Promise<Project> {
  const response = await apiClient.get<Project>(
    `/workspaces/${workspaceId}/projects/${projectId}`,
  )
  return response.data
}

export async function updateProject(
  workspaceId: string,
  projectId: string,
  data: ProjectUpdateRequest,
): Promise<Project> {
  const response = await apiClient.patch<Project>(
    `/workspaces/${workspaceId}/projects/${projectId}`,
    data,
  )
  return response.data
}

export async function archiveProject(
  workspaceId: string,
  projectId: string,
): Promise<void> {
  await apiClient.post(
    `/workspaces/${workspaceId}/projects/${projectId}/archive`,
  )
}
