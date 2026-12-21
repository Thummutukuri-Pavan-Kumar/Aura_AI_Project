import { useQuery } from '@tanstack/react-query'

import { queryKeys } from '../../lib/query/query-keys'

import { getWorkspaceActivity } from './activity-api'

import type { ActivityListParams } from './types'

export function useWorkspaceActivity(
  workspaceId: string,
  params?: ActivityListParams,
) {
  return useQuery({
    queryKey: queryKeys.activity.list(workspaceId, params),
    queryFn: () => getWorkspaceActivity(workspaceId, params),
    enabled: Boolean(workspaceId),
  })
}
