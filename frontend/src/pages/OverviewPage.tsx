
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  CheckSquare,
  CircleHelp,
  Clock3,
  FileText,
  Files,
  FolderKanban,
  MessageSquareText,
  Plus,
  ShieldCheck,
  Sparkles,
  Upload,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { useWorkspaceDashboard } from '../features/dashboard/dashboard-hooks'
import { useActiveWorkspace } from '../features/workspaces/workspace-context-state'

export default function OverviewPage() {
  const navigate = useNavigate()

  const {
    selectedWorkspace,
    activeWorkspaceId,
    isLoading: workspacesLoading,
    isError: workspacesError,
  } = useActiveWorkspace()

  const dashboard = useWorkspaceDashboard(activeWorkspaceId)

  const dashboardLoading =
    workspacesLoading ||
    (Boolean(activeWorkspaceId) && dashboard.isLoading)

  const dashboardError =
    workspacesError ||
    (Boolean(activeWorkspaceId) && dashboard.isError)

  const hasWorkspace = Boolean(selectedWorkspace)

  const statistics = [
    {
      label: 'Knowledge documents',
      value: dashboardLoading
        ? 'â€¦'
        : dashboardError
          ? 'â€”'
          : dashboard.documentCount.toLocaleString(),
      detail: 'Your workspace library',
      icon: Files,
      color: '#a78bfa',
      background: 'rgba(134,103,245,0.13)',
    },
    {
      label: 'AI conversations',
      value: dashboardLoading
        ? 'â€¦'
        : dashboardError
          ? 'â€”'
          : dashboard.conversationCount.toLocaleString(),
      detail: 'Your conversation history',
      icon: MessageSquareText,
      color: '#67b8f8',
      background: 'rgba(88,166,246,0.12)',
    },
    {
      label: 'Active projects',
      value: dashboardLoading
        ? 'â€¦'
        : dashboardError
          ? 'â€”'
          : dashboard.projectCount.toLocaleString(),
      detail: 'Projects in your workspace',
      icon: FolderKanban,
      color: '#4bd5a0',
      background: 'rgba(75,213,160,0.11)',
    },
    {
      label: 'Open tasks',
      value: dashboardLoading
        ? 'â€¦'
        : dashboardError
          ? 'â€”'
          : dashboard.openTaskCount.toLocaleString(),
      detail: 'Tasks to keep moving',
      icon: CheckSquare,
      color: '#f0b96b',
      background: 'rgba(240,185,107,0.12)',
    },
  ]

  return (
    <>
      <div className="eyebrow">
        <Sparkles size={13} className="eyebrow-icon" />
        <span>YOUR INTELLIGENT WORKSPACE</span>
      </div>

      <div className="page-heading">
        <div>
          <h1>Your knowledge, amplified.</h1>
          <p>
            Everything your team needs to think, discover and get work done.
          </p>
        </div>

        <button
          type="button"
          className="primary-button"
          onClick={() => navigate('/assistant')}
        >
          <Plus size={16} />
          New conversation
        </button>
      </div>

      {dashboardError && (
        <div
          className="preview-banner dashboard-status-error"
          role="alert"
        >
          <div className="preview-icon-wrap">
            <Activity size={14} />
          </div>
          <span>
            <strong>Unable to load workspace metrics.</strong>{' '}
            Please check your connection and try again.
          </span>
        </div>
      )}

      {!workspacesLoading &&
        !workspacesError &&
        !hasWorkspace && (
          <div className="preview-banner" role="status">
            <div className="preview-icon-wrap">
              <Activity size={14} />
            </div>
            <span>
              <strong>No workspace available.</strong>{' '}
              Create or join a workspace to start using AURA.
            </span>
          </div>
        )}

      <section
        className="stats-grid"
        aria-label="Workspace statistics"
        aria-busy={dashboardLoading}
      >
        {statistics.map((stat) => {
          const Icon = stat.icon

          return (
            <article className="stat-card" key={stat.label}>
              <div className="stat-card-header">
                <span
                  className="stat-icon-wrapper"
                  style={{
                    color: stat.color,
                    background: stat.background,
                  }}
                >
                  <Icon size={18} />
                </span>

                <span className="stat-more-icon" aria-hidden="true">
                  Â·Â·Â·
                </span>
              </div>

              <div className="stat-card-body">
                <h3>{stat.value}</h3>
                <p className="stat-label">{stat.label}</p>
                <p className="stat-detail">{stat.detail}</p>
              </div>
            </article>
          )
        })}
      </section>

      <section className="content-grid">
        <div className="content-col-main">
          <article className="panel">
            <div className="panel-heading">
              <div>
                <h2>Meet your AI knowledge assistant</h2>
                <p>
                  Answers grounded in your own business knowledge.
                </p>
              </div>

              <div className="panel-heading-icon">
                <Sparkles size={18} />
              </div>
            </div>

            <div className="ai-feature">
              <div className="ai-feature-glow" />

              <div className="ai-feature-icon">
                <Sparkles size={22} />
              </div>

              <h3>Turn your documents into intelligence.</h3>

              <p>
                Ask questions about your uploaded documents,
                discover relevant information and receive answers
                with source references.
              </p>

              <button
                type="button"
                className="primary-button mt-4"
                onClick={() => navigate('/assistant')}
              >
                Open AI assistant <ArrowUpRight size={15} />
              </button>
            </div>
          </article>

          <article className="panel">
            <div className="panel-heading">
              <div>
                <h2>Recent activity</h2>
                <p>Your latest workspace updates.</p>
              </div>

              <Clock3
                size={17}
                className="panel-heading-icon-muted"
              />
            </div>

            <div className="activity-empty">
              <div className="activity-empty-icon">
                <Activity size={20} />
              </div>

              <strong>Your activity will appear here</strong>

              <p>
                Documents, conversations and project updates will
                be displayed as you start using AURA.
              </p>
            </div>
          </article>
        </div>

        <div className="content-col-side">
          <article className="panel">
            <div className="panel-heading">
              <div>
                <h2>Quick actions</h2>
                <p>Get started with your workspace.</p>
              </div>
            </div>

            <div className="quick-actions">
              <button
                type="button"
                className="quick-action"
                onClick={() => navigate('/documents')}
              >
                <span
                  className="quick-action-icon"
                  style={{
                    color: '#a78bfa',
                    background: 'rgba(134,103,245,0.13)',
                  }}
                >
                  <Upload size={17} />
                </span>

                <span className="quick-action-copy">
                  <strong>Upload documents</strong>
                  <span>Build your knowledge library</span>
                </span>

                <ArrowRight size={15} className="quick-action-arrow" />
              </button>

              <button
                type="button"
                className="quick-action"
                onClick={() => navigate('/assistant')}
              >
                <span
                  className="quick-action-icon"
                  style={{
                    color: '#67b8f8',
                    background: 'rgba(88,166,246,0.12)',
                  }}
                >
                  <MessageSquareText size={17} />
                </span>

                <span className="quick-action-copy">
                  <strong>Ask your AI</strong>
                  <span>Discover answers from your files</span>
                </span>

                <ArrowRight size={15} className="quick-action-arrow" />
              </button>

              <button
                type="button"
                className="quick-action"
                onClick={() => navigate('/projects')}
              >
                <span
                  className="quick-action-icon"
                  style={{
                    color: '#4bd5a0',
                    background: 'rgba(75,213,160,0.11)',
                  }}
                >
                  <FolderKanban size={17} />
                </span>

                <span className="quick-action-copy">
                  <strong>Create a project</strong>
                  <span>Organize your team's work</span>
                </span>

                <ArrowRight size={15} className="quick-action-arrow" />
              </button>
            </div>
          </article>

          <article className="panel">
            <div className="panel-heading">
              <div>
                <h2>Built for business</h2>
                <p>Knowledge and productivity in one place.</p>
              </div>
            </div>

            <div className="feature-list">
              <div className="feature-list-item">
                <ShieldCheck
                  size={18}
                  style={{ color: '#4bd5a0' }}
                />

                <div>
                  <strong>Workspace isolation</strong>
                  <p>Workspace-scoped access controls.</p>
                </div>
              </div>

              <div className="feature-list-item">
                <FileText
                  size={18}
                  style={{ color: '#67b8f8' }}
                />

                <div>
                  <strong>Document intelligence</strong>
                  <p>Search and retrieve relevant knowledge.</p>
                </div>
              </div>

              <div className="feature-list-item">
                <CircleHelp
                  size={18}
                  style={{ color: '#b49aff' }}
                />

                <div>
                  <strong>Grounded AI answers</strong>
                  <p>Answers supported by document sources.</p>
                </div>
              </div>
            </div>
          </article>
        </div>
      </section>
    </>
  )
}

