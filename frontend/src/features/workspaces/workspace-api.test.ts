import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient } from '../../lib/api/client'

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
  Workspace,
  WorkspaceMember,
  WorkspaceListResponse,
  WorkspaceMemberListResponse,
} from './types'

vi.mock('../../lib/api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}))

const mockedApiClient = vi.mocked(apiClient)

const workspace: Workspace = {
  id: 'workspace-123',
  name: 'AURA Engineering',
  owner_id: 'user-123',
  created_at: '2026-12-18T10:00:00Z',
  updated_at: '2026-12-18T10:00:00Z',
}

const workspaceMember: WorkspaceMember = {
  id: 'membership-123',
  user_id: 'user-456',
  role: 'member',
  joined_at: '2026-12-18T10:00:00Z',
  email: 'member@example.com',
}

const workspaceList: WorkspaceListResponse = {
  items: [workspace],
  total: 1,
}

const workspaceMemberList: WorkspaceMemberListResponse = {
  items: [workspaceMember],
  total: 1,
}

describe('workspace API', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  describe('getWorkspaces', () => {
    it('fetches workspaces with pagination parameters', async () => {
      const params = {
        limit: 20,
        offset: 10,
      }

      mockedApiClient.get.mockResolvedValueOnce({
        data: workspaceList,
      } as never)

      const result = await getWorkspaces(params)

      expect(mockedApiClient.get).toHaveBeenCalledWith(
        '/workspaces',
        { params },
      )
      expect(result).toEqual(workspaceList)
    })

    it('fetches workspaces without optional pagination parameters', async () => {
      mockedApiClient.get.mockResolvedValueOnce({
        data: workspaceList,
      } as never)

      const result = await getWorkspaces()

      expect(mockedApiClient.get).toHaveBeenCalledWith(
        '/workspaces',
        { params: undefined },
      )
      expect(result).toEqual(workspaceList)
    })
  })

  describe('createWorkspace', () => {
    it('creates a workspace and returns the created workspace', async () => {
      const request = {
        name: 'AURA Engineering',
      }

      mockedApiClient.post.mockResolvedValueOnce({
        data: workspace,
      } as never)

      const result = await createWorkspace(request)

      expect(mockedApiClient.post).toHaveBeenCalledWith(
        '/workspaces',
        request,
      )
      expect(result).toEqual(workspace)
    })
  })

  describe('getWorkspace', () => {
    it('fetches a workspace by its ID', async () => {
      mockedApiClient.get.mockResolvedValueOnce({
        data: workspace,
      } as never)

      const result = await getWorkspace('workspace-123')

      expect(mockedApiClient.get).toHaveBeenCalledWith(
        '/workspaces/workspace-123',
      )
      expect(result).toEqual(workspace)
    })
  })

  describe('updateWorkspace', () => {
    it('updates a workspace and returns the updated workspace', async () => {
      const request = {
        name: 'AURA Product Engineering',
      }

      const updatedWorkspace = {
        ...workspace,
        name: request.name,
      }

      mockedApiClient.patch.mockResolvedValueOnce({
        data: updatedWorkspace,
      } as never)

      const result = await updateWorkspace(
        'workspace-123',
        request,
      )

      expect(mockedApiClient.patch).toHaveBeenCalledWith(
        '/workspaces/workspace-123',
        request,
      )
      expect(result).toEqual(updatedWorkspace)
    })
  })

  describe('getWorkspaceMembers', () => {
    it('fetches members belonging to a workspace', async () => {
      mockedApiClient.get.mockResolvedValueOnce({
        data: workspaceMemberList,
      } as never)

      const result = await getWorkspaceMembers('workspace-123')

      expect(mockedApiClient.get).toHaveBeenCalledWith(
        '/workspaces/workspace-123/members',
      )
      expect(result).toEqual(workspaceMemberList)
    })
  })

  describe('addWorkspaceMember', () => {
    it('adds a member using their email address', async () => {
      const request = {
        email: 'member@example.com',
      }

      mockedApiClient.post.mockResolvedValueOnce({
        data: workspaceMember,
      } as never)

      const result = await addWorkspaceMember(
        'workspace-123',
        request,
      )

      expect(mockedApiClient.post).toHaveBeenCalledWith(
        '/workspaces/workspace-123/members',
        request,
      )
      expect(result).toEqual(workspaceMember)
    })
  })

  describe('updateWorkspaceMemberRole', () => {
    it('updates a workspace member role', async () => {
      const request = {
        role: 'admin' as const,
      }

      const updatedMember = {
        ...workspaceMember,
        role: 'admin' as const,
      }

      mockedApiClient.patch.mockResolvedValueOnce({
        data: updatedMember,
      } as never)

      const result = await updateWorkspaceMemberRole(
        'workspace-123',
        'user-456',
        request,
      )

      expect(mockedApiClient.patch).toHaveBeenCalledWith(
        '/workspaces/workspace-123/members/user-456/role',
        request,
      )
      expect(result).toEqual(updatedMember)
    })
  })

  describe('removeWorkspaceMember', () => {
    it('removes a member from a workspace', async () => {
      mockedApiClient.delete.mockResolvedValueOnce(
        undefined as never,
      )

      await expect(
        removeWorkspaceMember('workspace-123', 'user-456'),
      ).resolves.toBeUndefined()

      expect(mockedApiClient.delete).toHaveBeenCalledWith(
        '/workspaces/workspace-123/members/user-456',
      )
    })
  })

  describe('error handling', () => {
    it('propagates API errors to the caller', async () => {
      const apiError = new Error('Unable to fetch workspaces')

      mockedApiClient.get.mockRejectedValueOnce(apiError)

      await expect(getWorkspaces()).rejects.toThrow(
        'Unable to fetch workspaces',
      )
    })
  })
})