
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from 'vitest'

import { WorkspaceProvider } from './workspace-context'
import { useActiveWorkspace } from './workspace-context-state'

import type { Workspace } from './types'

const { mockUseAuth, mockUseWorkspaces } = vi.hoisted(() => ({
  mockUseAuth: vi.fn(),
  mockUseWorkspaces: vi.fn(),
}))

vi.mock('../auth/auth-context-state', () => ({
  useAuth: mockUseAuth,
}))

vi.mock('./workspace-hooks', () => ({
  useWorkspaces: mockUseWorkspaces,
}))

const firstWorkspace: Workspace = {
  id: 'workspace-001',
  name: 'Personal Workspace',
  owner_id: 'user-001',
  created_at: '2026-12-18T10:00:00Z',
  updated_at: '2026-12-18T10:00:00Z',
}

const secondWorkspace: Workspace = {
  id: 'workspace-002',
  name: 'Development Team',
  owner_id: 'user-001',
  created_at: '2026-12-18T11:00:00Z',
  updated_at: '2026-12-18T11:00:00Z',
}

const anotherUserWorkspace: Workspace = {
  id: 'workspace-003',
  name: 'Another User Workspace',
  owner_id: 'user-002',
  created_at: '2026-12-18T12:00:00Z',
  updated_at: '2026-12-18T12:00:00Z',
}

const workspaceList = [
  firstWorkspace,
  secondWorkspace,
]

function createWorkspaceQuery(
  options?: {
    items?: Workspace[]
    isLoading?: boolean
    isError?: boolean
  },
) {
  return {
    data: options?.items
      ? {
          items: options.items,
          total: options.items.length,
        }
      : undefined,
    isLoading: options?.isLoading ?? false,
    isError: options?.isError ?? false,
  }
}

function WorkspaceProbe() {
  const {
    workspaces,
    selectedWorkspace,
    activeWorkspaceId,
    isLoading,
    isError,
    selectWorkspace,
  } = useActiveWorkspace()

  return (
    <div>
      <span data-testid="loading">
        {String(isLoading)}
      </span>

      <span data-testid="error">
        {String(isError)}
      </span>

      <span data-testid="active-workspace">
        {activeWorkspaceId}
      </span>

      <span data-testid="selected-workspace">
        {selectedWorkspace?.name ?? 'None'}
      </span>

      <span data-testid="workspace-count">
        {workspaces.length}
      </span>

      <button
        type="button"
        onClick={() => selectWorkspace(secondWorkspace.id)}
      >
        Select second workspace
      </button>

      <button
        type="button"
        onClick={() => selectWorkspace('invalid-workspace')}
      >
        Select invalid workspace
      </button>
    </div>
  )
}

function renderWorkspaceProvider() {
  return render(
    <WorkspaceProvider>
      <WorkspaceProbe />
    </WorkspaceProvider>,
  )
}

describe('WorkspaceProvider', () => {
  beforeEach(() => {
    cleanup()
    window.localStorage.clear()

    mockUseAuth.mockReset()
    mockUseWorkspaces.mockReset()

    mockUseAuth.mockReturnValue({
      user: {
        id: 'user-001',
        email: 'user@example.com',
      },
    })

    mockUseWorkspaces.mockReturnValue(
      createWorkspaceQuery({
        items: workspaceList,
      }),
    )
  })

  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('exposes the workspace loading state', () => {
    mockUseWorkspaces.mockReturnValue(
      createWorkspaceQuery({
        isLoading: true,
      }),
    )

    renderWorkspaceProvider()

    expect(screen.getByTestId('loading')).toHaveTextContent(
      'true',
    )
    expect(screen.getByTestId('error')).toHaveTextContent(
      'false',
    )
    expect(screen.getByTestId('active-workspace')).toBeEmptyDOMElement()
    expect(screen.getByTestId('workspace-count')).toHaveTextContent(
      '0',
    )
  })

  it('selects the first accessible workspace by default', async () => {
    renderWorkspaceProvider()

    expect(
      screen.getByTestId('active-workspace'),
    ).toHaveTextContent(firstWorkspace.id)

    expect(
      screen.getByTestId('selected-workspace'),
    ).toHaveTextContent(firstWorkspace.name)

    await waitFor(() => {
      expect(
        window.localStorage.getItem(
          'aura_active_workspace_user-001',
        ),
      ).toBe(firstWorkspace.id)
    })
  })

  it('restores a previously saved workspace selection', () => {
    window.localStorage.setItem(
      'aura_active_workspace_user-001',
      secondWorkspace.id,
    )

    renderWorkspaceProvider()

    expect(
      screen.getByTestId('active-workspace'),
    ).toHaveTextContent(secondWorkspace.id)

    expect(
      screen.getByTestId('selected-workspace'),
    ).toHaveTextContent(secondWorkspace.name)
  })

  it('changes and persists the selected workspace', async () => {
    renderWorkspaceProvider()

    fireEvent.click(
      screen.getByRole('button', {
        name: 'Select second workspace',
      }),
    )

    expect(
      screen.getByTestId('active-workspace'),
    ).toHaveTextContent(secondWorkspace.id)

    expect(
      screen.getByTestId('selected-workspace'),
    ).toHaveTextContent(secondWorkspace.name)

    await waitFor(() => {
      expect(
        window.localStorage.getItem(
          'aura_active_workspace_user-001',
        ),
      ).toBe(secondWorkspace.id)
    })
  })

  it('ignores inaccessible workspace selections', () => {
    renderWorkspaceProvider()

    fireEvent.click(
      screen.getByRole('button', {
        name: 'Select invalid workspace',
      }),
    )

    expect(
      screen.getByTestId('active-workspace'),
    ).toHaveTextContent(firstWorkspace.id)

    expect(
      window.localStorage.getItem(
        'aura_active_workspace_user-001',
      ),
    ).toBe(firstWorkspace.id)
  })

  it('falls back to the first accessible workspace when the saved workspace is unavailable', async () => {
    window.localStorage.setItem(
      'aura_active_workspace_user-001',
      'deleted-workspace',
    )

    renderWorkspaceProvider()

    expect(
      screen.getByTestId('active-workspace'),
    ).toHaveTextContent(firstWorkspace.id)

    await waitFor(() => {
      expect(
        window.localStorage.getItem(
          'aura_active_workspace_user-001',
        ),
      ).toBe(firstWorkspace.id)
    })
  })

  it('does not reuse another user workspace selection', async () => {
    window.localStorage.setItem(
      'aura_active_workspace_user-001',
      secondWorkspace.id,
    )

    const { rerender } = renderWorkspaceProvider()

    expect(
      screen.getByTestId('active-workspace'),
    ).toHaveTextContent(secondWorkspace.id)

    mockUseAuth.mockReturnValue({
      user: {
        id: 'user-002',
        email: 'another@example.com',
      },
    })

    mockUseWorkspaces.mockReturnValue(
      createWorkspaceQuery({
        items: [anotherUserWorkspace],
      }),
    )

    rerender(
      <WorkspaceProvider>
        <WorkspaceProbe />
      </WorkspaceProvider>,
    )

    expect(
      screen.getByTestId('active-workspace'),
    ).toHaveTextContent(anotherUserWorkspace.id)

    await waitFor(() => {
      expect(
        window.localStorage.getItem(
          'aura_active_workspace_user-002',
        ),
      ).toBe(anotherUserWorkspace.id)
    })

    expect(
      window.localStorage.getItem(
        'aura_active_workspace_user-001',
      ),
    ).toBe(secondWorkspace.id)
  })

  it('exposes the workspace query error state', () => {
    mockUseWorkspaces.mockReturnValue({
      data: undefined,
      isLoading: false,
      isError: true,
    })

    renderWorkspaceProvider()

    expect(screen.getByTestId('error')).toHaveTextContent(
      'true',
    )

    expect(screen.getByTestId('active-workspace')).toBeEmptyDOMElement()
  })

  it('does not overwrite saved selection while the workspace query has failed', () => {
    window.localStorage.setItem(
      'aura_active_workspace_user-001',
      secondWorkspace.id,
    )

    mockUseWorkspaces.mockReturnValue({
      data: undefined,
      isLoading: false,
      isError: true,
    })

    renderWorkspaceProvider()

    expect(
      window.localStorage.getItem(
        'aura_active_workspace_user-001',
      ),
    ).toBe(secondWorkspace.id)
  })

  it('continues working when localStorage persistence is unavailable', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(
      () => {
        throw new Error('Storage unavailable')
      },
    )

    renderWorkspaceProvider()

    fireEvent.click(
      screen.getByRole('button', {
        name: 'Select second workspace',
      }),
    )

    expect(
      screen.getByTestId('active-workspace'),
    ).toHaveTextContent(secondWorkspace.id)

    expect(
      screen.getByTestId('selected-workspace'),
    ).toHaveTextContent(secondWorkspace.name)
  })
})

describe('useActiveWorkspace', () => {
  it('throws when used outside WorkspaceProvider', () => {
    function InvalidConsumer() {
      useActiveWorkspace()
      return null
    }

    expect(() => render(<InvalidConsumer />)).toThrow(
      'useActiveWorkspace must be used inside a WorkspaceProvider.',
    )
  })
})
