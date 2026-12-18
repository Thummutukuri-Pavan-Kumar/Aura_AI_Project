
import {
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  addWorkspaceMember,
  createWorkspace,
  getWorkspace,
  getWorkspaceMembers,
  getWorkspaces,
  removeWorkspaceMember,
  updateWorkspace,
  updateWorkspaceMemberRole,
} from './workspace-api'

import type {
  AddWorkspaceMemberRequest,
  PaginationParams,
  UpdateWorkspaceMemberRoleRequest,
  WorkspaceCreateRequest,
  WorkspaceUpdateRequest,
} from './types'

import { queryKeys } from '../../lib/query/query-keys'

export function useWorkspaces(params?: PaginationParams) {
  return useQuery({
    queryKey: queryKeys.workspaces.list(params),
    queryFn: () => getWorkspaces(params),
  })
}

export function useWorkspace(workspaceId: string) {
  return useQuery({
    queryKey: queryKeys.workspaces.detail(workspaceId),
    queryFn: () => getWorkspace(workspaceId),
    enabled: Boolean(workspaceId),
  })
}

export function useCreateWorkspace() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: WorkspaceCreateRequest) => createWorkspace(data),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: queryKeys.workspaces.all,
      })
    },
  })
}

export function useUpdateWorkspace(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: WorkspaceUpdateRequest) =>
      updateWorkspace(workspaceId, data),
    onSuccess: (workspace) => {
      queryClient.setQueryData(
        queryKeys.workspaces.detail(workspaceId),
        workspace,
      )
      queryClient.invalidateQueries({
        queryKey: queryKeys.workspaces.lists(),
      })
    },
  })
}

export function useWorkspaceMembers(workspaceId: string) {
  return useQuery({
    queryKey: queryKeys.workspaces.members(workspaceId),
    queryFn: () => getWorkspaceMembers(workspaceId),
    enabled: Boolean(workspaceId),
  })
}

export function useAddWorkspaceMember(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: AddWorkspaceMemberRequest) =>
      addWorkspaceMember(workspaceId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: queryKeys.workspaces.members(workspaceId),
      })
    },
  })
}

export function useUpdateWorkspaceMemberRole(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      userId,
      data,
    }: {
      userId: string
      data: UpdateWorkspaceMemberRoleRequest
    }) => updateWorkspaceMemberRole(workspaceId, userId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: queryKeys.workspaces.members(workspaceId),
      })
    },
  })
}

export function useRemoveWorkspaceMember(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (userId: string) =>
      removeWorkspaceMember(workspaceId, userId),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: queryKeys.workspaces.members(workspaceId),
      })
    },
  })
}
