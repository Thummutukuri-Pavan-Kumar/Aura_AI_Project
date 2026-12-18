
import { useEffect, useMemo, useState } from 'react'
import {
  Archive,
  ArrowUpRight,
  FolderKanban,
  MoreHorizontal,
  Pencil,
  Plus,
  Search,
  X,
} from 'lucide-react'
import { z } from 'zod'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'

import {
  useArchiveProject,
  useCreateProject,
  useProjects,
  useUpdateProject,
} from '../features/projects/project-hooks'

import type { Project } from '../features/projects/types'

import { useActiveWorkspace } from '../features/workspaces/workspace-context-state'
const EMPTY_PROJECTS: Project[] = []
const projectSchema = z.object({
  name: z.string()
    .trim()
    .min(2, 'Project name must contain at least 2 characters.')
    .max(120, 'Project name cannot exceed 120 characters.'),
  description: z.string()
    .max(2000, 'Description cannot exceed 2000 characters.'),
})

type ProjectFormValues = z.infer<typeof projectSchema>

type ProjectFilter = 'active' | 'archived'

const emptyFormValues: ProjectFormValues = {
  name: '',
  description: '',
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat('en', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(new Date(value))
}

function ProjectFormModal({
  project,
  onClose,
  onSubmit,
  isSubmitting,
}: {
  project: Project | null
  onClose: () => void
  onSubmit: (values: ProjectFormValues) => void
  isSubmitting: boolean
}) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ProjectFormValues>({
    resolver: zodResolver(projectSchema),
    defaultValues: emptyFormValues,
  })

  useEffect(() => {
    reset(
      project
        ? {
            name: project.name,
            description: project.description ?? '',
          }
        : emptyFormValues,
    )
  }, [project, reset])

  useEffect(() => {
    function handleEscape(event: KeyboardEvent) {
      if (event.key === 'Escape' && !isSubmitting) {
        onClose()
      }
    }

    document.addEventListener('keydown', handleEscape)

    return () => {
      document.removeEventListener('keydown', handleEscape)
    }
  }, [onClose, isSubmitting])

  return (
    <div
      className="project-modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !isSubmitting) {
          onClose()
        }
      }}
    >
      <section
        className="project-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="project-modal-title"
      >
        <div className="project-modal-header">
          <div>
            <span className="project-modal-eyebrow">
              PROJECT MANAGEMENT
            </span>
            <h2 id="project-modal-title">
              {project ? 'Edit project' : 'Create a project'}
            </h2>
            <p>
              {project
                ? 'Update your project information.'
                : 'Give your next initiative a name and description.'}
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
          className="project-form"
          onSubmit={handleSubmit(onSubmit)}
          noValidate
        >
          <div className="project-form-field">
            <label htmlFor="project-name">Project name</label>
            <input
              id="project-name"
              type="text"
              placeholder="e.g. Customer Intelligence Platform"
              maxLength={120}
              autoFocus
              {...register('name')}
            />
            {errors.name && (
              <span className="project-field-error">
                {errors.name.message}
              </span>
            )}
          </div>

          <div className="project-form-field">
            <label htmlFor="project-description">
              Description <span>Optional</span>
            </label>
            <textarea
              id="project-description"
              rows={5}
              maxLength={2000}
              placeholder="What is this project about? What are you trying to achieve?"
              {...register('description')}
            />
            {errors.description && (
              <span className="project-field-error">
                {errors.description.message}
              </span>
            )}
          </div>

          <div className="project-form-actions">
            <button
              type="button"
              className="project-secondary-button"
              onClick={onClose}
              disabled={isSubmitting}
            >
              Cancel
            </button>

            <button
              type="submit"
              className="primary-button"
              disabled={isSubmitting}
            >
              {isSubmitting
                ? 'Saving...'
                : project
                  ? 'Save changes'
                  : 'Create project'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}

export default function ProjectsPage() {
  const {
    selectedWorkspace,
    activeWorkspaceId,
    isLoading: workspacesLoading,
    isError: workspacesError,
  } = useActiveWorkspace()

  const [filter, setFilter] = useState<ProjectFilter>('active')
  const [search, setSearch] = useState('')
  const [editingProject, setEditingProject] = useState<Project | null>(null)
  const [isCreating, setIsCreating] = useState(false)

  const projectsQuery = useProjects(activeWorkspaceId, {
    limit: 100,
    offset: 0,
    include_archived: true,
  })

  const createMutation = useCreateProject(activeWorkspaceId)
  const updateMutation = useUpdateProject(
    activeWorkspaceId,
    editingProject?.id ?? '',
  )
  const archiveMutation = useArchiveProject(activeWorkspaceId)

  const projects = projectsQuery.data?.items ?? EMPTY_PROJECTS

  const activeProjects = useMemo(
    () => projects.filter((project) => !project.is_archived),
    [projects],
  )

  const archivedProjects = useMemo(
    () => projects.filter((project) => project.is_archived),
    [projects],
  )

  const visibleProjects = useMemo(() => {
    const source =
      filter === 'active' ? activeProjects : archivedProjects

    const normalizedSearch = search.trim().toLowerCase()

    if (!normalizedSearch) {
      return source
    }

    return source.filter((project) => {
      const nameMatches = project.name
        .toLowerCase()
        .includes(normalizedSearch)

      const descriptionMatches =
        project.description?.toLowerCase().includes(normalizedSearch) ?? false

      return nameMatches || descriptionMatches
    })
  }, [filter, activeProjects, archivedProjects, search])

  const isLoading = workspacesLoading || projectsQuery.isLoading
  const isError = workspacesError || projectsQuery.isError

  const closeModal = () => {
    setIsCreating(false)
    setEditingProject(null)
  }

  const handleProjectSubmit = async (values: ProjectFormValues) => {
    const payload = {
      name: values.name.trim(),
      description: values.description.trim() || null,
    }

    try {
      if (editingProject) {
        await updateMutation.mutateAsync(payload)
        toast.success('Project updated successfully.')
      } else {
        await createMutation.mutateAsync(payload)
        toast.success('Project created successfully.')
      }

      closeModal()
    } catch {
      toast.error(
        editingProject
          ? 'Unable to update the project. Please try again.'
          : 'Unable to create the project. Please try again.',
      )
    }
  }

  const handleArchive = async (project: Project) => {
    const confirmed = window.confirm(
      `Archive "${project.name}"? You can still view it from the archived projects tab.`,
    )

    if (!confirmed) {
      return
    }

    try {
      await archiveMutation.mutateAsync(project.id)
      toast.success('Project archived successfully.')
    } catch {
      toast.error('Unable to archive this project. Please try again.')
    }
  }

  return (
    <>
      <div className="eyebrow">
        <FolderKanban size={13} className="eyebrow-icon" />
        <span>PROJECT MANAGEMENT</span>
      </div>

      <div className="projects-heading">
        <div>
          <h1>Projects</h1>
          <p>
            Organize your initiatives and keep your team's work moving.
          </p>
          {selectedWorkspace && (
            <span className="projects-workspace-label">
              <span className="projects-workspace-dot" />
              {selectedWorkspace.name}
            </span>
          )}
        </div>

        <button
          type="button"
          className="primary-button"
          onClick={() => setIsCreating(true)}
          disabled={!activeWorkspaceId || isLoading || isError}
        >
          <Plus size={16} />
          New project
        </button>
      </div>

      {!isLoading && !isError && (
        <section className="projects-summary">
          <div className="projects-summary-card">
            <span className="projects-summary-icon">
              <FolderKanban size={18} />
            </span>
            <div>
              <strong>{activeProjects.length}</strong>
              <span>Active projects</span>
            </div>
          </div>

          <div className="projects-summary-card">
            <span className="projects-summary-icon archived">
              <Archive size={18} />
            </span>
            <div>
              <strong>{archivedProjects.length}</strong>
              <span>Archived projects</span>
            </div>
          </div>
        </section>
      )}

      <section className="projects-toolbar">
        <div className="projects-tabs" role="tablist" aria-label="Project status">
          <button
            type="button"
            role="tab"
            aria-selected={filter === 'active'}
            className={filter === 'active' ? 'active' : ''}
            onClick={() => setFilter('active')}
          >
            Active
            <span>{activeProjects.length}</span>
          </button>

          <button
            type="button"
            role="tab"
            aria-selected={filter === 'archived'}
            className={filter === 'archived' ? 'active' : ''}
            onClick={() => setFilter('archived')}
          >
            Archived
            <span>{archivedProjects.length}</span>
          </button>
        </div>

        <label className="projects-search">
          <Search size={17} />
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search projects..."
            aria-label="Search projects"
          />
          {search && (
            <button
              type="button"
              aria-label="Clear search"
              onClick={() => setSearch('')}
            >
              <X size={15} />
            </button>
          )}
        </label>
      </section>

      {isLoading && (
        <section className="projects-state" aria-live="polite">
          <div className="projects-loading-mark" />
          <strong>Loading your projects...</strong>
          <p>Fetching projects from your active workspace.</p>
        </section>
      )}

      {isError && (
        <section className="projects-state projects-error" role="alert">
          <strong>Unable to load projects</strong>
          <p>
            Something went wrong while retrieving your workspace projects.
          </p>
          <button
            type="button"
            className="project-secondary-button"
            onClick={() => void projectsQuery.refetch()}
          >
            Try again
          </button>
        </section>
      )}

      {!isLoading && !isError && !activeWorkspaceId && (
        <section className="projects-state">
          <FolderKanban size={28} />
          <strong>No workspace selected</strong>
          <p>Select an available workspace to manage projects.</p>
        </section>
      )}

      {!isLoading && !isError && activeWorkspaceId && (
        <>
          {visibleProjects.length === 0 ? (
            <section className="projects-state">
              <div className="projects-empty-icon">
                {search ? <Search size={24} /> : <FolderKanban size={26} />}
              </div>

              <strong>
                {search
                  ? 'No matching projects'
                  : filter === 'active'
                    ? 'Your project space is ready'
                    : 'No archived projects'}
              </strong>

              <p>
                {search
                  ? 'Try a different project name or description.'
                  : filter === 'active'
                    ? "Create your first project to organize your team's work."
                    : 'Projects you archive will appear here.'}
              </p>

              {!search && filter === 'active' && (
                <button
                  type="button"
                  className="primary-button"
                  onClick={() => setIsCreating(true)}
                >
                  <Plus size={16} />
                  Create your first project
                </button>
              )}
            </section>
          ) : (
            <section className="projects-grid" aria-label="Projects">
              {visibleProjects.map((project) => (
                <article className="project-card" key={project.id}>
                  <div className="project-card-top">
                    <div className="project-card-icon">
                      <FolderKanban size={19} />
                    </div>

                    <div className="project-card-actions">
                      <button
                        type="button"
                        aria-label={`Edit ${project.name}`}
                        title="Edit project"
                        onClick={() => setEditingProject(project)}
                        disabled={project.is_archived}
                      >
                        <Pencil size={15} />
                      </button>

                      {!project.is_archived && (
                        <button
                          type="button"
                          aria-label={`Archive ${project.name}`}
                          title="Archive project"
                          onClick={() => void handleArchive(project)}
                          disabled={archiveMutation.isPending}
                        >
                          <MoreHorizontal size={17} />
                        </button>
                      )}
                    </div>
                  </div>

                  <h2 className="project-card-title">{project.name}</h2>

                  <p className="project-card-description">
                    {project.description || 'No project description provided.'}
                  </p>

                  <div className="project-card-footer">
                    <span className={`project-status ${project.is_archived ? 'archived' : 'active'}`}>
                      <span />
                      {project.is_archived ? 'Archived' : 'Active'}
                    </span>

                    <span className="project-created-date">
                      Created {formatDate(project.created_at)}
                    </span>
                  </div>

                  <div className="project-card-bottom">
                    <span>Last updated {formatDate(project.updated_at)}</span>
                    <ArrowUpRight size={15} />
                  </div>
                </article>
              ))}
            </section>
          )}

          {projectsQuery.data && projectsQuery.data.total > 100 && (
            <p className="projects-pagination-note">
              Showing the first 100 projects. Additional pagination will be
              added when we implement the expanded project browsing experience.
            </p>
          )}
        </>
      )}

      {(isCreating || editingProject) && (
        <ProjectFormModal
          project={editingProject}
          onClose={closeModal}
          onSubmit={handleProjectSubmit}
          isSubmitting={
            createMutation.isPending || updateMutation.isPending
          }
        />
      )}
    </>
  )
}

