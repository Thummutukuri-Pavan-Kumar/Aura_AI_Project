
import { apiClient } from '../../lib/api/client'

import type {
  Task,
  TaskCreateRequest,
  TaskListParams,
  TaskListResponse,
  TaskUpdateRequest,
  WorkspaceTaskListParams,
} from './types'

export async function getWorkspaceTasks(
  workspaceId: string,
  params?: WorkspaceTaskListParams,
): Promise<TaskListResponse> {
  const response = await apiClient.get<TaskListResponse>(
    `/workspaces/${workspaceId}/tasks`,
    { params },
  )

  return response.data
}

export async function getTasks(
  workspaceId: string,
  projectId: string,
  params?: TaskListParams,
): Promise<TaskListResponse> {
  const response = await apiClient.get<TaskListResponse>(
    `/workspaces/${workspaceId}/projects/${projectId}/tasks`,
    { params },
  )

  return response.data
}

export async function createTask(
  workspaceId: string,
  projectId: string,
  data: TaskCreateRequest,
): Promise<Task> {
  const response = await apiClient.post<Task>(
    `/workspaces/${workspaceId}/projects/${projectId}/tasks`,
    data,
  )

  return response.data
}

export async function getTask(
  workspaceId: string,
  projectId: string,
  taskId: string,
): Promise<Task> {
  const response = await apiClient.get<Task>(
    `/workspaces/${workspaceId}/projects/${projectId}/tasks/${taskId}`,
  )

  return response.data
}

export async function updateTask(
  workspaceId: string,
  projectId: string,
  taskId: string,
  data: TaskUpdateRequest,
): Promise<Task> {
  const response = await apiClient.patch<Task>(
    `/workspaces/${workspaceId}/projects/${projectId}/tasks/${taskId}`,
    data,
  )

  return response.data
}

export async function deleteTask(
  workspaceId: string,
  projectId: string,
  taskId: string,
): Promise<void> {
  await apiClient.delete(
    `/workspaces/${workspaceId}/projects/${projectId}/tasks/${taskId}`,
  )
}
