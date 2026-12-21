
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from 'vitest'
import {
  cleanup,
  fireEvent,
  render,
  screen,
} from '@testing-library/react'

import ActivityFeed from './ActivityFeed'
import { useWorkspaceActivity } from './activity-hooks'
import type {
  ActivityEvent,
  ActivityListResponse,
} from './types'

vi.mock('./activity-hooks', () => ({
  useWorkspaceActivity: vi.fn(),
}))

const mockRefetch = vi.fn()

function createEvent(
  overrides: Partial<ActivityEvent> = {},
): ActivityEvent {
  return {
    id: 'event-1',
    event_type: 'project.created',
    resource_type: 'project',
    resource_id: 'project-1',
    actor_id: 'user-1',
    metadata: {
      name: 'AURA Knowledge Project',
    },
    created_at: new Date(Date.now() - 30_000).toISOString(),
    ...overrides,
  }
}

function setActivityState(
  state: {
    data?: ActivityListResponse
    isLoading?: boolean
    isError?: boolean
    isFetching?: boolean
  } = {},
) {
  vi.mocked(useWorkspaceActivity).mockReturnValue({
    data: undefined,
    isLoading: false,
    isError: false,
    isFetching: false,
    refetch: mockRefetch,
    ...state,
  } as unknown as ReturnType<typeof useWorkspaceActivity>)
}

describe('ActivityFeed', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    setActivityState()
  })

  afterEach(() => {
    cleanup()
  })

  it('shows an informative message when no workspace is selected', () => {
    render(<ActivityFeed workspaceId="" />)

    expect(
      screen.getByText('Select a workspace to view activity'),
    ).toBeInTheDocument()

    expect(
      screen.getByText('Workspace updates will appear here.'),
    ).toBeInTheDocument()

    expect(useWorkspaceActivity).toHaveBeenCalledWith('', {
      limit: 8,
      offset: 0,
    })
  })

  it('shows a loading state while activity is being fetched', () => {
    setActivityState({
      isLoading: true,
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    expect(
      screen.getByRole('status'),
    ).toHaveTextContent('Loading workspace activity')
  })

  it('shows an error message when the activity request fails', () => {
    setActivityState({
      isError: true,
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    expect(
      screen.getByRole('alert'),
    ).toHaveTextContent('Unable to load recent activity')

    expect(
      screen.getByText(
        'Please check your connection and try again.',
      ),
    ).toBeInTheDocument()

    expect(
      screen.getByRole('button', { name: 'Try again' }),
    ).toBeInTheDocument()
  })

  it('retries the activity request when Try again is clicked', () => {
    setActivityState({
      isError: true,
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    fireEvent.click(
      screen.getByRole('button', { name: 'Try again' }),
    )

    expect(mockRefetch).toHaveBeenCalledTimes(1)
  })

  it('shows an empty state when no activity events exist', () => {
    setActivityState({
      data: {
        items: [],
        total: 0,
      },
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    expect(
      screen.getByText(
        'Your workspace is ready for activity',
      ),
    ).toBeInTheDocument()

    expect(
      screen.getByText(
        /Project, task, document and member updates/,
      ),
    ).toBeInTheDocument()
  })

  it('renders project activity with its resource name and actor', () => {
    setActivityState({
      data: {
        items: [createEvent()],
        total: 1,
      },
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    expect(
      screen.getByText('Created a project'),
    ).toBeInTheDocument()

    expect(
      screen.getByText('AURA Knowledge Project'),
    ).toBeInTheDocument()

    expect(
      screen.getByText('Workspace member'),
    ).toBeInTheDocument()

    expect(
      screen.getByRole('list'),
    ).toBeInTheDocument()
  })

  it('renders task and document activity correctly', () => {
    setActivityState({
      data: {
        items: [
          createEvent({
            id: 'event-task',
            event_type: 'task.created',
            resource_type: 'task',
            metadata: {
              task_title: 'Implement authentication',
            },
          }),
          createEvent({
            id: 'event-document',
            event_type: 'document.uploaded',
            resource_type: 'document',
            metadata: {
              filename: 'architecture.pdf',
            },
          }),
        ],
        total: 2,
      },
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    expect(
      screen.getByText('Created a task'),
    ).toBeInTheDocument()

    expect(
      screen.getByText('Implement authentication'),
    ).toBeInTheDocument()

    expect(
      screen.getByText('Uploaded a document'),
    ).toBeInTheDocument()

    expect(
      screen.getByText('architecture.pdf'),
    ).toBeInTheDocument()
  })

  it('uses the resource type when metadata has no resource name', () => {
    setActivityState({
      data: {
        items: [
          createEvent({
            metadata: {},
          }),
        ],
        total: 1,
      },
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    expect(
      screen.getByText('project'),
    ).toBeInTheDocument()
  })

  it('identifies system-generated activity when there is no actor', () => {
    setActivityState({
      data: {
        items: [
          createEvent({
            actor_id: null,
          }),
        ],
        total: 1,
      },
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    expect(
      screen.getByText('System'),
    ).toBeInTheDocument()
  })

  it('renders a valid timestamp with an absolute date tooltip', () => {
    const timestamp = new Date(
      Date.now() - 30_000,
    ).toISOString()

    setActivityState({
      data: {
        items: [
          createEvent({
            created_at: timestamp,
          }),
        ],
        total: 1,
      },
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    const timeElement = screen.getByText(/seconds ago/)

    expect(timeElement.tagName).toBe('TIME')
    expect(timeElement).toHaveAttribute(
      'datetime',
      timestamp,
    )
    expect(timeElement).toHaveAttribute('title')
  })

  it('uses a fallback label for an invalid timestamp', () => {
    setActivityState({
      data: {
        items: [
          createEvent({
            created_at: 'invalid-date',
          }),
        ],
        total: 1,
      },
    })

    render(<ActivityFeed workspaceId="workspace-1" />)

    const timeElement = screen.getByText('Recently')

    expect(timeElement.tagName).toBe('TIME')
    expect(timeElement).toHaveAttribute(
      'title',
      'Date unavailable',
    )
  })
})