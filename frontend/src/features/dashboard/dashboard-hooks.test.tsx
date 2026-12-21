
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from 'vitest'

import { getConversations } from '../conversations/conversation-api'
import { getDocuments } from '../documents/document-api'
import { getProjects } from '../projects/project-api'
import { getWorkspaceTasks } from '../tasks/task-api'

import type { ConversationListResponse } from '../conversations/types'
import type { DocumentListResponse } from '../documents/types'
import type { ProjectListResponse } from '../projects/types'
import type { TaskListResponse } from '../tasks/types'

import { useWorkspaceDashboard } from './dashboard-hooks'

vi.mock('../conversations/conversation-api', () => ({
  getConversations: vi.fn(),
}))

vi.mock('../documents/document-api', () => ({
  getDocuments: vi.fn(),
}))

vi.mock('../projects/project-api', () => ({
  getProjects: vi.fn(),
}))

vi.mock('../tasks/task-api', () => ({
  getWorkspaceTasks: vi.fn(),
}))

const mockedApi = {
  getConversations: vi.mocked(getConversations),
  getDocuments: vi.mocked(getDocuments),
  getProjects: vi.mocked(getProjects),
  getWorkspaceTasks: vi.mocked(getWorkspaceTasks),
}

const projectList: ProjectListResponse = {
  items: [
    {
      id: 'project-123',
      workspace_id: 'workspace-123',
      name: 'AURA Engineering',
      description: 'Engineering project',
      created_by: 'user-123',
      is_archived: false,
      created_at: '2026-12-18T10:00:00Z',
      updated_at: '2026-12-18T10:00:00Z',
    },
  ],
  total: 12,
}

const documentList: DocumentListResponse = {
  items: [
    {
      id: 'document-123',
      workspace_id: 'workspace-123',
      uploaded_by: 'user-123',
      original_filename: 'architecture.pdf',
      content_type: 'application/pdf',
      file_size_bytes: 4096,
      sha256: 'a'.repeat(64),
      status: 'completed',
      page_count: 5,
      chunk_count: 8,
      error_message: null,
      created_at: '2026-12-18T10:00:00Z',
      updated_at: '2026-12-18T10:00:00Z',
    },
  ],
  total: 24,
}

const conversationList: ConversationListResponse = {
  items: [
    {
      id: 'conversation-123',
      workspace_id: 'workspace-123',
      created_by: 'user-123',
      title: 'Engineering discussion',
      visibility: 'private',
      is_archived: false,
      created_at: '2026-12-18T10:00:00Z',
      updated_at: '2026-12-18T10:00:00Z',
    },
  ],
  total: 7,
}

const allTasks: TaskListResponse = {
  items: [],
  total: 12,
}

const completedTasks: TaskListResponse = {
  items: [],
  total: 5,
}

const emptyProjectList: ProjectListResponse = {
  items: [],
  total: 0,
}

const emptyDocumentList: DocumentListResponse = {
  items: [],
  total: 0,
}

const emptyConversationList: ConversationListResponse = {
  items: [],
  total: 0,
}

const emptyTaskList: TaskListResponse = {
  items: [],
  total: 0,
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

function createWrapper(queryClient: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>
        {children}
      </QueryClientProvider>
    )
  }
}

function mockSuccessfulDashboardResponses(): void {
  mockedApi.getProjects.mockResolvedValue(projectList)
  mockedApi.getDocuments.mockResolvedValue(documentList)
  mockedApi.getConversations.mockResolvedValue(conversationList)

  mockedApi.getWorkspaceTasks.mockImplementation(
    async (_workspaceId, params) => {
      return params?.status === 'completed'
        ? completedTasks
        : allTasks
    },
  )
}

describe('useWorkspaceDashboard', () => {
  let queryClient: QueryClient

  beforeEach(() => {
    vi.resetAllMocks()
    queryClient = createTestQueryClient()
  })

  afterEach(() => {
    queryClient.clear()
  })

  it('returns accurate workspace statistics', async () => {
    mockSuccessfulDashboardResponses()

    const { result } = renderHook(
      () => useWorkspaceDashboard('workspace-123'),
      {
        wrapper: createWrapper(queryClient),
      },
    )

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current).toEqual({
      projectCount: 12,
      documentCount: 24,
      conversationCount: 7,
      openTaskCount: 7,
      completedTaskCount: 5,
      totalTaskCount: 12,
      isLoading: false,
      isError: false,
    })
  })

  it('uses workspace-wide task queries instead of project-specific requests', async () => {
    mockSuccessfulDashboardResponses()

    const { result } = renderHook(
      () => useWorkspaceDashboard('workspace-123'),
      {
        wrapper: createWrapper(queryClient),
      },
    )

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(mockedApi.getWorkspaceTasks).toHaveBeenCalledTimes(2)

    expect(mockedApi.getWorkspaceTasks).toHaveBeenCalledWith(
      'workspace-123',
      {
        limit: 1,
        offset: 0,
      },
    )

    expect(mockedApi.getWorkspaceTasks).toHaveBeenCalledWith(
      'workspace-123',
      {
        limit: 1,
        offset: 0,
        status: 'completed',
      },
    )

    // Five dashboard queries: projects, documents, conversations,
    // all tasks, and completed tasks.
    expect(queryClient.getQueryCache().getAll()).toHaveLength(5)
  })

  it('returns zero statistics when the workspace has no data', async () => {
    mockedApi.getProjects.mockResolvedValue(emptyProjectList)
    mockedApi.getDocuments.mockResolvedValue(emptyDocumentList)
    mockedApi.getConversations.mockResolvedValue(
      emptyConversationList,
    )
    mockedApi.getWorkspaceTasks.mockResolvedValue(emptyTaskList)

    const { result } = renderHook(
      () => useWorkspaceDashboard('workspace-123'),
      {
        wrapper: createWrapper(queryClient),
      },
    )

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current).toEqual({
      projectCount: 0,
      documentCount: 0,
      conversationCount: 0,
      openTaskCount: 0,
      completedTaskCount: 0,
      totalTaskCount: 0,
      isLoading: false,
      isError: false,
    })
  })

  it('reports the loading state while dashboard requests are pending', () => {
    mockedApi.getProjects.mockReturnValue(
      new Promise(() => {}),
    )
    mockedApi.getDocuments.mockReturnValue(
      new Promise(() => {}),
    )
    mockedApi.getConversations.mockReturnValue(
      new Promise(() => {}),
    )
    mockedApi.getWorkspaceTasks.mockReturnValue(
      new Promise(() => {}),
    )

    const { result } = renderHook(
      () => useWorkspaceDashboard('workspace-123'),
      {
        wrapper: createWrapper(queryClient),
      },
    )

    expect(result.current.isLoading).toBe(true)
    expect(result.current.isError).toBe(false)
  })

  it('reports an error when a dashboard data source fails', async () => {
    mockedApi.getProjects.mockResolvedValue(projectList)
    mockedApi.getDocuments.mockRejectedValue(
      new Error('Document service unavailable'),
    )
    mockedApi.getConversations.mockResolvedValue(conversationList)
    mockedApi.getWorkspaceTasks.mockResolvedValue(allTasks)

    const { result } = renderHook(
      () => useWorkspaceDashboard('workspace-123'),
      {
        wrapper: createWrapper(queryClient),
      },
    )

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
      expect(result.current.isLoading).toBe(false)
    })
  })

  it('does not fetch dashboard data when the workspace ID is empty', () => {
    const { result } = renderHook(
      () => useWorkspaceDashboard(''),
      {
        wrapper: createWrapper(queryClient),
      },
    )

    expect(result.current.isLoading).toBe(false)
    expect(result.current.isError).toBe(false)

    expect(result.current.projectCount).toBe(0)
    expect(result.current.documentCount).toBe(0)
    expect(result.current.conversationCount).toBe(0)
    expect(result.current.totalTaskCount).toBe(0)

    expect(mockedApi.getProjects).not.toHaveBeenCalled()
    expect(mockedApi.getDocuments).not.toHaveBeenCalled()
    expect(mockedApi.getConversations).not.toHaveBeenCalled()
    expect(mockedApi.getWorkspaceTasks).not.toHaveBeenCalled()
  })

  it('never returns a negative open task count', async () => {
    mockedApi.getProjects.mockResolvedValue(emptyProjectList)
    mockedApi.getDocuments.mockResolvedValue(emptyDocumentList)
    mockedApi.getConversations.mockResolvedValue(
      emptyConversationList,
    )

    mockedApi.getWorkspaceTasks.mockImplementation(
      async (_workspaceId, params) => {
        return params?.status === 'completed'
          ? {
              items: [],
              total: 15,
            }
          : {
              items: [],
              total: 10,
            }
      },
    )

    const { result } = renderHook(
      () => useWorkspaceDashboard('workspace-123'),
      {
        wrapper: createWrapper(queryClient),
      },
    )

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.totalTaskCount).toBe(10)
    expect(result.current.completedTaskCount).toBe(15)
    expect(result.current.openTaskCount).toBe(0)
  })
})
