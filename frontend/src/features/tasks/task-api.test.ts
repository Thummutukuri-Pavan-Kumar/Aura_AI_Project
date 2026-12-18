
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
  createTask,
  deleteTask,
  getTask,
  getTasks,
  getWorkspaceTasks,
  updateTask,
} from './task-api'
import type {
  Task,
  TaskCreateRequest,
  TaskListResponse,
  TaskUpdateRequest,
  WorkspaceTaskListParams,
} from './types'

const originalAdapter = apiClient.defaults.adapter

const workspaceId = 'workspace-123'
const projectId = 'project-456'
const taskId = 'task-789'

const mockTask: Task = {
  id: taskId,
  project_id: projectId,
  title: 'Implement RAG pipeline',
  description: 'Complete document retrieval integration',
  status: 'in_progress',
  priority: 'high',
  assigned_to: 'user-123',
  created_by: 'user-456',
  due_date: '2026-12-25T12:00:00Z',
  created_at: '2026-12-18T10:00:00Z',
  updated_at: '2026-12-18T11:00:00Z',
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

describe('Task API', () => {
  beforeEach(() => {
    apiClient.defaults.adapter = createAdapter({})
  })

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter
  })

  it('fetches workspace tasks with combined filters', async () => {
    const responseData: TaskListResponse = {
      items: [mockTask],
      total: 1,
    }

    const params: WorkspaceTaskListParams = {
      limit: 20,
      offset: 10,
      project_id: projectId,
      status: 'in_progress',
      priority: 'high',
      assigned_to: 'user-123',
      unassigned_only: false,
      search: 'RAG pipeline',
      due_after: '2026-12-18T00:00:00Z',
      due_before: '2026-12-31T23:59:59Z',
      overdue_only: false,
      include_archived_projects: true,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getWorkspaceTasks(workspaceId, params)

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/tasks`,
    )
    expect(requestConfig?.params).toEqual(params)
  })

  it('fetches workspace tasks without optional filters', async () => {
    const responseData: TaskListResponse = {
      items: [mockTask],
      total: 1,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getWorkspaceTasks(workspaceId)

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/tasks`,
    )
    expect(requestConfig?.params).toBeUndefined()
  })

  it('fetches project tasks with status and priority filters', async () => {
    const responseData: TaskListResponse = {
      items: [mockTask],
      total: 1,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getTasks(workspaceId, projectId, {
      limit: 25,
      offset: 5,
      status: 'in_progress',
      priority: 'high',
      assigned_to: 'user-123',
      unassigned_only: false,
    })

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects/${projectId}/tasks`,
    )
    expect(requestConfig?.params).toEqual({
      limit: 25,
      offset: 5,
      status: 'in_progress',
      priority: 'high',
      assigned_to: 'user-123',
      unassigned_only: false,
    })
  })

  it('creates a task with the supplied request data', async () => {
    const requestData: TaskCreateRequest = {
      title: 'Implement RAG pipeline',
      description: 'Complete document retrieval integration',
      status: 'in_progress',
      priority: 'high',
      assigned_to: 'user-123',
      due_date: '2026-12-25T12:00:00Z',
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      mockTask,
      (config) => {
        requestConfig = config
      },
    )

    const result = await createTask(
      workspaceId,
      projectId,
      requestData,
    )

    expect(result).toEqual(mockTask)
    expect(requestConfig?.method).toBe('post')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects/${projectId}/tasks`,
    )
    expect(JSON.parse(requestConfig?.data as string)).toEqual(
      requestData,
    )
  })

  it('fetches a task by workspace, project, and task ID', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      mockTask,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getTask(
      workspaceId,
      projectId,
      taskId,
    )

    expect(result).toEqual(mockTask)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects/${projectId}/tasks/${taskId}`,
    )
  })

  it('updates a task with the supplied request data', async () => {
    const requestData: TaskUpdateRequest = {
      title: 'Complete RAG integration',
      status: 'completed',
      priority: 'urgent',
      assigned_to: 'user-789',
    }

    const updatedTask: Task = {
      ...mockTask,
      ...requestData,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      updatedTask,
      (config) => {
        requestConfig = config
      },
    )

    const result = await updateTask(
      workspaceId,
      projectId,
      taskId,
      requestData,
    )

    expect(result).toEqual(updatedTask)
    expect(requestConfig?.method).toBe('patch')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects/${projectId}/tasks/${taskId}`,
    )
    expect(JSON.parse(requestConfig?.data as string)).toEqual(
      requestData,
    )
  })

  it('deletes a task using the correct endpoint', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      { success: true },
      (config) => {
        requestConfig = config
      },
    )

    const result = await deleteTask(
      workspaceId,
      projectId,
      taskId,
    )

    expect(result).toBeUndefined()
    expect(requestConfig?.method).toBe('delete')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/projects/${projectId}/tasks/${taskId}`,
    )
  })

  it('propagates API errors when workspace task retrieval fails', async () => {
    apiClient.defaults.adapter = async () => {
      throw new Error('Workspace task retrieval failed')
    }

    await expect(
      getWorkspaceTasks(workspaceId),
    ).rejects.toThrow('Workspace task retrieval failed')
  })
})
