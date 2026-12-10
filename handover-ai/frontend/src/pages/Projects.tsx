import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, patch, post, remove } from '../api';
import { useAuth, useWorkspace } from '../context';
import { roleName, shortDate, useResource } from '../hooks';
import type { Project, User } from '../types';
import { Icon } from '../components/Icon';
import {
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  Field,
  IconButton,
  Loading,
  Modal,
  PageHeader,
  SearchInput,
  useAction,
  useToast,
} from '../components/UI';
export default function Projects() {
  const { user } = useAuth();
  const { projects, loading, error, refreshProjects, selectProject } = useWorkspace();
  const [search, setSearch] = useState(''),
    [editing, setEditing] = useState<Project | 'new' | null>(null),
    [members, setMembers] = useState<Project | null>(null);
  const navigate = useNavigate();
  const visible = projects.filter((p) =>
    `${p.name} ${p.code}`.toLowerCase().includes(search.toLowerCase()),
  );
  return (
    <>
      <PageHeader
        eyebrow="PEOPLE, CONTEXT, PROGRESS"
        title="Projects"
        description="Give every project a shared home for knowledge and decisions."
        actions={
          user?.role !== 'employee' && (
            <Button icon="plus" onClick={() => setEditing('new')}>
              New project
            </Button>
          )
        }
      />
      <div className="toolbar">
        <SearchInput value={search} onChange={setSearch} placeholder="Search projects…" />
        <span className="count-label">
          {projects.length} {projects.length === 1 ? 'project' : 'projects'}
        </span>
      </div>
      <ErrorBanner message={error} retry={() => void refreshProjects()} />
      {loading && !projects.length ? (
        <Loading />
      ) : visible.length ? (
        <div className="project-grid">
          {visible.map((p) => (
            <article className="card project-card" key={p.id}>
              <div className="project-card-top">
                <span className="project-monogram">{p.name.slice(0, 2).toUpperCase()}</span>
                <Badge value={p.status} />
              </div>
              <span className="project-code">{p.code}</span>
              <h2>{p.name}</h2>
              <p>{p.description || 'A shared workspace for project knowledge and handovers.'}</p>
              <div className="project-numbers">
                <span>
                  <Icon name="users" size={16} />
                  {p.member_count} members
                </span>
                <span>
                  <Icon name="file" size={16} />
                  {p.document_count} documents
                </span>
              </div>
              <div className="project-card-footer">
                <small>Created {shortDate(p.created_at)}</small>
                <div>
                  <IconButton
                    icon="users"
                    label={`View members of ${p.name}`}
                    onClick={() => setMembers(p)}
                  />
                  {user?.role !== 'employee' && (
                    <IconButton
                      icon="edit"
                      label={`Edit ${p.name}`}
                      onClick={() => setEditing(p)}
                    />
                  )}
                  <Button
                    variant="ghost"
                    onClick={() => {
                      selectProject(p.id);
                      navigate('/documents');
                    }}
                    icon="arrow"
                  >
                    Open
                  </Button>
                </div>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="card">
          <EmptyState
            icon="folder"
            title={search ? 'No matching projects' : 'Your project workspace is ready'}
            description={
              search
                ? 'Try a different name or project code.'
                : user?.role === 'employee'
                  ? 'Ask your project manager to assign you to a project.'
                  : 'Create your first project, add its team, and start collecting knowledge.'
            }
          />
        </div>
      )}
      {editing && (
        <ProjectEditor
          project={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            void refreshProjects();
          }}
        />
      )}
      {members && (
        <Members
          project={members}
          onClose={() => setMembers(null)}
          onChanged={() => void refreshProjects()}
        />
      )}
    </>
  );
}
function ProjectEditor({
  project,
  onClose,
  onSaved,
}: {
  project: Project | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [name, setName] = useState(project?.name || ''),
    [code, setCode] = useState(project?.code || ''),
    [description, setDescription] = useState(project?.description || ''),
    [status, setStatus] = useState(project?.status || 'active');
  const action = useAction(),
    toast = useToast();
  return (
    <Modal
      title={project ? 'Edit project' : 'Create a project'}
      onClose={() => {
        if (!action.busy) onClose();
      }}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void action.run(async () => {
            if (project) await patch(`/projects/${project.id}`, { name, description, status });
            else await post('/projects', { name, code, description });
            toast(project ? 'Project updated.' : 'Project created. Add your team to get started.');
            onSaved();
          });
        }}
      >
        <Field label="Project name">
          <input
            required
            maxLength={150}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Customer portal"
          />
        </Field>
        <Field
          label="Project code"
          hint="A short unique code using letters, numbers, hyphens, or underscores."
        >
          <input
            required
            maxLength={50}
            pattern="[A-Za-z0-9_-]+"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            disabled={!!project}
            placeholder="e.g. PORTAL-01"
          />
        </Field>
        <Field label="Description">
          <textarea
            maxLength={2000}
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="What is this project for?"
          />
        </Field>
        {project && (
          <Field
            label="Project status"
            hint="Archived projects keep their knowledge available, but pause edits."
          >
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value as 'active' | 'archived')}
            >
              <option value="active">Active</option>
              <option value="archived">Archived</option>
            </select>
          </Field>
        )}
        <ErrorBanner message={action.error} />
        <div className="modal-actions">
          <Button variant="secondary" onClick={onClose} disabled={action.busy}>
            Cancel
          </Button>
          <Button type="submit" busy={action.busy}>
            {project ? 'Save changes' : 'Create project'}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
function Members({
  project,
  onClose,
  onChanged,
}: {
  project: Project;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { user } = useAuth();
  const canManage = user?.role !== 'employee' && project.status === 'active';
  const members = useResource(() => api<User[]>(`/projects/${project.id}/members`), [project.id]);
  const directory = useResource(
    () => (canManage ? api<User[]>('/users/directory') : Promise.resolve<User[]>([])),
    [canManage],
  );
  const [selected, setSelected] = useState(''),
    [removing, setRemoving] = useState<User | null>(null);
  const action = useAction(),
    toast = useToast();
  const available = (directory.data || []).filter(
    (u) => u.is_active && !members.data?.some((m) => m.id === u.id),
  );
  return (
    <Modal title={`${project.name} · Team`} onClose={onClose}>
      <p className="dialog-description">
        Assigned members can access this project's knowledge. Project managers review document
        requests and meeting drafts.
      </p>
      <ErrorBanner
        message={members.error || directory.error}
        retry={() => {
          void members.refresh();
          void directory.refresh();
        }}
      />
      {canManage && (
        <form
          className="inline-form"
          onSubmit={(e) => {
            e.preventDefault();
            if (!selected) return;
            void action.run(async () => {
              await post(`/projects/${project.id}/members`, { user_id: Number(selected) });
              setSelected('');
              await members.refresh();
              onChanged();
              toast('Member added to the project.');
            });
          }}
        >
          <select
            aria-label="Team member to add"
            required
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
          >
            <option value="">Choose a team member…</option>
            {available.map((u) => (
              <option value={u.id} key={u.id}>
                {u.full_name} ({roleName(u.role)})
              </option>
            ))}
          </select>
          <Button type="submit" busy={action.busy} disabled={!selected} icon="plus">
            Add
          </Button>
        </form>
      )}
      <ErrorBanner message={action.error} />
      {members.loading ? (
        <Loading />
      ) : members.data?.length ? (
        <div className="member-list">
          {members.data.map((m) => (
            <div className="member-row" key={m.id}>
              <span className="avatar">{m.full_name.charAt(0)}</span>
              <div>
                <strong>{m.full_name}</strong>
                <small>{m.username}</small>
              </div>
              <Badge value={m.role} label={roleName(m.role)} />
              {canManage && (
                <IconButton
                  icon="close"
                  label={`Remove ${m.full_name}`}
                  onClick={() => setRemoving(m)}
                />
              )}
            </div>
          ))}
        </div>
      ) : (
        <EmptyState
          icon="users"
          title="No members yet"
          description="Add a project manager and employees to start collaborating."
        />
      )}
      {removing && (
        <ConfirmDialog
          title="Remove project access?"
          message={`${removing.full_name} will lose access to ${project.name}. Their contributions remain in the project history.`}
          onClose={() => setRemoving(null)}
          danger
          confirmLabel="Remove member"
          busy={action.busy}
          error={action.error}
          onConfirm={() =>
            void action.run(async () => {
              await remove(`/projects/${project.id}/members/${removing.id}`);
              setRemoving(null);
              await members.refresh();
              onChanged();
              toast('Project access removed.');
            })
          }
        />
      )}
    </Modal>
  );
}
