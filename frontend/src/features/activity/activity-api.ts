import { apiClient } from '../../lib/api/client'

import type {
  ActivityListParams,
  ActivityListResponse,
} from './types'

export async function getWorkspaceActivity(
  workspaceId: string,
  params?: ActivityListParams,
): Promise<ActivityListResponse> {
  const response = await apiClient.get<ActivityListResponse>(
    `/workspaces/${workspaceId}/activity`,
    { params },
  )

  return response.data
}
