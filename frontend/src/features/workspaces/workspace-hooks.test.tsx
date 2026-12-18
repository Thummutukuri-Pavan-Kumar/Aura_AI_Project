
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { queryKeys } from '../../lib/query/query-keys'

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

import {
  useAddWorkspaceMember,
  useCreateWorkspace,
  useRemoveWorkspaceMember,
  useUpdateWorkspace,
  useUpdateWorkspaceMemberRole,
  useWorkspace,
  useWorkspaceMembers,
  useWorkspaces,
} from './workspace-hooks'

import type {
  Workspace,
  WorkspaceListResponse,
  WorkspaceMember,
  WorkspaceMemberListResponse,
} from './types'

vi.mock('./workspace-api', () => ({
  addWorkspaceMember: vi.fn(),
  createWorkspace: vi.fn(),
  getWorkspace: vi.fn(),
  getWorkspaceMembers: vi.fn(),
  getWorkspaces: vi.fn(),
  removeWorkspaceMember: vi.fn(),
  updateWorkspace: vi.fn(),
  updateWorkspaceMemberRole: vi.fn(),
}))

const mockedWorkspaceApi = {
  addWorkspaceMember: vi.mocked(addWorkspaceMember),
  createWorkspace: vi.mocked(createWorkspace),
  getWorkspace: vi.mocked(getWorkspace),
  getWorkspaceMembers: vi.mocked(getWorkspaceMembers),
  getWorkspaces: vi.mocked(getWorkspaces),
  removeWorkspaceMember: vi.mocked(removeWorkspaceMember),
  updateWorkspace: vi.mocked(updateWorkspace),
  updateWorkspaceMemberRole: vi.mocked(updateWorkspaceMemberRole),
}

const workspace: Workspace = {
  id: 'workspace-123',
  name: 'AURA Engineering',
  owner_id: 'user-123',
  created_at: '2026-12-18T10:00:00Z',
  updated_at: '2026-12-18T10:00:00Z',
}

const workspaceList: WorkspaceListResponse = {
  items: [workspace],
  total: 1,
}

const member: WorkspaceMember = {
  id: 'membership-123',
  user_id: 'user-456',
  role: 'member',
  joined_at: '2026-12-18T10:00:00Z',
  email: 'member@example.com',
}

const memberList: WorkspaceMemberListResponse = {
  items: [member],
  total: 1,
}

function createTestQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: 0,
      },
      mutations: {
        retry: false,
      },
    },
  })
}

function createWrapper(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={client}>
        {children}
      </QueryClientProvider>
    )
  }
}

describe('workspace React Query hooks', () => {
  let queryClient: QueryClient

  beforeEach(() => {
    vi.resetAllMocks()
    queryClient = createTestQueryClient()
  })

  afterEach(() => {
    queryClient.clear()
  })

  describe('useWorkspaces', () => {
    it('fetches workspaces using the supplied pagination parameters', async () => {
      const params = {
        limit: 20,
        offset: 10,
      }

      mockedWorkspaceApi.getWorkspaces.mockResolvedValueOnce(
        workspaceList,
      )

      const { result } = renderHook(
        () => useWorkspaces(params),
        { wrapper: createWrapper(queryClient) },
      )

      await waitFor(() => {
        expect(result.current.isSuccess).toBe(true)
      })

      expect(result.current.data).toEqual(workspaceList)

      expect(mockedWorkspaceApi.getWorkspaces).toHaveBeenCalledWith(
        params,
      )
    })
  })

  describe('useWorkspace', () => {
    it('fetches workspace details using its ID', async () => {
      mockedWorkspaceApi.getWorkspace.mockResolvedValueOnce(
        workspace,
      )

      const { result } = renderHook(
        () => useWorkspace('workspace-123'),
        { wrapper: createWrapper(queryClient) },
      )

      await waitFor(() => {
        expect(result.current.isSuccess).toBe(true)
      })

      expect(result.current.data).toEqual(workspace)

      expect(mockedWorkspaceApi.getWorkspace).toHaveBeenCalledWith(
        'workspace-123',
      )
    })

    it('does not fetch workspace details when the ID is empty', () => {
      const { result } = renderHook(
        () => useWorkspace(''),
        { wrapper: createWrapper(queryClient) },
      )

      expect(result.current.fetchStatus).toBe('idle')
      expect(mockedWorkspaceApi.getWorkspace).not.toHaveBeenCalled()
    })
  })

  describe('useCreateWorkspace', () => {
    it('creates a workspace and invalidates workspace queries', async () => {
      mockedWorkspaceApi.createWorkspace.mockResolvedValueOnce(
        workspace,
      )

      const invalidateSpy = vi.spyOn(
        queryClient,
        'invalidateQueries',
      )

      const { result } = renderHook(
        () => useCreateWorkspace(),
        { wrapper: createWrapper(queryClient) },
      )

      const response = await result.current.mutateAsync({
        name: 'AURA Engineering',
      })

      expect(response).toEqual(workspace)

      expect(mockedWorkspaceApi.createWorkspace).toHaveBeenCalledWith({
        name: 'AURA Engineering',
      })

      expect(invalidateSpy).toHaveBeenCalledWith({
        queryKey: queryKeys.workspaces.all,
      })
    })

    it('propagates workspace creation errors', async () => {
      mockedWorkspaceApi.createWorkspace.mockRejectedValueOnce(
        new Error('Workspace creation failed'),
      )

      const invalidateSpy = vi.spyOn(
        queryClient,
        'invalidateQueries',
      )

      const { result } = renderHook(
        () => useCreateWorkspace(),
        { wrapper: createWrapper(queryClient) },
      )

      await expect(
        result.current.mutateAsync({
          name: 'AURA Engineering',
        }),
      ).rejects.toThrow('Workspace creation failed')

      expect(invalidateSpy).not.toHaveBeenCalled()
    })
  })

  describe('useUpdateWorkspace', () => {
    it('updates the detail cache and invalidates workspace lists', async () => {
      const updatedWorkspace: Workspace = {
        ...workspace,
        name: 'AURA Product Engineering',
      }

      queryClient.setQueryData(
        queryKeys.workspaces.detail('workspace-123'),
        workspace,
      )

      mockedWorkspaceApi.updateWorkspace.mockResolvedValueOnce(
        updatedWorkspace,
      )

      const invalidateSpy = vi.spyOn(
        queryClient,
        'invalidateQueries',
      )

      const { result } = renderHook(
        () => useUpdateWorkspace('workspace-123'),
        { wrapper: createWrapper(queryClient) },
      )

      const response = await result.current.mutateAsync({
        name: 'AURA Product Engineering',
      })

      expect(response).toEqual(updatedWorkspace)

      expect(
        queryClient.getQueryData(
          queryKeys.workspaces.detail('workspace-123'),
        ),
      ).toEqual(updatedWorkspace)

      expect(mockedWorkspaceApi.updateWorkspace).toHaveBeenCalledWith(
        'workspace-123',
        { name: 'AURA Product Engineering' },
      )

      expect(invalidateSpy).toHaveBeenCalledWith({
        queryKey: queryKeys.workspaces.lists(),
      })
    })
  })

  describe('useWorkspaceMembers', () => {
    it('fetches members belonging to a workspace', async () => {
      mockedWorkspaceApi.getWorkspaceMembers.mockResolvedValueOnce(
        memberList,
      )

      const { result } = renderHook(
        () => useWorkspaceMembers('workspace-123'),
        { wrapper: createWrapper(queryClient) },
      )

      await waitFor(() => {
        expect(result.current.isSuccess).toBe(true)
      })

      expect(result.current.data).toEqual(memberList)

      expect(
        mockedWorkspaceApi.getWorkspaceMembers,
      ).toHaveBeenCalledWith('workspace-123')
    })
  })

  describe('useAddWorkspaceMember', () => {
    it('adds a member and invalidates the correct members query', async () => {
      mockedWorkspaceApi.addWorkspaceMember.mockResolvedValueOnce(
        member,
      )

      const invalidateSpy = vi.spyOn(
        queryClient,
        'invalidateQueries',
      )

      const { result } = renderHook(
        () => useAddWorkspaceMember('workspace-123'),
        { wrapper: createWrapper(queryClient) },
      )

      const response = await result.current.mutateAsync({
        email: 'member@example.com',
      })

      expect(response).toEqual(member)

      expect(mockedWorkspaceApi.addWorkspaceMember).toHaveBeenCalledWith(
        'workspace-123',
        { email: 'member@example.com' },
      )

      expect(invalidateSpy).toHaveBeenCalledWith({
        queryKey: queryKeys.workspaces.members('workspace-123'),
      })
    })
  })

  describe('useUpdateWorkspaceMemberRole', () => {
    it('updates a member role and invalidates the correct members query', async () => {
      const updatedMember: WorkspaceMember = {
        ...member,
        role: 'admin',
      }

      mockedWorkspaceApi.updateWorkspaceMemberRole.mockResolvedValueOnce(
        updatedMember,
      )

      const invalidateSpy = vi.spyOn(
        queryClient,
        'invalidateQueries',
      )

      const { result } = renderHook(
        () => useUpdateWorkspaceMemberRole('workspace-123'),
        { wrapper: createWrapper(queryClient) },
      )

      const response = await result.current.mutateAsync({
        userId: 'user-456',
        data: { role: 'admin' },
      })

      expect(response).toEqual(updatedMember)

      expect(
        mockedWorkspaceApi.updateWorkspaceMemberRole,
      ).toHaveBeenCalledWith(
        'workspace-123',
        'user-456',
        { role: 'admin' },
      )

      expect(invalidateSpy).toHaveBeenCalledWith({
        queryKey: queryKeys.workspaces.members('workspace-123'),
      })
    })
  })

  describe('useRemoveWorkspaceMember', () => {
    it('removes a member and invalidates the correct members query', async () => {
      mockedWorkspaceApi.removeWorkspaceMember.mockResolvedValueOnce(
        undefined,
      )

      const invalidateSpy = vi.spyOn(
        queryClient,
        'invalidateQueries',
      )

      const { result } = renderHook(
        () => useRemoveWorkspaceMember('workspace-123'),
        { wrapper: createWrapper(queryClient) },
      )

      await expect(
        result.current.mutateAsync('user-456'),
      ).resolves.toBeUndefined()

      expect(
        mockedWorkspaceApi.removeWorkspaceMember,
      ).toHaveBeenCalledWith('workspace-123', 'user-456')

      expect(invalidateSpy).toHaveBeenCalledWith({
        queryKey: queryKeys.workspaces.members('workspace-123'),
      })
    })
  })
})
