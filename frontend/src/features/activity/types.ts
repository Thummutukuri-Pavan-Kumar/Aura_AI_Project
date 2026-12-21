export type ActivityEventType =
  | 'project.created'
  | 'project.updated'
  | 'project.archived'
  | 'task.created'
  | 'task.updated'
  | 'task.deleted'
  | 'document.uploaded'
  | 'document.deleted'
  | 'workspace.updated'
  | 'member.added'
  | 'member.role_changed'
  | 'member.removed'

export type ActivityResourceType =
  | 'project'
  | 'task'
  | 'document'
  | 'workspace'
  | 'member'

export interface ActivityEvent {
  id: string
  event_type: ActivityEventType
  resource_type: ActivityResourceType
  resource_id: string | null
  actor_id: string | null
  metadata: Record<string, unknown>
  created_at: string
}

export interface ActivityListParams {
  limit?: number
  offset?: number
}

export interface ActivityListResponse {
  items: ActivityEvent[]
  total: number
}
