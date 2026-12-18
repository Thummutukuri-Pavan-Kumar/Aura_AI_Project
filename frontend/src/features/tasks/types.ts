
export type TaskStatus =
  | 'todo'
  | 'in_progress'
  | 'blocked'
  | 'completed'

export type TaskPriority =
  | 'low'
  | 'medium'
  | 'high'
  | 'urgent'

export interface Task {
  id: string
  project_id: string
  title: string
  description: string | null
  status: TaskStatus
  priority: TaskPriority
  assigned_to: string | null
  created_by: string
  due_date: string | null
  created_at: string
  updated_at: string
}

export interface TaskListResponse {
  items: Task[]
  total: number
}

export interface TaskCreateRequest {
  title: string
  description?: string | null
  status?: TaskStatus
  priority?: TaskPriority
  assigned_to?: string | null
  due_date?: string | null
}

export interface TaskUpdateRequest {
  title?: string
  description?: string | null
  status?: TaskStatus
  priority?: TaskPriority
  assigned_to?: string | null
  due_date?: string | null
}

export interface TaskListParams {
  limit?: number
  offset?: number
  status?: TaskStatus
  priority?: TaskPriority
  assigned_to?: string
  unassigned_only?: boolean
}

export interface WorkspaceTaskListParams extends TaskListParams {
  project_id?: string
  search?: string
  due_after?: string
  due_before?: string
  overdue_only?: boolean
  include_archived_projects?: boolean
}
