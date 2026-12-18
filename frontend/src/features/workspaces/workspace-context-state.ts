
import {
  createContext,
  useContext,
} from 'react'

import type { Workspace } from './types'

export interface WorkspaceContextValue {
  workspaces: Workspace[]
  selectedWorkspace: Workspace | null
  activeWorkspaceId: string
  isLoading: boolean
  isError: boolean
  selectWorkspace: (workspaceId: string) => void
}

export const WorkspaceContext = createContext<
  WorkspaceContextValue | undefined
>(undefined)

export function useActiveWorkspace(): WorkspaceContextValue {
  const context = useContext(WorkspaceContext)

  if (!context) {
    throw new Error(
      'useActiveWorkspace must be used inside a WorkspaceProvider.',
    )
  }

  return context
}
