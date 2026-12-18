
import {
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  archiveProject,
  createProject,
  getProject,
  getProjects,
  updateProject,
} from './project-api'

import type {
  ProjectCreateRequest,
  ProjectListParams,
  ProjectUpdateRequest,
} from './types'

import { queryKeys } from '../../lib/query/query-keys'

export function useProjects(
  workspaceId: string,
  params?: ProjectListParams,
) {
  return useQuery({
    queryKey: queryKeys.projects.list(workspaceId, params),
    queryFn: () => getProjects(workspaceId, params),
    enabled: Boolean(workspaceId),
  })
}

export function useProject(workspaceId: string, projectId: string) {
  return useQuery({
    queryKey: queryKeys.projects.detail(workspaceId, projectId),
    queryFn: () => getProject(workspaceId, projectId),
    enabled: Boolean(workspaceId && projectId),
  })
}

export function useCreateProject(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: ProjectCreateRequest) =>
      createProject(workspaceId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['projects', workspaceId],
      })
    },
  })
}

export function useUpdateProject(workspaceId: string, projectId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: ProjectUpdateRequest) =>
      updateProject(workspaceId, projectId, data),
    onSuccess: (project) => {
      queryClient.setQueryData(
        queryKeys.projects.detail(workspaceId, projectId),
        project,
      )
      queryClient.invalidateQueries({
        queryKey: ['projects', workspaceId],
      })
    },
  })
}

export function useArchiveProject(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (projectId: string) =>
      archiveProject(workspaceId, projectId),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['projects', workspaceId],
      })
    },
  })
}
