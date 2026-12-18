
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from 'react'

import type { ReactNode } from 'react'

import { useAuth } from '../auth/auth-context-state'
import { useWorkspaces } from './workspace-hooks'

import {
  WorkspaceContext,
} from './workspace-context-state'

import type {
  WorkspaceContextValue,
} from './workspace-context-state'

import type { Workspace } from './types'

interface WorkspaceSelection {
  userId: string
  workspaceId: string
}

interface WorkspaceProviderProps {
  children: ReactNode
}

const EMPTY_WORKSPACES: Workspace[] = []

function getStorageKey(userId: string): string {
  return `aura_active_workspace_${userId}`
}

function readStoredWorkspace(userId: string): string {
  if (!userId) {
    return ''
  }

  try {
    return window.localStorage.getItem(getStorageKey(userId)) ?? ''
  } catch {
    // Storage may be unavailable in restricted browser environments.
    return ''
  }
}

function persistWorkspace(
  userId: string,
  workspaceId: string,
): void {
  if (!userId) {
    return
  }

  try {
    const storageKey = getStorageKey(userId)

    if (workspaceId) {
      window.localStorage.setItem(storageKey, workspaceId)
    } else {
      window.localStorage.removeItem(storageKey)
    }
  } catch {
    // Workspace selection still works for the current session.
  }
}

export function WorkspaceProvider({
  children,
}: WorkspaceProviderProps) {
  const { user } = useAuth()
  const userId = user?.id ?? ''

  const [selection, setSelection] = useState<WorkspaceSelection>(
    () => ({
      userId,
      workspaceId: readStoredWorkspace(userId),
    }),
  )

  const workspacesQuery = useWorkspaces({
    limit: 100,
    offset: 0,
  })

  const workspaces = workspacesQuery.data?.items ?? EMPTY_WORKSPACES

  // Only use a selection belonging to the current authenticated user.
  const savedWorkspaceId =
    selection.userId === userId
      ? selection.workspaceId
      : ''

  // Ignore saved workspace IDs that are no longer accessible.
  const selectedWorkspace =
    workspaces.find(
      (workspace) => workspace.id === savedWorkspaceId,
    ) ?? workspaces[0] ?? null

  const activeWorkspaceId = selectedWorkspace?.id ?? ''

  // Persist the valid selection or the first accessible workspace.
  // This effect intentionally does not update React state.
  useEffect(() => {
    if (
      !userId ||
      workspacesQuery.isLoading ||
      workspacesQuery.isError
    ) {
      return
    }

    persistWorkspace(userId, activeWorkspaceId)
  }, [
    userId,
    workspacesQuery.isLoading,
    workspacesQuery.isError,
    activeWorkspaceId,
  ])

  const selectWorkspace = useCallback(
    (workspaceId: string) => {
      const isAccessible = workspaces.some(
        (workspace) => workspace.id === workspaceId,
      )

      if (!isAccessible || !userId) {
        return
      }

      setSelection({
        userId,
        workspaceId,
      })

      persistWorkspace(userId, workspaceId)
    },
    [userId, workspaces],
  )

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      workspaces,
      selectedWorkspace,
      activeWorkspaceId,
      isLoading: workspacesQuery.isLoading,
      isError: workspacesQuery.isError,
      selectWorkspace,
    }),
    [
      workspaces,
      selectedWorkspace,
      activeWorkspaceId,
      workspacesQuery.isLoading,
      workspacesQuery.isError,
      selectWorkspace,
    ],
  )

  return (
    <WorkspaceContext.Provider value={value}>
      {children}
    </WorkspaceContext.Provider>
  )
}
