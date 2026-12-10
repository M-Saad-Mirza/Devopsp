import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, patch, post } from '../api';
import { useAuth, useWorkspace } from '../context';
import { dateTime, humanize, roleName, useResource } from '../hooks';
import type { Activity, Health, Notification, Role, User } from '../types';
import { ActivityList } from '../components/DataViews';
import { Icon } from '../components/Icon';
import {
  Badge,
  Button,
  EmptyState,
  ErrorBanner,
  Field,
  Loading,
  Modal,
  Notice,
  PageHeader,
  SearchInput,
  useAction,
  useToast,
} from '../components/UI';
export function ActivityPage() {
  const { projects } = useWorkspace();
  const [projectId, setProjectId] = useState(''),
    [search, setSearch] = useState('');
  const resource = useResource(
    () => api<Activity[]>(`/activity?limit=100${projectId ? `&project_id=${projectId}` : ''}`),
    [projectId],
  );
  const items = (resource.data || []).filter((a) =>
    `${a.action} ${a.actor_name} ${a.details}`.toLowerCase().includes(search.toLowerCase()),
  );
  return (
    <>
      <PageHeader
        eyebrow="A CLEAR RECORD OF CHANGE"
        title="Activity"
        description="See who changed what, when it happened, and why it matters."
      />
      <div className="toolbar">
        <SearchInput value={search} onChange={setSearch} placeholder="Search recent activity…" />
        <select
          className="compact-select"
          aria-label="Filter activity by project"
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
        >
          <option value="">All accessible projects</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <Button variant="secondary" icon="refresh" onClick={() => void resource.refresh()}>
          Refresh
        </Button>
      </div>
      <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
      <section className="card">
        {resource.loading ? (
          <Loading />
        ) : items.length ? (
          <ActivityList items={items} />
        ) : (
          <EmptyState
            icon="activity"
            title="No activity to show"
            description="Try another filter. Uploads, reviews, and project changes will appear here."
          />
        )}
      </section>
      <p className="page-footnote">Showing up to 100 recent events within your access.</p>
    </>
  );
}
export function Notifications() {
  const { selectProject } = useWorkspace();
  const resource = useResource(() => api<Notification[]>('/notifications'), []);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const action = useAction(),
    toast = useToast(),
    navigate = useNavigate();
  const unread = (resource.data || []).filter((n) => !n.is_read).length;
  const items = (resource.data || []).filter((n) => !unreadOnly || !n.is_read);
  return (
    <>
      <PageHeader
        eyebrow="STAY IN THE LOOP"
        title="Notifications"
        description="Your requests, reviews, and project updates in one place."
        actions={
          <Button
            variant="secondary"
            icon="check"
            disabled={!unread}
            busy={action.busy}
            onClick={() =>
              void action.run(async () => {
                await post('/notifications/read-all');
                await resource.refresh();
                toast('All notifications marked as read.');
              })
            }
          >
            Mark all as read
          </Button>
        }
      />
      <div className="toolbar">
        <div className="filter-tabs">
          <button className={!unreadOnly ? 'active' : ''} onClick={() => setUnreadOnly(false)}>
            All updates
          </button>
          <button className={unreadOnly ? 'active' : ''} onClick={() => setUnreadOnly(true)}>
            Unread <span className="tab-count">{unread}</span>
          </button>
        </div>
      </div>
      <ErrorBanner message={resource.error || action.error} retry={() => void resource.refresh()} />
      <section className="card">
        {resource.loading ? (
          <Loading />
        ) : items.length ? (
          <div className="notifications-list">
            {items.map((n) => (
              <article className={`notification-row ${!n.is_read ? 'unread' : ''}`} key={n.id}>
                <span className="notification-icon">
                  <Icon name={n.request_id ? 'approval' : 'bell'} size={20} />
                </span>
                <div>
                  <strong>
                    {n.title}
                    {!n.is_read && <span className="unread-dot" />}
                  </strong>
                  <p>{n.message}</p>
                  <small>{dateTime(n.created_at)}</small>
                </div>
                <div className="notification-actions">
                  {n.request_id && (
                    <Button
                      variant="ghost"
                      onClick={() =>
                        void action.run(async () => {
                          if (!n.is_read) await post(`/notifications/${n.id}/read`);
                          if (n.project_id) selectProject(n.project_id);
                          navigate(`/requests?request=${n.request_id}`);
                        })
                      }
                    >
                      View request
                    </Button>
                  )}
                  {!n.is_read && (
                    <Button
                      variant="secondary"
                      disabled={action.busy}
                      onClick={() =>
                        void action.run(async () => {
                          await post(`/notifications/${n.id}/read`);
                          await resource.refresh();
                        })
                      }
                    >
                      Mark read
                    </Button>
                  )}
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="bell"
            title={unreadOnly ? 'You are all caught up' : 'No notifications yet'}
            description="Important changes to your requests and project work will appear here."
          />
        )}
      </section>
    </>
  );
}
export function Users() {
  const { user } = useAuth();
  const resource = useResource(
    () => (user?.role === 'admin' ? api<User[]>('/users') : Promise.resolve<User[]>([])),
    [user?.role],
  );
  const [search, setSearch] = useState(''),
    [editing, setEditing] = useState<User | 'new' | null>(null);
  if (user?.role !== 'admin')
    return (
      <div className="card">
        <EmptyState
          icon="shield"
          title="Administrator access required"
          description="Your administrator manages accounts and roles for this workspace."
        />
      </div>
    );
  const users = (resource.data || []).filter((u) =>
    `${u.full_name} ${u.username} ${u.role}`.toLowerCase().includes(search.toLowerCase()),
  );
  return (
    <>
      <PageHeader
        eyebrow="THE PEOPLE BEHIND THE PROJECT"
        title="Team management"
        description="Create accounts, assign roles, and manage access to your company workspace."
        actions={
          <Button icon="plus" onClick={() => setEditing('new')}>
            Add team member
          </Button>
        }
      />
      <div className="toolbar">
        <SearchInput value={search} onChange={setSearch} placeholder="Find a team member…" />
        <span className="count-label">{resource.data?.length || 0} accounts</span>
      </div>
      <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
      <section className="card">
        {resource.loading ? (
          <Loading />
        ) : users.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Team member</th>
                  <th>Username</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <div className="table-title">
                        <span className="avatar">{u.full_name.charAt(0)}</span>
                        <strong>
                          {u.full_name}
                          {u.id === user.id && <span className="you-label">you</span>}
                        </strong>
                      </div>
                    </td>
                    <td className="text-muted">{u.username}</td>
                    <td>
                      <Badge value={u.role} label={roleName(u.role)} />
                    </td>
                    <td>
                      <Badge value={u.is_active ? 'active' : 'inactive'} />
                    </td>
                    <td>
                      <Button variant="ghost" icon="edit" onClick={() => setEditing(u)}>
                        Manage
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon="users"
            title="No matching team members"
            description="Try another name, username, or role."
          />
        )}
      </section>
      {editing && (
        <UserEditor
          editedUser={editing === 'new' ? null : editing}
          selfId={user.id}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            void resource.refresh();
          }}
        />
      )}
    </>
  );
}
function UserEditor({
  editedUser: u,
  selfId,
  onClose,
  onSaved,
}: {
  editedUser: User | null;
  selfId: number;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [name, setName] = useState(u?.full_name || ''),
    [username, setUsername] = useState(u?.username || ''),
    [role, setRole] = useState<Role>(u?.role || 'employee'),
    [password, setPassword] = useState(''),
    [active, setActive] = useState(u?.is_active ?? true);
  const action = useAction(),
    toast = useToast();
  return (
    <Modal
      title={u ? 'Manage team member' : 'Add a team member'}
      onClose={() => {
        if (!action.busy) onClose();
      }}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void action.run(async () => {
            if (u)
              await patch(`/users/${u.id}`, {
                full_name: name,
                role,
                is_active: active,
                ...(password ? { password } : {}),
              });
            else await post('/users', { username, full_name: name, password, role });
            toast(
              u
                ? 'Team member updated.'
                : 'Account created. Assign the team member to a project next.',
            );
            onSaved();
          });
        }}
      >
        <Field label="Full name">
          <input
            required
            maxLength={100}
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoComplete="off"
          />
        </Field>
        <Field label="Username">
          <input
            required
            minLength={3}
            maxLength={50}
            pattern="[A-Za-z0-9_.@-]+"
            disabled={!!u}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="off"
            placeholder="e.g. sana.khan"
          />
        </Field>
        <Field label="Role">
          <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
            <option value="employee">Employee</option>
            <option value="pm">Project manager</option>
            <option value="admin">Administrator</option>
          </select>
        </Field>
        <div className="role-explainer">
          {role === 'employee'
            ? 'Uploads new documents and requests approval for changes to their own files.'
            : role === 'pm'
              ? 'Manages assigned projects, reviews requests and meetings, and prepares handovers.'
              : 'Manages company accounts and projects, with visibility of workspace activity.'}
        </div>
        <Field
          label={u ? 'New password (optional)' : 'Initial password'}
          hint={
            u
              ? 'Leave blank to keep the current password. Resetting it signs out existing sessions.'
              : 'Use at least 10 characters. Share the credentials with the account owner securely.'
          }
        >
          <input
            required={!u}
            minLength={10}
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="new-password"
          />
        </Field>
        {u && (
          <label className="checkbox-field">
            <input
              type="checkbox"
              checked={active}
              disabled={u.id === selfId}
              onChange={(e) => setActive(e.target.checked)}
            />
            <span>
              Account is active
              <small>Inactive accounts cannot sign in or access project data.</small>
            </span>
          </label>
        )}
        <ErrorBanner message={action.error} />
        <div className="modal-actions">
          <Button variant="secondary" disabled={action.busy} onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" busy={action.busy}>
            {u ? 'Save changes' : 'Create account'}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
export function Settings() {
  const { user, logout } = useAuth();
  const health = useResource(() => api<Health>('/health'), []);
  const [current, setCurrent] = useState(''),
    [password, setPassword] = useState(''),
    [repeat, setRepeat] = useState('');
  const action = useAction(),
    toast = useToast();
  return (
    <>
      <PageHeader
        eyebrow="YOUR ACCOUNT & WORKSPACE"
        title="Settings"
        description="Keep your account secure and check the local services behind your workspace."
      />
      <div className="settings-grid">
        <section className="card">
          <div className="card-heading">
            <div>
              <h2>Your profile</h2>
              <p>Account details managed by your administrator</p>
            </div>
            <Icon name="users" />
          </div>
          <div className="profile-content">
            <span className="avatar avatar-large">
              {user?.full_name
                .split(' ')
                .map((s) => s[0])
                .slice(0, 2)
                .join('')}
            </span>
            <h3>{user?.full_name}</h3>
            <p>@{user?.username}</p>
            <Badge value={user?.role || 'employee'} label={roleName(user?.role || 'employee')} />
            <dl className="profile-details">
              <div>
                <dt>Company</dt>
                <dd>{user?.company_name || 'Your company workspace'}</dd>
              </div>
              <div>
                <dt>Account status</dt>
                <dd>
                  <span className="status-dot" />
                  Active
                </dd>
              </div>
            </dl>
          </div>
        </section>
        <section className="card">
          <div className="card-heading">
            <div>
              <h2>Change your password</h2>
              <p>You will sign in again after saving your new password.</p>
            </div>
            <Icon name="lock" />
          </div>
          <form
            className="card-form"
            onSubmit={(e) => {
              e.preventDefault();
              if (password !== repeat) {
                action.setError('The new passwords do not match.');
                return;
              }
              void action.run(async () => {
                await post('/auth/password', { current_password: current, new_password: password });
                toast('Password changed. Sign in with your new password.');
                logout();
              });
            }}
          >
            <Field label="Current password">
              <input
                required
                type="password"
                autoComplete="current-password"
                value={current}
                onChange={(e) => setCurrent(e.target.value)}
              />
            </Field>
            <div className="two-fields">
              <Field label="New password" hint="At least 10 characters.">
                <input
                  required
                  minLength={10}
                  type="password"
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </Field>
              <Field label="Confirm new password">
                <input
                  required
                  minLength={10}
                  type="password"
                  autoComplete="new-password"
                  value={repeat}
                  onChange={(e) => setRepeat(e.target.value)}
                />
              </Field>
            </div>
            <ErrorBanner message={action.error} />
            <div className="form-footer">
              <Button type="submit" busy={action.busy}>
                Update password
              </Button>
            </div>
          </form>
        </section>
      </div>
      <section className="card service-card">
        <div className="card-heading">
          <div>
            <h2>Local services</h2>
            <p>
              The workspace works independently of AI. AI features need the local models and their
              dependencies.
            </p>
          </div>
          <Button
            variant="secondary"
            icon="refresh"
            busy={health.loading}
            onClick={() => void health.refresh()}
          >
            Check services
          </Button>
        </div>
        <ErrorBanner message={health.error} retry={() => void health.refresh()} />
        {health.loading && !health.data ? (
          <Loading label="Checking local services…" />
        ) : (
          health.data && (
            <>
              <div className="service-grid">
                <ServiceStatus label="Backend" value={health.data.status} icon="shield" />
                <ServiceStatus label="Database" value={health.data.database} icon="folder" />
                {Object.entries(health.data.ai || {}).map(([key, value]) => (
                  <ServiceStatus
                    key={key}
                    label={humanize(key)}
                    value={value}
                    icon={key.includes('whisper') ? 'mic' : 'spark'}
                  />
                ))}
              </div>
              <div className="service-footer">
                <span>Application version {health.data.version || '1.0.0'}</span>
                <span>See the project README for setup and model installation.</span>
              </div>
            </>
          )
        )}
      </section>
      <Notice>
        Uploaded documents, recordings, and project data are stored by your local backend. Back up
        the database and the backend data directory together.
      </Notice>
    </>
  );
}
function ServiceStatus({ label, value, icon }: { label: string; value: unknown; icon: string }) {
  const record = value && typeof value === 'object' ? (value as Record<string, unknown>) : null;
  const state = record ? (record.status ?? record.available ?? record.installed ?? '') : value;
  const raw =
    typeof state === 'boolean'
      ? state
        ? 'Available'
        : 'Not available'
      : String(state ?? 'Unknown');
  const detail = record
    ? Object.entries(record)
        .filter(([k]) => !['status', 'available', 'installed'].includes(k))
        .map(([k, v]) => `${humanize(k)}: ${typeof v === 'object' ? JSON.stringify(v) : String(v)}`)
        .join(' · ')
    : '';
  const ok =
    state === true ||
    ['ok', 'ready', 'healthy', 'available', 'online', 'connected', 'installed', 'loaded'].includes(
      raw.toLowerCase(),
    );
  return (
    <div className="service-item">
      <span className={`service-symbol ${ok ? 'service-ok' : ''}`}>
        <Icon name={icon} size={19} />
      </span>
      <div>
        <strong>{label}</strong>
        <span>{humanize(raw)}</span>
        {detail && <small>{detail}</small>}
      </div>
    </div>
  );
}
