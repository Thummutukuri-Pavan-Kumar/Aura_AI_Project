
import type {
  AxiosAdapter,
  AxiosResponse,
  InternalAxiosRequestConfig,
} from 'axios'
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
} from 'vitest'

import { apiClient } from '../../lib/api/client'
import {
  archiveProject,
  createProject,
  getProject,
  getProjects,
  updateProject,
} from './project-api'
import type {
  Project,
  ProjectCreateRequest,
  ProjectListResponse,
  ProjectUpdateRequest,
} from './types'

const originalAdapter = apiClient.defaults.adapter

const workspaceId = 'workspace-123'
const projectId = 'project-456'

const mockProject: Project = {
  id: projectId,
  workspace_id: workspaceId,
  name: 'AURA Development',
  description: 'AI knowledge platform development',
  created_by: 'user-789',
  is_archived: false,
  created_at: '2026-12-18T10:00:00Z',
  updated_at: '2026-12-18T10:00:00Z',
}

function createAdapter(
  data: unknown,
  onRequest?: (config: InternalAxiosRequestConfig) => void,
): AxiosAdapter {
  return async (config) => {
    onRequest?.(config)

    const response: AxiosResponse = {
      data,
      status: 200,
      statusText: 'OK',
      headers: {},
      config,
    }

    return response
  }
}

describe('Project API', () => {
  beforeEach(() => {
    apiClient.defaults.adapter = createAdapter({})
  })

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter
  })

  it('fetches projects for a workspace with pagination parameters', async () => {
    const responseData: ProjectListResponse = {
      items: [mockProject],
      total: 1,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getProjects(workspaceId, {
      limit: 20,
      offset: 10,
      include_archived: true,
    })

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects`,
    )
    expect(requestConfig?.params).toEqual({
      limit: 20,
      offset: 10,
      include_archived: true,
    })
  })

  it('creates a project with the supplied request data', async () => {
    const requestData: ProjectCreateRequest = {
      name: 'AURA Development',
      description: 'AI knowledge platform development',
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      mockProject,
      (config) => {
        requestConfig = config
      },
    )

    const result = await createProject(workspaceId, requestData)

    expect(result).toEqual(mockProject)
    expect(requestConfig?.method).toBe('post')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects`,
    )
    expect(JSON.parse(requestConfig?.data as string)).toEqual(
      requestData,
    )
  })

  it('fetches a project by workspace and project ID', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      mockProject,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getProject(workspaceId, projectId)

    expect(result).toEqual(mockProject)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects/${projectId}`,
    )
  })

  it('updates a project with the supplied request data', async () => {
    const requestData: ProjectUpdateRequest = {
      name: 'AURA Platform',
      description: 'Updated project description',
    }

    const updatedProject: Project = {
      ...mockProject,
      ...requestData,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      updatedProject,
      (config) => {
        requestConfig = config
      },
    )

    const result = await updateProject(
      workspaceId,
      projectId,
      requestData,
    )

    expect(result).toEqual(updatedProject)
    expect(requestConfig?.method).toBe('patch')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects/${projectId}`,
    )
    expect(JSON.parse(requestConfig?.data as string)).toEqual(
      requestData,
    )
  })

  it('archives a project using the archive endpoint', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      { success: true },
      (config) => {
        requestConfig = config
      },
    )

    const result = await archiveProject(workspaceId, projectId)

    expect(result).toBeUndefined()
    expect(requestConfig?.method).toBe('post')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects/${projectId}/archive`,
    )
  })

  it('propagates API errors when fetching projects fails', async () => {
    const expectedError = new Error('Network request failed')

    apiClient.defaults.adapter = async () => {
      throw expectedError
    }

    await expect(
      getProjects(workspaceId),
    ).rejects.toThrow('Network request failed')
  })
})
