
import { useMemo, useState } from 'react'
import {
  AlertCircle,
  CalendarDays,
  Check,
  ChevronLeft,
  ChevronRight,
  Circle,
  Clock3,
  Filter,
  ListTodo,
  LoaderCircle,
  Pencil,
  Plus,
  Search,
  Trash2,
  X,
  Zap,
} from 'lucide-react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import {
  useCreateTask,
  useWorkspaceTasks,
} from '../features/tasks/task-hooks'
import {
  deleteTask,
  updateTask,
} from '../features/tasks/task-api'
import type {
  Task,
  TaskCreateRequest,
  TaskStatus,
  TaskUpdateRequest,
  WorkspaceTaskListParams,
} from '../features/tasks/types'
import {
  defaultTaskFormValues,
  taskFormSchema,
} from '../features/tasks/schemas/task-schema'
import type {
  TaskFormValues,
} from '../features/tasks/schemas/task-schema'

import { useProjects } from '../features/projects/project-hooks'
import type { Project } from '../features/projects/types'
import { useWorkspaceMembers } from '../features/workspaces/workspace-hooks'
import { useActiveWorkspace } from '../features/workspaces/workspace-context-state'

const PAGE_SIZE = 20
const EMPTY_PROJECTS: Project[] = []
const EMPTY_MEMBERS: {
  user_id: string
  email: string
  role: string
}[] = []
const EMPTY_TASKS: Task[] = []

const STATUS_OPTIONS: {
  value: TaskStatus
  label: string
}[] = [
  { value: 'todo', label: 'To do' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'blocked', label: 'Blocked' },
  { value: 'completed', label: 'Completed' },
]

const PRIORITY_OPTIONS = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'urgent', label: 'Urgent' },
] as const

function formatDate(value: string | null): string {
  if (!value) return 'No due date'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return 'Invalid date'

  return new Intl.DateTimeFormat('en', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

function toDateInputValue(value: string | null): string {
  if (!value) return ''

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return ''

  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')

  return `${year}-${month}-${day}`
}

function toApiDateTime(value: string): string | null {
  if (!value) return null

  // Interpret the selected date in the user's local timezone.
  // The API receives a timezone-aware ISO 8601 datetime.
  return new Date(`${value}T23:59:00`).toISOString()
}

function isOverdue(task: Task): boolean {
  if (!task.due_date || task.status === 'completed') return false

  return new Date(task.due_date).getTime() < Date.now()
}



function getPriorityLabel(priority: Task['priority']): string {
  return PRIORITY_OPTIONS.find((item) => item.value === priority)?.label
    ?? priority
}

function TaskFormModal({
  task,
  projects,
  members,
  initialProjectId,
  isSubmitting,
  onClose,
  onSubmit,
}: {
  task: Task | null
  projects: Project[]
  members: { user_id: string; email: string; role: string }[]
  initialProjectId: string
  isSubmitting: boolean
  onClose: () => void
  onSubmit: (
    values: TaskFormValues,
    projectId: string,
  ) => Promise<void>
}) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<TaskFormValues>({
    resolver: zodResolver(taskFormSchema),
    defaultValues: task
      ? {
          title: task.title,
          description: task.description ?? '',
          status: task.status,
          priority: task.priority,
          assigned_to: task.assigned_to ?? '',
          due_date: toDateInputValue(task.due_date),
        }
      : defaultTaskFormValues,
  })

  const [projectId, setProjectId] = useState(
    task?.project_id ?? initialProjectId,
  )

  return (
    <div
      className="task-modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !isSubmitting) {
          onClose()
        }
      }}
    >
      <section
        className="task-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="task-modal-title"
      >
        <div className="task-modal-header">
          <div>
            <span className="task-modal-eyebrow">
              TASK MANAGEMENT
            </span>
            <h2 id="task-modal-title">
              {task ? 'Edit task' : 'Create a task'}
            </h2>
            <p>
              {task
                ? 'Update the details and keep your project moving.'
                : 'Add a task, assign ownership and set a deadline.'}
            </p>
          </div>

          <button
            type="button"
            className="icon-button"
            aria-label="Close dialog"
            onClick={onClose}
            disabled={isSubmitting}
          >
            <X size={18} />
          </button>
        </div>

        <form
          className="task-form"
          onSubmit={handleSubmit((values) => onSubmit(values, projectId))}
          noValidate
        >
          <div className="task-form-field">
            <label htmlFor="task-title">Task title</label>
            <input
              id="task-title"
              type="text"
              maxLength={200}
              placeholder="e.g. Implement authentication flow"
              autoFocus
              {...register('title')}
            />
            {errors.title && (
              <span className="task-field-error">
                {errors.title.message}
              </span>
            )}
          </div>

          <div className="task-form-field">
            <label htmlFor="task-description">
              Description <span>Optional</span>
            </label>
            <textarea
              id="task-description"
              rows={3}
              maxLength={10000}
              placeholder="Add context, acceptance criteria or useful notes..."
              {...register('description')}
            />
            {errors.description && (
              <span className="task-field-error">
                {errors.description.message}
              </span>
            )}
          </div>

          <div className="task-form-grid">
            <div className="task-form-field">
              <label htmlFor="task-project">Project</label>
              <select
                id="task-project"
                value={projectId}
                onChange={(event) => setProjectId(event.target.value)}
                disabled={Boolean(task)}
                required
              >
                <option value="">Select a project</option>
                {projects.map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
              </select>
              {task && (
                <span className="task-field-hint">
                  A task cannot be moved between projects yet.
                </span>
              )}
            </div>

            <div className="task-form-field">
              <label htmlFor="task-assignee">
                Assignee <span>Optional</span>
              </label>
              <select
                id="task-assignee"
                {...register('assigned_to')}
              >
                <option value="">Unassigned</option>
                {members.map((member) => (
                  <option key={member.user_id} value={member.user_id}>
                    {member.email}
                  </option>
                ))}
              </select>
            </div>

            <div className="task-form-field">
              <label htmlFor="task-status">Status</label>
              <select id="task-status" {...register('status')}>
                {STATUS_OPTIONS.map((status) => (
                  <option key={status.value} value={status.value}>
                    {status.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="task-form-field">
              <label htmlFor="task-priority">Priority</label>
              <select id="task-priority" {...register('priority')}>
                {PRIORITY_OPTIONS.map((priority) => (
                  <option key={priority.value} value={priority.value}>
                    {priority.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="task-form-field">
            <label htmlFor="task-due-date">
              Due date <span>Optional</span>
            </label>
            <input
              id="task-due-date"
              type="date"
              {...register('due_date')}
            />
            {errors.due_date && (
              <span className="task-field-error">
                {errors.due_date.message}
              </span>
            )}
          </div>

          <div className="task-form-actions">
            <button
              type="button"
              className="task-secondary-button"
              onClick={onClose}
              disabled={isSubmitting}
            >
              Cancel
            </button>

            <button
              type="submit"
              className="primary-button"
              disabled={isSubmitting || !projectId}
            >
              {isSubmitting
                ? 'Saving...'
                : task
                  ? 'Save changes'
                  : 'Create task'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}

function TaskStatusControl({
  task,
  onChange,
  disabled,
}: {
  task: Task
  onChange: (task: Task, status: TaskStatus) => void
  disabled: boolean
}) {
  return (
    <select
      className={`task-status-select task-status-${task.status}`}
      aria-label={`Change status for ${task.title}`}
      value={task.status}
      disabled={disabled}
      onChange={(event) => {
        onChange(task, event.target.value as TaskStatus)
      }}
    >
      {STATUS_OPTIONS.map((status) => (
        <option key={status.value} value={status.value}>
          {status.label}
        </option>
      ))}
    </select>
  )
}

export default function TasksPage() {
  const {
    selectedWorkspace,
    activeWorkspaceId,
    isLoading: workspacesLoading,
    isError: workspacesError,
  } = useActiveWorkspace()

  const queryClient = useQueryClient()

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [priorityFilter, setPriorityFilter] = useState('')
  const [projectFilter, setProjectFilter] = useState('')
  const [assigneeFilter, setAssigneeFilter] = useState('')
  const [overdueOnly, setOverdueOnly] = useState(false)
  const [page, setPage] = useState(0)
  const [showFilters, setShowFilters] = useState(false)
  const [editingTask, setEditingTask] = useState<Task | null>(null)
  const [isCreating, setIsCreating] = useState(false)

  const { data: projectsData, isLoading: projectsLoading } = useProjects(
    activeWorkspaceId,
    {
      limit: 100,
      offset: 0,
      include_archived: false,
    },
  )

  const { data: membersData, isLoading: membersLoading } =
    useWorkspaceMembers(activeWorkspaceId)

  const projects = projectsData?.items ?? EMPTY_PROJECTS
  const members = membersData?.items ?? EMPTY_MEMBERS

  const taskParams = useMemo<WorkspaceTaskListParams>(() => ({
    limit: PAGE_SIZE,
    offset: page * PAGE_SIZE,
    ...(search.trim() ? { search: search.trim() } : {}),
    ...(statusFilter ? { status: statusFilter as TaskStatus } : {}),
    ...(priorityFilter
      ? { priority: priorityFilter as Task['priority'] }
      : {}),
    ...(projectFilter ? { project_id: projectFilter } : {}),
    ...(assigneeFilter ? { assigned_to: assigneeFilter } : {}),
    ...(overdueOnly ? { overdue_only: true } : {}),
  }), [
    page,
    search,
    statusFilter,
    priorityFilter,
    projectFilter,
    assigneeFilter,
    overdueOnly,
  ])

  const {
    data: tasksData,
    isLoading: tasksLoading,
    isError: tasksError,
    error: tasksErrorDetails,
    refetch,
    isFetching,
  } = useWorkspaceTasks(activeWorkspaceId, taskParams)

  const selectedProjectId = projectFilter || projects[0]?.id || ''

  const createTaskMutation = useCreateTask(
    activeWorkspaceId,
    selectedProjectId,
  )

  const updateTaskMutation = useMutation({
    mutationFn: ({
      task,
      changes,
    }: {
      task: Task
      changes: TaskUpdateRequest
    }) => updateTask(
      activeWorkspaceId,
      task.project_id,
      task.id,
      changes,
    ),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['tasks', activeWorkspaceId],
      })
    },
  })

  const deleteTaskMutation = useMutation({
    mutationFn: (task: Task) => deleteTask(
      activeWorkspaceId,
      task.project_id,
      task.id,
    ),
    onSuccess: () => {
      toast.success('Task deleted.')
      queryClient.invalidateQueries({
        queryKey: ['tasks', activeWorkspaceId],
      })
    },
    onError: () => {
      toast.error('Unable to delete the task. Please try again.')
    },
  })

  const tasks = tasksData?.items ?? EMPTY_TASKS
  const totalTasks = tasksData?.total ?? 0
  const totalPages = Math.max(1, Math.ceil(totalTasks / PAGE_SIZE))

  const projectNames = useMemo(
    () => new Map(projects.map((project) => [project.id, project.name])),
    [projects],
  )

  const memberEmails = useMemo(
    () => new Map(members.map((member) => [
      member.user_id,
      member.email,
    ])),
    [members],
  )

  const stats = useMemo(() => ({
    total: totalTasks,
    completed: tasks.filter((task) => task.status === 'completed').length,
    inProgress: tasks.filter((task) => task.status === 'in_progress').length,
    overdue: tasks.filter(isOverdue).length,
  }), [tasks, totalTasks])

  async function handleFormSubmit(
    values: TaskFormValues,
    projectId: string,
  ) {
    if (!projectId) {
      toast.error('Select a project before saving this task.')
      return
    }

    const payload: TaskCreateRequest = {
      title: values.title,
      description: values.description.trim() || null,
      status: values.status,
      priority: values.priority,
      assigned_to: values.assigned_to || null,
      due_date: toApiDateTime(values.due_date),
    }

    try {
      if (editingTask) {
        const changes: TaskUpdateRequest = payload
        await updateTaskMutation.mutateAsync({
          task: editingTask,
          changes,
        })
        toast.success('Task updated successfully.')
      } else {
        await createTaskMutation.mutateAsync(payload)
        toast.success('Task created successfully.')
      }

      setEditingTask(null)
      setIsCreating(false)
    } catch {
      toast.error(
        editingTask
          ? 'Unable to update the task. Please try again.'
          : 'Unable to create the task. Please try again.',
      )
    }
  }

  async function handleStatusChange(task: Task, status: TaskStatus) {
  try {
    await updateTaskMutation.mutateAsync({
      task,
      changes: { status },
    })

    toast.success('Task status updated successfully.')
  } catch {
    toast.error('Unable to update the task. Please try again.')
  }
}

  function handleDelete(task: Task) {
    const confirmed = window.confirm(
      `Delete "${task.title}"? This action cannot be undone.`,
    )

    if (confirmed) {
      deleteTaskMutation.mutate(task)
    }
  }

  function resetFilters() {
    setSearch('')
    setStatusFilter('')
    setPriorityFilter('')
    setProjectFilter('')
    setAssigneeFilter('')
    setOverdueOnly(false)
    setPage(0)
  }

  const hasActiveFilters = Boolean(
    search
    || statusFilter
    || priorityFilter
    || projectFilter
    || assigneeFilter
    || overdueOnly,
  )

  if (workspacesLoading) {
    return (
      <div className="tasks-page">
        <div className="tasks-loading-state">
          <LoaderCircle className="tasks-spinner" size={26} />
          <p>Loading your workspace...</p>
        </div>
      </div>
    )
  }

  if (workspacesError || !activeWorkspaceId) {
    return (
      <div className="tasks-page">
        <div className="tasks-empty-state">
          <AlertCircle size={30} />
          <h2>Workspace unavailable</h2>
          <p>We couldn't load your active workspace. Try switching workspaces.</p>
        </div>
      </div>
    )
  }

  return (
    <div className="tasks-page">
      <header className="tasks-heading">
        <div>
          <div className="tasks-eyebrow">
            <span className="tasks-eyebrow-dot" />
            WORKSPACE PRODUCTIVITY
          </div>
          <h1>Tasks</h1>
          <p>
            Plan the work, keep ownership clear and move projects forward.
          </p>
          <span className="tasks-workspace-context">
            <ListTodo size={14} />
            {selectedWorkspace?.name ?? 'Active workspace'}
          </span>
        </div>

        <button
          type="button"
          className="primary-button tasks-create-button"
          onClick={() => {
            setEditingTask(null)
            setIsCreating(true)
          }}
          disabled={projectsLoading || projects.length === 0}
        >
          <Plus size={17} />
          New task
        </button>
      </header>

      <section className="tasks-summary" aria-label="Task summary">
        <article className="tasks-summary-card">
          <div className="tasks-summary-icon tasks-summary-icon-total">
            <ListTodo size={19} />
          </div>
          <div>
            <span>Total tasks</span>
            <strong>{stats.total}</strong>
            <small>In this filtered view</small>
          </div>
        </article>

        <article className="tasks-summary-card">
          <div className="tasks-summary-icon tasks-summary-icon-progress">
            <Clock3 size={19} />
          </div>
          <div>
            <span>In progress</span>
            <strong>{stats.inProgress}</strong>
            <small>On the current page</small>
          </div>
        </article>

        <article className="tasks-summary-card">
          <div className="tasks-summary-icon tasks-summary-icon-complete">
            <Check size={19} />
          </div>
          <div>
            <span>Completed</span>
            <strong>{stats.completed}</strong>
            <small>On the current page</small>
          </div>
        </article>

        <article className="tasks-summary-card">
          <div className="tasks-summary-icon tasks-summary-icon-overdue">
            <Zap size={19} />
          </div>
          <div>
            <span>Overdue</span>
            <strong>{stats.overdue}</strong>
            <small>On the current page</small>
          </div>
        </article>
      </section>

      <section className="tasks-toolbar">
        <div className="tasks-search">
          <Search size={17} />
          <input
            type="search"
            placeholder="Search tasks by title..."
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setPage(0)
            }}
            aria-label="Search tasks"
          />
          {search && (
            <button
              type="button"
              aria-label="Clear search"
              onClick={() => {
                setSearch('')
                setPage(0)
              }}
            >
              <X size={15} />
            </button>
          )}
        </div>

        <div className="tasks-toolbar-actions">
          <button
            type="button"
            className={`tasks-filter-button ${showFilters ? 'is-active' : ''}`}
            onClick={() => setShowFilters((value) => !value)}
          >
            <Filter size={16} />
            Filters
            {hasActiveFilters && <span className="tasks-filter-indicator" />}
          </button>

          <button
            type="button"
            className={`tasks-overdue-button ${overdueOnly ? 'is-active' : ''}`}
            onClick={() => {
              setOverdueOnly((value) => !value)
              setPage(0)
            }}
          >
            <AlertCircle size={15} />
            Overdue
          </button>
        </div>
      </section>

      {showFilters && (
        <section className="tasks-filter-panel">
          <div className="tasks-filter-field">
            <label htmlFor="filter-project">Project</label>
            <select
              id="filter-project"
              value={projectFilter}
              onChange={(event) => {
                setProjectFilter(event.target.value)
                setPage(0)
              }}
            >
              <option value="">All projects</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </div>

          <div className="tasks-filter-field">
            <label htmlFor="filter-status">Status</label>
            <select
              id="filter-status"
              value={statusFilter}
              onChange={(event) => {
                setStatusFilter(event.target.value)
                setPage(0)
              }}
            >
              <option value="">All statuses</option>
              {STATUS_OPTIONS.map((status) => (
                <option key={status.value} value={status.value}>
                  {status.label}
                </option>
              ))}
            </select>
          </div>

          <div className="tasks-filter-field">
            <label htmlFor="filter-priority">Priority</label>
            <select
              id="filter-priority"
              value={priorityFilter}
              onChange={(event) => {
                setPriorityFilter(event.target.value)
                setPage(0)
              }}
            >
              <option value="">All priorities</option>
              {PRIORITY_OPTIONS.map((priority) => (
                <option key={priority.value} value={priority.value}>
                  {priority.label}
                </option>
              ))}
            </select>
          </div>

          <div className="tasks-filter-field">
            <label htmlFor="filter-assignee">Assignee</label>
            <select
              id="filter-assignee"
              value={assigneeFilter}
              onChange={(event) => {
                setAssigneeFilter(event.target.value)
                setPage(0)
              }}
            >
              <option value="">All members</option>
              {members.map((member) => (
                <option key={member.user_id} value={member.user_id}>
                  {member.email}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            className="tasks-reset-filters"
            onClick={resetFilters}
            disabled={!hasActiveFilters}
          >
            Reset filters
          </button>
        </section>
      )}

      <section className="tasks-list-section">
        <div className="tasks-list-header">
          <div>
            <h2>All tasks</h2>
            <p>
              {totalTasks} {totalTasks === 1 ? 'task' : 'tasks'} found
            </p>
          </div>

          {isFetching && !tasksLoading && (
            <span className="tasks-refresh-indicator">
              <LoaderCircle size={14} className="tasks-spinner" />
              Updating
            </span>
          )}
        </div>

        {projectsLoading || membersLoading || tasksLoading ? (
          <div className="tasks-loading-state">
            <LoaderCircle className="tasks-spinner" size={26} />
            <p>Loading tasks and workspace details...</p>
          </div>
        ) : tasksError ? (
          <div className="tasks-empty-state">
            <AlertCircle size={30} />
            <h3>Couldn't load tasks</h3>
            <p>
              {tasksErrorDetails instanceof Error
                ? tasksErrorDetails.message
                : 'Something went wrong while retrieving your tasks.'}
            </p>
            <button
              type="button"
              className="task-secondary-button"
              onClick={() => refetch()}
            >
              Try again
            </button>
          </div>
        ) : projects.length === 0 ? (
          <div className="tasks-empty-state">
            <ListTodo size={32} />
            <h3>Create your first project</h3>
            <p>
              Tasks belong to projects. Create a project before adding tasks
              to your workspace.
            </p>
          </div>
        ) : tasks.length === 0 ? (
          <div className="tasks-empty-state">
            <Circle size={32} />
            <h3>{hasActiveFilters ? 'No matching tasks' : 'No tasks yet'}</h3>
            <p>
              {hasActiveFilters
                ? 'Try adjusting your filters or search terms.'
                : 'Create your first task and start organizing your work.'}
            </p>
            {hasActiveFilters ? (
              <button
                type="button"
                className="task-secondary-button"
                onClick={resetFilters}
              >
                Clear filters
              </button>
            ) : (
              <button
                type="button"
                className="primary-button"
                onClick={() => setIsCreating(true)}
              >
                <Plus size={16} />
                Create your first task
              </button>
            )}
          </div>
        ) : (
          <>
            <div className="tasks-table-wrap">
              <table className="tasks-table">
                <thead>
                  <tr>
                    <th>Task</th>
                    <th>Project</th>
                    <th>Status</th>
                    <th>Priority</th>
                    <th>Assignee</th>
                    <th>Due date</th>
                    <th aria-label="Actions" />
                  </tr>
                </thead>

                <tbody>
                  {tasks.map((task) => (
                    <tr key={task.id}>
                      <td>
                        <div className="task-title-cell">
                          <span
                            className={`task-status-marker task-status-marker-${task.status}`}
                          />
                          <div>
                            <strong>{task.title}</strong>
                            {task.description && (
                              <span>{task.description}</span>
                            )}
                          </div>
                        </div>
                      </td>

                      <td>
                        <span className="task-project-name">
                          {projectNames.get(task.project_id) ?? 'Project'}
                        </span>
                      </td>

                      <td>
                        <TaskStatusControl
                          task={task}
                          disabled={updateTaskMutation.isPending}
                          onChange={handleStatusChange}
                        />
                      </td>

                      <td>
                        <span className={`task-priority task-priority-${task.priority}`}>
                          {task.priority === 'urgent' && <Zap size={12} />}
                          {getPriorityLabel(task.priority)}
                        </span>
                      </td>

                      <td>
                        <span className="task-assignee">
                          {task.assigned_to
                            ? memberEmails.get(task.assigned_to) ?? 'Workspace member'
                            : 'Unassigned'}
                        </span>
                      </td>

                      <td>
                        <span className={`task-due-date ${isOverdue(task) ? 'is-overdue' : ''}`}>
                          <CalendarDays size={13} />
                          {formatDate(task.due_date)}
                        </span>
                      </td>

                      <td>
                        <div className="task-row-actions">
                          <button
                            type="button"
                            className="icon-button"
                            aria-label={`Edit ${task.title}`}
                            onClick={() => {
                              setIsCreating(false)
                              setEditingTask(task)
                            }}
                          >
                            <Pencil size={15} />
                          </button>
                          <button
                            type="button"
                            className="icon-button task-delete-button"
                            aria-label={`Delete ${task.title}`}
                            onClick={() => handleDelete(task)}
                            disabled={deleteTaskMutation.isPending}
                          >
                            <Trash2 size={15} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <footer className="tasks-pagination">
              <span>
                Showing {page * PAGE_SIZE + 1}â€“
                {Math.min((page + 1) * PAGE_SIZE, totalTasks)} of {totalTasks}
              </span>

              <div>
                <button
                  type="button"
                  className="tasks-page-button"
                  aria-label="Previous page"
                  disabled={page === 0}
                  onClick={() => setPage((value) => Math.max(0, value - 1))}
                >
                  <ChevronLeft size={17} />
                </button>
                <span>
                  Page {page + 1} of {totalPages}
                </span>
                <button
                  type="button"
                  className="tasks-page-button"
                  aria-label="Next page"
                  disabled={page + 1 >= totalPages}
                  onClick={() => setPage((value) => value + 1)}
                >
                  <ChevronRight size={17} />
                </button>
              </div>
            </footer>
          </>
        )}
      </section>

      {(isCreating || editingTask) && (
        <TaskFormModal
          key={editingTask?.id ?? 'create'}
          task={editingTask}
          projects={projects}
          members={members}
          initialProjectId={selectedProjectId}
          isSubmitting={
            createTaskMutation.isPending || updateTaskMutation.isPending
          }
          onClose={() => {
            setIsCreating(false)
            setEditingTask(null)
          }}
          onSubmit={handleFormSubmit}
        />
      )}
    </div>
  )
}

