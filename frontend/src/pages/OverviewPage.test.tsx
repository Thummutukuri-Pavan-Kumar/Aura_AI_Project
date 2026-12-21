
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from '@testing-library/react'
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from 'vitest'
import {
  MemoryRouter,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom'

import OverviewPage from './OverviewPage'

const {
  mockUseActiveWorkspace,
  mockUseWorkspaceDashboard,
  mockUseWorkspaceActivity,
} = vi.hoisted(() => ({
  mockUseActiveWorkspace: vi.fn(),
  mockUseWorkspaceDashboard: vi.fn(),
  mockUseWorkspaceActivity: vi.fn(),
}))

vi.mock('../features/workspaces/workspace-context-state', () => ({
  useActiveWorkspace: mockUseActiveWorkspace,
}))

vi.mock('../features/dashboard/dashboard-hooks', () => ({
  useWorkspaceDashboard: mockUseWorkspaceDashboard,
}))

vi.mock('../features/activity/activity-hooks', () => ({
  useWorkspaceActivity: mockUseWorkspaceActivity,
}))

const selectedWorkspace = {
  id: 'workspace-123',
  name: 'AURA Engineering',
  owner_id: 'user-123',
  created_at: '2026-12-18T10:00:00Z',
  updated_at: '2026-12-18T10:00:00Z',
}

const dashboardStatistics = {
  projectCount: 12,
  documentCount: 24,
  conversationCount: 7,
  openTaskCount: 7,
  completedTaskCount: 5,
  totalTaskCount: 12,
  isLoading: false,
  isError: false,
}

function LocationProbe() {
  const location = useLocation()

  return (
    <div data-testid="current-path">
      {location.pathname}
    </div>
  )
}

function renderOverview(initialPath = '/') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route path="/" element={<OverviewPage />} />
        <Route path="*" element={<LocationProbe />} />
      </Routes>
    </MemoryRouter>,
  )
}

function expectNavigation(
  buttonName: string | RegExp,
  expectedPath: string,
) {
  renderOverview()

  fireEvent.click(
    screen.getByRole('button', {
      name: buttonName,
    }),
  )

  expect(screen.getByTestId('current-path')).toHaveTextContent(
    expectedPath,
  )
}

describe('OverviewPage', () => {
  beforeEach(() => {
    mockUseActiveWorkspace.mockReset()
    mockUseWorkspaceDashboard.mockReset()
    mockUseWorkspaceActivity.mockReset()

    mockUseWorkspaceActivity.mockReturnValue({
      data: {
        items: [],
        total: 0,
      },
      isLoading: false,
      isError: false,
      isFetching: false,
      refetch: vi.fn(),
    })

    mockUseActiveWorkspace.mockReturnValue({
      workspaces: [selectedWorkspace],
      selectedWorkspace,
      activeWorkspaceId: selectedWorkspace.id,
      isLoading: false,
      isError: false,
      selectWorkspace: vi.fn(),
    })

    mockUseWorkspaceDashboard.mockReturnValue({
      ...dashboardStatistics,
    })
  })

  afterEach(() => {
    cleanup()
  })
    it('requests activity for the currently selected workspace', () => {
    renderOverview()

    expect(mockUseWorkspaceActivity).toHaveBeenCalledWith(
      selectedWorkspace.id,
      {
        limit: 8,
        offset: 0,
      },
    )
  })

  it('renders recent workspace activity on the overview page', () => {
    mockUseWorkspaceActivity.mockReturnValue({
      data: {
        items: [
          {
            id: 'activity-123',
            event_type: 'project.created',
            resource_type: 'project',
            resource_id: 'project-123',
            actor_id: 'user-123',
            metadata: {
              name: 'AURA Platform',
            },
            created_at: '2026-12-19T10:00:00Z',
          },
        ],
        total: 1,
      },
      isLoading: false,
      isError: false,
      isFetching: false,
      refetch: vi.fn(),
    })

    renderOverview()

    expect(
      screen.getByRole('heading', {
        name: 'Recent activity',
      }),
    ).toBeInTheDocument()

    expect(screen.getByText('Created a project'))
      .toBeInTheDocument()

    expect(screen.getByText('AURA Platform'))
      .toBeInTheDocument()
  })
  it('renders the workspace heading and dashboard statistics', () => {
    renderOverview()

    expect(
      screen.getByRole('heading', {
        name: 'Your knowledge, amplified.',
      }),
    ).toBeInTheDocument()

    const expectedStatistics = [
      ['Knowledge documents', '24'],
      ['AI conversations', '7'],
      ['Active projects', '12'],
      ['Open tasks', '7'],
    ]

    for (const [label, value] of expectedStatistics) {
      const statisticLabel = screen.getByText(label)
      const card = statisticLabel.closest('article')

      expect(card).not.toBeNull()

      expect(
        within(card as HTMLElement).getByRole('heading', {
          level: 3,
        }),
      ).toHaveTextContent(value)
    }
  })

  it('shows loading indicators while dashboard metrics are loading', () => {
    mockUseWorkspaceDashboard.mockReturnValue({
      ...dashboardStatistics,
      isLoading: true,
    })

    renderOverview()

    const statisticsRegion = screen.getByRole('region', {
      name: 'Workspace statistics',
    })

    expect(statisticsRegion).toHaveAttribute('aria-busy', 'true')

    const statisticHeadings =
      statisticsRegion.querySelectorAll('h3')

    expect(statisticHeadings).toHaveLength(4)

    for (const heading of statisticHeadings) {
      expect(heading).toHaveTextContent('\u2026')
    }
  })

  it('displays an error message when dashboard metrics fail', () => {
    mockUseWorkspaceDashboard.mockReturnValue({
      ...dashboardStatistics,
      isError: true,
    })

    renderOverview()

    expect(screen.getByRole('alert')).toHaveTextContent(
      'Unable to load workspace metrics.',
    )

    const statisticsRegion = screen.getByRole('region', {
      name: 'Workspace statistics',
    })

    const statisticHeadings =
      statisticsRegion.querySelectorAll('h3')

    expect(statisticHeadings).toHaveLength(4)

    for (const heading of statisticHeadings) {
      expect(heading).toHaveTextContent('\u2014')
    }
  })

  it('shows an informative message when no workspace is available', () => {
    mockUseActiveWorkspace.mockReturnValue({
      workspaces: [],
      selectedWorkspace: null,
      activeWorkspaceId: '',
      isLoading: false,
      isError: false,
      selectWorkspace: vi.fn(),
    })

    renderOverview()

    expect(screen.getByRole('status')).toHaveTextContent(
      'No workspace available.',
    )

    expect(screen.getByText(/Create or join a workspace/))
      .toBeInTheDocument()
  })

  it('shows a workspace loading state without displaying a false empty message', () => {
    mockUseActiveWorkspace.mockReturnValue({
      workspaces: [],
      selectedWorkspace: null,
      activeWorkspaceId: '',
      isLoading: true,
      isError: false,
      selectWorkspace: vi.fn(),
    })

    renderOverview()

    expect(screen.queryByText('No workspace available.'))
      .not.toBeInTheDocument()

    expect(
      screen.getByRole('region', {
        name: 'Workspace statistics',
      }),
    ).toHaveAttribute('aria-busy', 'true')
  })

  it('shows a workspace loading error', () => {
    mockUseActiveWorkspace.mockReturnValue({
      workspaces: [],
      selectedWorkspace: null,
      activeWorkspaceId: '',
      isLoading: false,
      isError: true,
      selectWorkspace: vi.fn(),
    })

    renderOverview()

    expect(screen.getByRole('alert')).toHaveTextContent(
      'Unable to load workspace metrics.',
    )

    expect(screen.queryByText('No workspace available.'))
      .not.toBeInTheDocument()
  })

  it('navigates to the assistant using the new conversation button', () => {
    expectNavigation('New conversation', '/assistant')
  })

  it('navigates to the assistant using the AI feature button', () => {
    expectNavigation(/Open AI assistant/, '/assistant')
  })

  it('navigates to documents using the upload quick action', () => {
    expectNavigation(/Upload documents/, '/documents')
  })

  it('navigates to the assistant using the Ask your AI quick action', () => {
    expectNavigation(/Ask your AI/, '/assistant')
  })

  it('navigates to projects using the create project quick action', () => {
    expectNavigation(/Create a project/, '/projects')
  })
})
