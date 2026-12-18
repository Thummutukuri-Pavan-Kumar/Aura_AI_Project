
import { useState, useRef, useEffect } from 'react'
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Bell,
  CheckSquare,
  ChevronDown,
  CircleHelp,
  Clock3,
  FileText,
  Files,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  MoreHorizontal,
  Plus,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Upload,
  X,
  Zap,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { useAuth } from '../features/auth/auth-context-state'
import { useWorkspaces } from '../features/workspaces/workspace-hooks'
import { useWorkspaceDashboard } from '../features/dashboard/dashboard-hooks'

const navigation = [
  { label: 'Overview', icon: LayoutDashboard },
  { label: 'AI Assistant', icon: MessageSquareText },
  { label: 'Documents', icon: Files },
  { label: 'Projects', icon: FolderKanban },
  { label: 'Tasks', icon: CheckSquare },
]

function DashboardPage() {
  const [activePage, setActivePage] = useState('Overview')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [accountMenuOpen, setAccountMenuOpen] = useState(false)
  const [workspaceMenuOpen, setWorkspaceMenuOpen] = useState(false)
  const [selectedWorkspaceId, setSelectedWorkspaceId] = useState('')

  const accountMenuRef = useRef<HTMLDivElement>(null)
  const workspaceMenuRef = useRef<HTMLDivElement>(null)

  const { user, logout } = useAuth()
  const navigateToRoute = useNavigate()

  // Load the workspaces available to the authenticated user.
  const workspacesQuery = useWorkspaces({
    limit: 100,
    offset: 0,
  })

  const workspaces = workspacesQuery.data?.items ?? []

  // Use the selected workspace if it still exists.
  // Otherwise, automatically select the first available workspace.
  const selectedWorkspace =
    workspaces.find(
      (workspace) => workspace.id === selectedWorkspaceId,
    ) ?? workspaces[0]

  const activeWorkspaceId = selectedWorkspace?.id ?? ''

  // Fetch dashboard metrics for the active workspace.
  const dashboard = useWorkspaceDashboard(activeWorkspaceId)

  const dashboardLoading =
    workspacesQuery.isLoading ||
    (Boolean(activeWorkspaceId) && dashboard.isLoading)

  const dashboardError =
    workspacesQuery.isError ||
    (Boolean(activeWorkspaceId) && dashboard.isError)

  const hasWorkspace = Boolean(selectedWorkspace)

  const navigate = (page: string) => {
    setActivePage(page)
    setSidebarOpen(false)
    setWorkspaceMenuOpen(false)
  }

  const handleLogout = () => {
    setAccountMenuOpen(false)
    logout()
    navigateToRoute('/login', { replace: true })
  }

  const handleWorkspaceSelect = (workspaceId: string) => {
    setSelectedWorkspaceId(workspaceId)
    setWorkspaceMenuOpen(false)
  }

  // Close menus when the user clicks outside them.
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      const target = event.target as Node

      if (
        accountMenuRef.current &&
        !accountMenuRef.current.contains(target)
      ) {
        setAccountMenuOpen(false)
      }

      if (
        workspaceMenuRef.current &&
        !workspaceMenuRef.current.contains(target)
      ) {
        setWorkspaceMenuOpen(false)
      }
    }

    document.addEventListener('mousedown', handleClickOutside)

    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
    }
  }, [])

  // Dashboard metric cards.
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
    <div className="app-shell">
      {/* Background ambient glow */}
      <div className="ambient-glow ambient-glow-top" />
      <div className="ambient-glow ambient-glow-bottom" />

      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="brand">
          <div className="brand-mark">
            <Sparkles size={20} className="brand-icon" />
          </div>

          <div className="brand-text">
            <div className="brand-name">AURA AI</div>
            <div className="brand-subtitle">
              INTELLIGENCE PLATFORM
            </div>
          </div>
        </div>

        {/* Workspace switcher */}
        <div className="workspace-switcher-container" ref={workspaceMenuRef}>
          <button
            className="workspace-switcher"
            type="button"
            onClick={() => setWorkspaceMenuOpen((previous) => !previous)}
            aria-expanded={workspaceMenuOpen}
            aria-haspopup="menu"
            disabled={workspacesQuery.isLoading || workspaces.length === 0}
          >
            <div className="workspace-avatar">
              <Zap size={16} />
            </div>

            <div className="workspace-details">
              <strong>
                {selectedWorkspace?.name ?? 'No workspace'}
              </strong>
              <span>
                {selectedWorkspace ? 'Active workspace' : 'Workspace unavailable'}
              </span>
            </div>

            <ChevronDown
              size={15}
              className={`workspace-chevron ${workspaceMenuOpen ? 'rotated' : ''}`}
            />
          </button>

          {workspaceMenuOpen && (
            <div className="workspace-dropdown" role="menu">
              <div className="workspace-dropdown-heading">
                <strong>Your workspaces</strong>
                <span>{workspaces.length} available</span>
              </div>

              {workspaces.map((workspace) => {
                const isSelected = workspace.id === activeWorkspaceId

                return (
                  <button
                    key={workspace.id}
                    type="button"
                    role="menuitem"
                    className={`workspace-dropdown-item ${
                      isSelected ? 'selected' : ''
                    }`}
                    onClick={() => handleWorkspaceSelect(workspace.id)}
                  >
                    <span className="workspace-dropdown-avatar">
                      <Zap size={14} />
                    </span>

                    <span className="workspace-dropdown-name">
                      {workspace.name}
                    </span>

                    {isSelected && (
                      <span className="workspace-selected-indicator">
                        Active
                      </span>
                    )}
                  </button>
                )
              })}
            </div>
          )}
        </div>

        <div className="nav-section">
          <p className="nav-label">WORKSPACE</p>

          <nav className="nav-list" aria-label="Main navigation">
            {navigation.map(({ label, icon: Icon }) => (
              <button
                key={label}
                type="button"
                className={`nav-item ${
                  activePage === label ? 'active' : ''
                }`}
                onClick={() => navigate(label)}
                aria-current={
                  activePage === label ? 'page' : undefined
                }
              >
                <Icon
                  size={18}
                  strokeWidth={1.8}
                  className="nav-icon"
                />

                <span>{label}</span>

                {activePage === label && (
                  <div className="nav-active-indicator" />
                )}
              </button>
            ))}
          </nav>
        </div>

        <div className="nav-section mt-auto">
          <p className="nav-label">PREFERENCES</p>

          <nav className="nav-list" aria-label="Preferences">
            <button
              type="button"
              className={`nav-item ${
                activePage === 'Settings' ? 'active' : ''
              }`}
              onClick={() => navigate('Settings')}
            >
              <Settings
                size={18}
                strokeWidth={1.8}
                className="nav-icon"
              />
              <span>Settings</span>
            </button>
          </nav>
        </div>

        <div className="sidebar-bottom">
          <div className="sidebar-help">
            <ShieldCheck size={18} className="help-icon" />

            <strong>Your knowledge stays yours.</strong>

            <p>
              A secure workspace designed to keep your business
              information private.
            </p>

            <button
              type="button"
              className="help-link"
              onClick={() => navigate('Settings')}
            >
              Explore settings <ArrowRight size={13} />
            </button>
          </div>

          {/* Account profile and logout */}
          <div className="profile" ref={accountMenuRef}>
            <div className="profile-avatar">
              {user?.email?.slice(0, 2).toUpperCase() ?? 'AU'}
            </div>

            <div className="profile-info">
              <strong title={user?.email ?? 'Account'}>
                {user?.email ?? 'Account'}
              </strong>
              <span>Account profile</span>
            </div>

            <button
              type="button"
              className={`profile-menu-trigger ${
                accountMenuOpen ? 'active' : ''
              }`}
              aria-label="Open account menu"
              aria-expanded={accountMenuOpen}
              onClick={() =>
                setAccountMenuOpen((previous) => !previous)
              }
            >
              <MoreHorizontal size={19} />
            </button>

            {accountMenuOpen && (
              <div className="account-menu">
                <div className="account-menu-heading">
                  <strong>Signed in as</strong>
                  <span>{user?.email || 'Unknown user'}</span>
                </div>

                <button
                  type="button"
                  className="account-menu-item"
                  onClick={handleLogout}
                >
                  <LogOut size={16} />
                  <span>Sign out</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="icon-button mobile-menu"
              aria-label={
                sidebarOpen ? 'Close navigation' : 'Open navigation'
              }
              onClick={() => setSidebarOpen((previous) => !previous)}
            >
              {sidebarOpen ? <X size={18} /> : <Menu size={18} />}
            </button>

            <div className="breadcrumb">
              <span>Workspace</span>
              <span className="breadcrumb-separator">/</span>
              <strong>{activePage}</strong>
            </div>
          </div>

          <div className="topbar-actions">
            <button
              type="button"
              className="icon-button"
              aria-label="Search"
              onClick={() => navigate('AI Assistant')}
            >
              <Search size={17} />
            </button>

            <button
              type="button"
              className="icon-button"
              aria-label="Notifications"
            >
              <Bell size={17} />
            </button>

            <div className="profile-avatar topbar-avatar" title="Account">
              {user?.email?.slice(0, 2).toUpperCase() ?? 'AU'}
            </div>
          </div>
        </header>

        <div className="main-content">
          <div className="eyebrow">
            <Sparkles size={13} className="eyebrow-icon" />
            <span>YOUR INTELLIGENT WORKSPACE</span>
          </div>

          <div className="page-heading">
            <div>
              <h1>
                {activePage === 'Overview'
                  ? 'Your knowledge, amplified.'
                  : activePage}
              </h1>

              <p>
                {activePage === 'Overview'
                  ? 'Everything your team needs to think, discover and get work done.'
                  : `Explore your ${activePage.toLowerCase()} workspace.`}
              </p>
            </div>

            <button
              type="button"
              className="primary-button"
              onClick={() =>
                navigate(
                  activePage === 'Documents'
                    ? 'Documents'
                    : 'AI Assistant',
                )
              }
            >
              <Plus size={16} />
              {activePage === 'Documents'
                ? 'Add document'
                : 'New conversation'}
            </button>
          </div>

          {/* Workspace and API status */}
          {dashboardError && (
            <div className="preview-banner dashboard-status-error" role="alert">
              <div className="preview-icon-wrap">
                <Activity size={14} />
              </div>
              <span>
                <strong>Unable to load workspace metrics.</strong>{' '}
                Please check your connection and try again.
              </span>
            </div>
          )}

          {!workspacesQuery.isLoading &&
            !workspacesQuery.isError &&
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

                    <MoreHorizontal
                      size={16}
                      className="stat-more-icon"
                    />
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
                    onClick={() => navigate('AI Assistant')}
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
                    onClick={() => navigate('Documents')}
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

                    <ArrowRight
                      size={15}
                      className="quick-action-arrow"
                    />
                  </button>

                  <button
                    type="button"
                    className="quick-action"
                    onClick={() => navigate('AI Assistant')}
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

                    <ArrowRight
                      size={15}
                      className="quick-action-arrow"
                    />
                  </button>

                  <button
                    type="button"
                    className="quick-action"
                    onClick={() => navigate('Projects')}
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

                    <ArrowRight
                      size={15}
                      className="quick-action-arrow"
                    />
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
        </div>
      </main>
    </div>
  )
}

export default DashboardPage

