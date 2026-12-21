import {
  Activity,
  CheckCircle2,
  FileText,
  FolderKanban,
  ListTodo,
  RefreshCw,
  Settings2,
  Users,
} from 'lucide-react'

import { useWorkspaceActivity } from './activity-hooks'

import type {
  ActivityEvent,
  ActivityEventType,
} from './types'

interface ActivityFeedProps {
  workspaceId: string
}

const eventLabels: Record<ActivityEventType, string> = {
  'project.created': 'Created a project',
  'project.updated': 'Updated a project',
  'project.archived': 'Archived a project',
  'task.created': 'Created a task',
  'task.updated': 'Updated a task',
  'task.deleted': 'Deleted a task',
  'document.uploaded': 'Uploaded a document',
  'document.deleted': 'Deleted a document',
  'workspace.updated': 'Updated workspace settings',
  'member.added': 'Added a workspace member',
  'member.role_changed': 'Changed a member role',
  'member.removed': 'Removed a workspace member',
}

const resourceIcons = {
  project: FolderKanban,
  task: ListTodo,
  document: FileText,
  workspace: Settings2,
  member: Users,
} as const

function getResourceName(event: ActivityEvent): string {
  const metadata = event.metadata

  const possibleNames = [
    'name',
    'title',
    'filename',
    'file_name',
    'project_name',
    'task_title',
    'document_name',
  ]

  for (const key of possibleNames) {
    const value = metadata[key]

    if (typeof value === 'string' && value.trim()) {
      return value.trim()
    }
  }

  return event.resource_type
}

function formatRelativeTime(value: string): string {
  const timestamp = new Date(value).getTime()

  if (Number.isNaN(timestamp)) {
    return 'Recently'
  }

  const difference = timestamp - Date.now()
  const seconds = Math.round(difference / 1000)
  const minutes = Math.round(seconds / 60)
  const hours = Math.round(minutes / 60)
  const days = Math.round(hours / 24)

  const formatter = new Intl.RelativeTimeFormat('en', {
    numeric: 'auto',
  })

  if (Math.abs(seconds) < 60) {
    return formatter.format(seconds, 'second')
  }

  if (Math.abs(minutes) < 60) {
    return formatter.format(minutes, 'minute')
  }

  if (Math.abs(hours) < 24) {
    return formatter.format(hours, 'hour')
  }

  if (Math.abs(days) < 30) {
    return formatter.format(days, 'day')
  }

  return new Intl.DateTimeFormat('en', {
    month: 'short',
    day: 'numeric',
    year: timestamp < Date.now() - 365 * 24 * 60 * 60 * 1000
      ? 'numeric'
      : undefined,
  }).format(timestamp)
}

function getAbsoluteTime(value: string): string {
  const timestamp = new Date(value)

  if (Number.isNaN(timestamp.getTime())) {
    return 'Date unavailable'
  }

  return new Intl.DateTimeFormat('en', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(timestamp)
}

function ActivityItem({ event }: { event: ActivityEvent }) {
  const Icon = resourceIcons[event.resource_type]
  const resourceName = getResourceName(event)

  return (
    <li className="activity-feed-item">
      <span className="activity-feed-icon" aria-hidden="true">
        <Icon size={15} />
      </span>

      <div className="activity-feed-copy">
        <p className="activity-feed-description">
          <strong>{eventLabels[event.event_type]}</strong>
          <span className="activity-feed-resource">
            {resourceName}
          </span>
        </p>

        <div className="activity-feed-meta">
          <span>
            {event.actor_id ? 'Workspace member' : 'System'}
          </span>
          <span aria-hidden="true">·</span>
          <time
            dateTime={event.created_at}
            title={getAbsoluteTime(event.created_at)}
          >
            {formatRelativeTime(event.created_at)}
          </time>
        </div>
      </div>
    </li>
  )
}

export default function ActivityFeed({
  workspaceId,
}: ActivityFeedProps) {
  const {
    data,
    isLoading,
    isError,
    refetch,
    isFetching,
  } = useWorkspaceActivity(workspaceId, {
    limit: 8,
    offset: 0,
  })

  if (!workspaceId) {
    return (
      <div className="activity-empty">
        <div className="activity-empty-icon">
          <Activity size={20} />
        </div>
        <strong>Select a workspace to view activity</strong>
        <p>Workspace updates will appear here.</p>
      </div>
    )
  }

  if (isLoading) {
    return (
      <div
        className="activity-feed-state"
        role="status"
        aria-live="polite"
      >
        <span className="activity-feed-loading-icon">
          <Activity size={19} />
        </span>
        <span>Loading workspace activity…</span>
      </div>
    )
  }

  if (isError) {
    return (
      <div className="activity-empty" role="alert">
        <div className="activity-empty-icon">
          <Activity size={20} />
        </div>
        <strong>Unable to load recent activity</strong>
        <p>Please check your connection and try again.</p>
        <button
          type="button"
          className="activity-retry-button"
          onClick={() => void refetch()}
          disabled={isFetching}
        >
          <RefreshCw size={13} />
          {isFetching ? 'Retrying…' : 'Try again'}
        </button>
      </div>
    )
  }

  const events = data?.items ?? []

  if (events.length === 0) {
    return (
      <div className="activity-empty">
        <div className="activity-empty-icon">
          <CheckCircle2 size={20} />
        </div>
        <strong>Your workspace is ready for activity</strong>
        <p>
          Project, task, document and member updates will
          appear here as your team works.
        </p>
      </div>
    )
  }

  return (
    <div
      className="activity-feed"
      aria-label="Recent workspace events"
      aria-busy={isFetching}
    >
      <ul className="activity-feed-list">
        {events.map((event) => (
          <ActivityItem key={event.id} event={event} />
        ))}
      </ul>
    </div>
  )
}
