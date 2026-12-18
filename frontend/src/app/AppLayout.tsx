
import { useEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  Bell,
  CheckSquare,
  ChevronDown,
  Files,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  MoreHorizontal,
  Settings,
  ShieldCheck,
  Sparkles,
  X,
  Zap,
} from 'lucide-react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'

import { useAuth } from '../features/auth/auth-context-state'
import { useActiveWorkspace } from '../features/workspaces/workspace-context-state'

const navigation = [
  { label: 'Overview', path: '/', icon: LayoutDashboard },
  { label: 'AI Assistant', path: '/assistant', icon: MessageSquareText },
  { label: 'Documents', path: '/documents', icon: Files },
  { label: 'Projects', path: '/projects', icon: FolderKanban },
  { label: 'Tasks', path: '/tasks', icon: CheckSquare },
]

function getPageTitle(pathname: string): string {
  if (pathname.startsWith('/projects/')) return 'Project details'

  return navigation.find((item) => item.path === pathname)?.label
    ?? (pathname === '/settings' ? 'Settings' : 'Workspace')
}

export default function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [accountMenuOpen, setAccountMenuOpen] = useState(false)
  const [workspaceMenuOpen, setWorkspaceMenuOpen] = useState(false)

  const accountMenuRef = useRef<HTMLDivElement>(null)
  const workspaceMenuRef = useRef<HTMLDivElement>(null)

  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const {
    workspaces,
    selectedWorkspace,
    activeWorkspaceId,
    isLoading: workspacesLoading,
    isError: workspacesError,
    selectWorkspace,
  } = useActiveWorkspace()

  const activePage = getPageTitle(location.pathname)

  const closeMobileSidebar = () => {
    setSidebarOpen(false)
    setWorkspaceMenuOpen(false)
  }

  const handleLogout = () => {
    setAccountMenuOpen(false)
    logout()
    navigate('/login', { replace: true })
  }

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

  return (
    <div className="app-shell">
      <div className="ambient-glow ambient-glow-top" />
      <div className="ambient-glow ambient-glow-bottom" />

      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="brand">
          <div className="brand-mark">
            <Sparkles size={20} className="brand-icon" />
          </div>

          <div className="brand-text">
            <div className="brand-name">AURA AI</div>
            <div className="brand-subtitle">INTELLIGENCE PLATFORM</div>
          </div>
        </div>

        <div className="workspace-switcher-container" ref={workspaceMenuRef}>
          <button
            className="workspace-switcher"
            type="button"
            onClick={() => setWorkspaceMenuOpen((previous) => !previous)}
            aria-expanded={workspaceMenuOpen}
            aria-haspopup="menu"
            disabled={workspacesLoading || workspaces.length === 0}
          >
            <div className="workspace-avatar">
              <Zap size={16} />
            </div>

            <div className="workspace-details">
              <strong>{selectedWorkspace?.name ?? 'No workspace'}</strong>
              <span>
                {workspacesLoading
                  ? 'Loading workspaces...'
                  : selectedWorkspace
                    ? 'Active workspace'
                    : 'Workspace unavailable'}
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
                    className={`workspace-dropdown-item ${isSelected ? 'selected' : ''}`}
                    onClick={() => {
                      selectWorkspace(workspace.id)
                      setWorkspaceMenuOpen(false)
                      setSidebarOpen(false)
                    }}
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

        {workspacesError && (
          <p className="workspace-error-message" role="alert">
            Unable to load your workspaces.
          </p>
        )}

        <div className="nav-section">
          <p className="nav-label">WORKSPACE</p>

          <nav className="nav-list" aria-label="Main navigation">
            {navigation.map(({ label, path, icon: Icon }) => (
              <NavLink
                key={path}
                to={path}
                end={path === '/'}
                className={({ isActive }) =>
                  `nav-item ${isActive ? 'active' : ''}`
                }
                onClick={closeMobileSidebar}
              >
                <Icon size={18} strokeWidth={1.8} className="nav-icon" />
                <span>{label}</span>
                {location.pathname === path && (
                  <div className="nav-active-indicator" />
                )}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="nav-section mt-auto">
          <p className="nav-label">PREFERENCES</p>

          <nav className="nav-list" aria-label="Preferences">
            <NavLink
              to="/settings"
              className={({ isActive }) =>
                `nav-item ${isActive ? 'active' : ''}`
              }
              onClick={closeMobileSidebar}
            >
              <Settings size={18} strokeWidth={1.8} className="nav-icon" />
              <span>Settings</span>
            </NavLink>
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

            <NavLink
              to="/settings"
              className="help-link"
              onClick={closeMobileSidebar}
            >
              Explore settings <ArrowRight size={13} />
            </NavLink>
          </div>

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
              className={`profile-menu-trigger ${accountMenuOpen ? 'active' : ''}`}
              aria-label="Open account menu"
              aria-expanded={accountMenuOpen}
              onClick={() => setAccountMenuOpen((previous) => !previous)}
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
              aria-label={sidebarOpen ? 'Close navigation' : 'Open navigation'}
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
              aria-label="Open AI assistant"
              onClick={() => navigate('/assistant')}
            >
              <MessageSquareText size={17} />
            </button>

            <button
              type="button"
              className="icon-button"
              aria-label="Notifications"
              title="Notifications will be available in a future update"
              disabled
            >
              <Bell size={17} />
            </button>

            <div className="profile-avatar topbar-avatar" title="Account">
              {user?.email?.slice(0, 2).toUpperCase() ?? 'AU'}
            </div>
          </div>
        </header>

        <div className="main-content">
          <Outlet />
        </div>
      </main>
    </div>
  )
}


