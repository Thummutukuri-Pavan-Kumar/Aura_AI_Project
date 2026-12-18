
import {
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  createTask,
  deleteTask,
  getTask,
  getTasks,
  getWorkspaceTasks,
  updateTask,
} from './task-api'

import type {
  TaskCreateRequest,
  TaskListParams,
  TaskUpdateRequest,
  WorkspaceTaskListParams,
} from './types'

import { queryKeys } from '../../lib/query/query-keys'

export function useWorkspaceTasks(
  workspaceId: string,
  params?: WorkspaceTaskListParams,
) {
  return useQuery({
    queryKey: queryKeys.tasks.workspaceList(workspaceId, params),
    queryFn: () => getWorkspaceTasks(workspaceId, params),
    enabled: Boolean(workspaceId),
  })
}

export function useTasks(
  workspaceId: string,
  projectId: string,
  params?: TaskListParams,
) {
  return useQuery({
    queryKey: queryKeys.tasks.list(workspaceId, projectId, params),
    queryFn: () => getTasks(workspaceId, projectId, params),
    enabled: Boolean(workspaceId && projectId),
  })
}

export function useTask(
  workspaceId: string,
  projectId: string,
  taskId: string,
) {
  return useQuery({
    queryKey: queryKeys.tasks.detail(workspaceId, projectId, taskId),
    queryFn: () => getTask(workspaceId, projectId, taskId),
    enabled: Boolean(workspaceId && projectId && taskId),
  })
}

export function useCreateTask(workspaceId: string, projectId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: TaskCreateRequest) =>
      createTask(workspaceId, projectId, data),

    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['tasks', workspaceId],
      })
    },
  })
}

export function useUpdateTask(
  workspaceId: string,
  projectId: string,
  taskId: string,
) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: TaskUpdateRequest) =>
      updateTask(workspaceId, projectId, taskId, data),

    onSuccess: (task) => {
      queryClient.setQueryData(
        queryKeys.tasks.detail(workspaceId, projectId, taskId),
        task,
      )

      queryClient.invalidateQueries({
        queryKey: ['tasks', workspaceId],
      })
    },
  })
}

export function useDeleteTask(workspaceId: string, projectId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (taskId: string) =>
      deleteTask(workspaceId, projectId, taskId),

    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['tasks', workspaceId],
      })
    },
  })
}
