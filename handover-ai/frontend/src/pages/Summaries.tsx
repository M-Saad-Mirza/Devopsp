import { useState } from 'react';
import { api, patch, post } from '../api';
import { useAuth, useWorkspace } from '../context';
import { dateTime, useResource } from '../hooks';
import type { Summary } from '../types';
import { Icon } from '../components/Icon';
import { Citations } from '../components/DataViews';
import ProjectRequired from '../components/ProjectRequired';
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
export default function Summaries() {
  const { user } = useAuth();
  const { project, projectId } = useWorkspace();
  const resource = useResource(
    () =>
      projectId
        ? api<Summary[]>(`/projects/${projectId}/summaries`)
        : Promise.resolve<Summary[]>([]),
    [projectId],
  );
  const [search, setSearch] = useState(''),
    [selected, setSelected] = useState<Summary | null>(null),
    [create, setCreate] = useState<'manual' | 'ai' | null>(null);
  const summaries = (resource.data || []).filter((s) =>
    s.title.toLowerCase().includes(search.toLowerCase()),
  );
  const canEdit = user?.role === 'pm' && project?.status === 'active';
  return (
    <>
      <PageHeader
        eyebrow={project?.name || 'MAKE THE NEXT STEP CLEAR'}
        title="Handovers"
        description="Turn project knowledge into a clear starting point for the next person."
        actions={
          canEdit && (
            <>
              <Button variant="secondary" icon="edit" onClick={() => setCreate('manual')}>
                Write a handover
              </Button>
              <Button icon="spark" onClick={() => setCreate('ai')}>
                Generate draft
              </Button>
            </>
          )
        }
      />
      <ProjectRequired>
        <div className="toolbar">
          <SearchInput value={search} onChange={setSearch} placeholder="Search handovers…" />
          <span className="toolbar-note">
            <Icon name="shield" size={16} />
            {user?.role === 'employee'
              ? 'Only reviewed, published handovers appear here'
              : 'Review every AI draft before publishing'}
          </span>
        </div>
        <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
        {resource.loading ? (
          <Loading />
        ) : summaries.length ? (
          <div className="summary-grid">
            {summaries.map((s) => (
              <button className="card summary-card" key={s.id} onClick={() => setSelected(s)}>
                <div className="summary-card-top">
                  <span className="quick-icon purple">
                    <Icon name="summary" size={22} />
                  </span>
                  <Badge value={s.status} />
                </div>
                <h2>{s.title}</h2>
                <p>
                  {s.content.slice(0, 200)}
                  {s.content.length > 200 ? '…' : ''}
                </p>
                <div className="summary-card-footer">
                  <span>
                    {s.author_name}
                    <small>Updated {dateTime(s.updated_at || s.created_at)}</small>
                  </span>
                  <Icon name="arrow" size={18} />
                </div>
              </button>
            ))}
          </div>
        ) : (
          <div className="card">
            <EmptyState
              icon="summary"
              title={search ? 'No matching handovers' : 'Make the handover easier'}
              description={
                search
                  ? 'Try another title.'
                  : canEdit
                    ? 'Write a summary or generate a draft from current project sources, review it, and publish it to your team.'
                    : 'Published handovers from your project manager will appear here.'
              }
              action={
                canEdit &&
                !search && (
                  <Button icon="spark" onClick={() => setCreate('ai')}>
                    Generate a draft
                  </Button>
                )
              }
            />
          </div>
        )}
      </ProjectRequired>
      {create && projectId && (
        <CreateSummary
          projectId={projectId}
          mode={create}
          onClose={() => setCreate(null)}
          onSaved={(s) => {
            setCreate(null);
            setSelected(s);
            void resource.refresh();
          }}
        />
      )}
      {selected && (
        <SummaryDialog
          summary={selected}
          canEdit={canEdit}
          onClose={() => setSelected(null)}
          onSaved={(s) => {
            setSelected(s);
            void resource.refresh();
          }}
        />
      )}
    </>
  );
}
function CreateSummary({
  projectId,
  mode,
  onClose,
  onSaved,
}: {
  projectId: number;
  mode: 'manual' | 'ai';
  onClose: () => void;
  onSaved: (s: Summary) => void;
}) {
  const [title, setTitle] = useState(''),
    [content, setContent] = useState('');
  const action = useAction(),
    toast = useToast();
  return (
    <Modal
      title={mode === 'ai' ? 'Generate a handover draft' : 'Write a handover'}
      onClose={() => {
        if (!action.busy) onClose();
      }}
      wide={mode === 'manual'}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void action.run(async () => {
            const result = await post<Summary>(
              `/projects/${projectId}/summaries${mode === 'ai' ? '/generate' : ''}`,
              mode === 'ai' ? { title } : { title, content },
            );
            toast('Draft created. Review it before publishing.');
            onSaved(result);
          });
        }}
      >
        <Field label="Handover title">
          <input
            required
            minLength={3}
            maxLength={200}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Customer portal · Development handover"
          />
        </Field>
        {mode === 'manual' ? (
          <Field
            label="Handover content"
            hint="Include the current state, key decisions, pending tasks, risks, and next steps."
          >
            <textarea
              required
              minLength={10}
              rows={13}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Give the next person the context they need…"
            />
          </Field>
        ) : (
          <Notice>
            The local AI will prepare a draft from current documents and approved meetings. It will
            remain private to managers and administrators until you publish it.
          </Notice>
        )}
        <ErrorBanner message={action.error} />
        {action.busy && mode === 'ai' && (
          <p className="field-hint">
            Reading available sources and writing a draft. Large projects may take a few minutes.
          </p>
        )}
        <div className="modal-actions">
          <Button variant="secondary" disabled={action.busy} onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" busy={action.busy} icon={mode === 'ai' ? 'spark' : 'edit'}>
            {mode === 'ai' ? 'Generate draft' : 'Save draft'}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
function SummaryDialog({
  summary: s,
  canEdit,
  onClose,
  onSaved,
}: {
  summary: Summary;
  canEdit: boolean;
  onClose: () => void;
  onSaved: (s: Summary) => void;
}) {
  const [editing, setEditing] = useState(false),
    [title, setTitle] = useState(s.title),
    [content, setContent] = useState(s.content),
    [publishing, setPublishing] = useState(false);
  const action = useAction(),
    toast = useToast();
  const save = (status: 'draft' | 'published') =>
    void action.run(async () => {
      const updated = await patch<Summary>(`/summaries/${s.id}`, { title, content, status });
      onSaved(updated);
      setEditing(false);
      setPublishing(false);
      toast(status === 'published' ? 'Handover published to the project team.' : 'Draft saved.');
    });
  return (
    <Modal
      title={editing ? 'Edit handover' : s.title}
      onClose={() => {
        if (!action.busy) onClose();
      }}
      wide
    >
      <div className="detail-meta">
        <Badge value={s.status} />
        <span>{s.author_name}</span>
        <span>Updated {dateTime(s.updated_at || s.created_at)}</span>
      </div>
      {s.status === 'draft' && (
        <Notice>
          This draft is visible to project managers and administrators. Employees will see it after
          publication.
        </Notice>
      )}
      <ErrorBanner message={action.error} />
      {editing ? (
        <>
          <Field label="Title">
            <input maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Field label="Content">
            <textarea
              className="summary-editor"
              rows={17}
              value={content}
              onChange={(e) => setContent(e.target.value)}
            />
          </Field>
        </>
      ) : (
        <div className="summary-content">{s.content}</div>
      )}
      <Citations items={s.citations || []} />
      {canEdit && (
        <div className="sticky-modal-footer">
          {publishing ? (
            <>
              <Notice kind="warning">
                Confirm that you have checked the content and its sources. Publishing makes this
                handover available to employees assigned to the project.
              </Notice>
              <div className="modal-actions">
                <Button
                  variant="secondary"
                  disabled={action.busy}
                  onClick={() => setPublishing(false)}
                >
                  Go back
                </Button>
                <Button busy={action.busy} icon="check" onClick={() => save('published')}>
                  Confirm publication
                </Button>
              </div>
            </>
          ) : (
            <div className="modal-actions">
              {editing ? (
                <>
                  <Button
                    variant="secondary"
                    disabled={action.busy}
                    onClick={() => {
                      setEditing(false);
                      setTitle(s.title);
                      setContent(s.content);
                    }}
                  >
                    Cancel editing
                  </Button>
                  <Button
                    variant="secondary"
                    busy={action.busy}
                    disabled={title.trim().length < 3 || content.trim().length < 10}
                    onClick={() => save(s.status)}
                  >
                    Save changes
                  </Button>
                </>
              ) : (
                <Button variant="secondary" icon="edit" onClick={() => setEditing(true)}>
                  Edit handover
                </Button>
              )}
              {s.status === 'draft' && (
                <Button
                  icon="check"
                  disabled={action.busy || title.trim().length < 3 || content.trim().length < 10}
                  onClick={() => setPublishing(true)}
                >
                  Publish handover
                </Button>
              )}
              {s.status === 'published' && (
                <Button variant="ghost" disabled={action.busy} onClick={() => save('draft')}>
                  Return to draft
                </Button>
              )}
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
