import { useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAuth, useWorkspace } from '../context';
import { roleName } from '../hooks';
import { Icon } from './Icon';
import { IconButton, ErrorBanner } from './UI';
const nav = [
  { to: '/', icon: 'dashboard', label: 'Overview' },
  { to: '/projects', icon: 'folder', label: 'Projects' },
  { to: '/documents', icon: 'file', label: 'Documents' },
  { to: '/chat', icon: 'chat', label: 'Ask Handover' },
  { to: '/meetings', icon: 'mic', label: 'Meetings' },
  { to: '/requests', icon: 'approval', label: 'Approvals' },
  { to: '/summaries', icon: 'summary', label: 'Handovers' },
  { to: '/activity', icon: 'activity', label: 'Activity' },
];
export default function Layout() {
  const { user, logout } = useAuth();
  const { projects, project, selectProject, error, refreshProjects } = useWorkspace();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const current =
    nav.find((n) => n.to === location.pathname)?.label ||
    { '/users': 'Team management', '/notifications': 'Notifications', '/settings': 'Settings' }[
      location.pathname
    ] ||
    'Workspace';
  return (
    <div className="app-shell">
      {open && (
        <button
          className="sidebar-scrim"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
        <NavLink to="/" className="brand" onClick={() => setOpen(false)}>
          <span className="brand-mark">
            H
            <span>
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 13 13 3M5 3h8v8" />
              </svg>
            </span>
          </span>
          <strong>
            handover<span>ai</span>
          </strong>
        </NavLink>
        <div className="workspace-label">WORKSPACE</div>
        <nav aria-label="Main navigation">
          {nav.map((n) => (
            <NavLink
              key={n.to}
              end={n.to === '/'}
              to={n.to}
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
              onClick={() => setOpen(false)}
            >
              <Icon name={n.icon} size={19} />
              <span>
                {n.to === '/requests' && user?.role === 'employee' ? 'My requests' : n.label}
              </span>
              {n.to === '/chat' && <span className="nav-new">AI</span>}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-divider" />
          {user?.role === 'admin' && (
            <NavLink
              to="/users"
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
              onClick={() => setOpen(false)}
            >
              <Icon name="users" size={19} />
              <span>Team management</span>
            </NavLink>
          )}
          <NavLink
            to="/settings"
            className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
            onClick={() => setOpen(false)}
          >
            <Icon name="settings" size={19} />
            <span>Settings</span>
          </NavLink>
          <div className="local-note">
            <span className="status-dot" />
            <div>
              <strong>Local workspace</strong>
              <small>Knowledge stays with your team</small>
            </div>
          </div>
          <div className="sidebar-account">
            <span className="avatar">
              {user?.full_name
                .split(' ')
                .map((s) => s[0])
                .slice(0, 2)
                .join('')
                .toUpperCase()}
            </span>
            <div>
              <strong>{user?.full_name}</strong>
              <small>{roleName(user?.role || '')}</small>
            </div>
            <IconButton icon="logout" label="Sign out" onClick={logout} />
          </div>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="topbar">
          <div className="topbar-left">
            <IconButton
              className="mobile-menu"
              icon="menu"
              label="Open navigation"
              onClick={() => setOpen(true)}
            />
            <span className="breadcrumb">Workspace</span>
            <Icon name="chevron" size={13} />
            <strong>{current}</strong>
          </div>
          <div className="topbar-right">
            <div className="project-select">
              <Icon name="folder" size={16} />
              <select
                aria-label="Active project"
                value={project?.id || ''}
                onChange={(e) => selectProject(Number(e.target.value))}
              >
                {!projects.length && <option value="">No projects assigned</option>}
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                    {p.status === 'archived' ? ' (archived)' : ''}
                  </option>
                ))}
              </select>
            </div>
            <NavLink
              to="/notifications"
              className="icon-button"
              aria-label="Notifications"
              title="Notifications"
            >
              <Icon name="bell" size={20} />
            </NavLink>
            <span className="topbar-divider" />
            <span className="avatar avatar-small">{user?.full_name.slice(0, 1).toUpperCase()}</span>
          </div>
        </header>
        <main className="page-content" id="main-content">
          <ErrorBanner message={error} retry={() => void refreshProjects()} />
          <Outlet />
        </main>
        <footer className="app-footer">
          <span>{user?.company_name || 'Handover AI workspace'}</span>
          <span>Clarity for the next person.</span>
        </footer>
      </div>
    </div>
  );
}
