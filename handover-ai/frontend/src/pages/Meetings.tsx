import { useEffect, useState } from 'react';
import { api, patch, post, upload } from '../api';
import { useAuth, useWorkspace } from '../context';
import { dateTime, useResource } from '../hooks';
import type { Meeting, MeetingItem } from '../types';
import { Icon } from '../components/Icon';
import ProjectRequired from '../components/ProjectRequired';
import {
  Badge,
  Button,
  EmptyState,
  ErrorBanner,
  Field,
  FilePicker,
  IconButton,
  Loading,
  Modal,
  Notice,
  PageHeader,
  SearchInput,
  useAction,
  useToast,
} from '../components/UI';
export default function Meetings() {
  const { user } = useAuth();
  const { projectId, project } = useWorkspace();
  const resource = useResource(
    () =>
      projectId
        ? api<Meeting[]>(`/projects/${projectId}/meetings`)
        : Promise.resolve<Meeting[]>([]),
    [projectId],
  );
  const [search, setSearch] = useState(''),
    [uploading, setUploading] = useState(false),
    [selected, setSelected] = useState<number | null>(null);
  const processing = resource.data?.some(
    (m) => m.status === 'processing' || (m.status === 'approved' && m.index_status === 'pending'),
  );
  useEffect(() => {
    if (!processing) return;
    const interval = window.setInterval(() => void resource.refresh(), 6000);
    return () => clearInterval(interval);
  }, [processing, resource.refresh]);
  const meetings = (resource.data || []).filter((m) =>
    m.title.toLowerCase().includes(search.toLowerCase()),
  );
  const canUpload = user?.role !== 'admin' && project?.status === 'active';
  return (
    <>
      <PageHeader
        eyebrow={project?.name || 'PROJECT CONVERSATIONS'}
        title="Meetings"
        description="Keep the decisions, action items, and context behind your team's work."
        actions={
          canUpload && (
            <Button icon="upload" onClick={() => setUploading(true)}>
              Upload recording
            </Button>
          )
        }
      />
      <ProjectRequired>
        <div className="process-guide">
          <div>
            <span>1</span>
            <strong>Upload recording</strong>
          </div>
          <Icon name="chevron" size={15} />
          <div>
            <span>2</span>
            <strong>Transcribe locally</strong>
          </div>
          <Icon name="chevron" size={15} />
          <div>
            <span>3</span>
            <strong>PM reviews & approves</strong>
          </div>
          <Icon name="chevron" size={15} />
          <div>
            <span>4</span>
            <strong>Use in project answers</strong>
          </div>
        </div>
        <div className="toolbar">
          <SearchInput value={search} onChange={setSearch} placeholder="Search meetings…" />
          <span className="count-label">{resource.data?.length || 0} recordings</span>
        </div>
        <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
        {resource.loading && !resource.data ? (
          <Loading />
        ) : (
          <div className="card">
            {meetings.length ? (
              <div className="meeting-list">
                {meetings.map((m) => (
                  <button className="meeting-row" key={m.id} onClick={() => setSelected(m.id)}>
                    <span className="meeting-icon">
                      <Icon name="mic" size={23} />
                    </span>
                    <div>
                      <strong>{m.title}</strong>
                      <small>
                        {m.uploader_name} · {dateTime(m.created_at)}
                      </small>
                    </div>
                    <Badge value={m.status} />
                    <Icon name="chevron" size={18} />
                  </button>
                ))}
              </div>
            ) : (
              <EmptyState
                icon="mic"
                title={search ? 'No matching meetings' : 'Keep your next meeting in context'}
                description={
                  search
                    ? 'Try a different meeting title.'
                    : 'Upload a recording, transcribe it locally, and ask your project manager to review the draft.'
                }
                action={
                  canUpload &&
                  !search && (
                    <Button icon="upload" onClick={() => setUploading(true)}>
                      Upload a recording
                    </Button>
                  )
                }
              />
            )}
          </div>
        )}
      </ProjectRequired>
      {uploading && projectId && (
        <UploadMeeting
          projectId={projectId}
          onClose={() => setUploading(false)}
          onSaved={(id) => {
            setUploading(false);
            setSelected(id);
            void resource.refresh();
          }}
        />
      )}
      {selected && (
        <MeetingDialog
          id={selected}
          onClose={() => setSelected(null)}
          onChanged={() => void resource.refresh()}
        />
      )}
    </>
  );
}
function UploadMeeting({
  projectId,
  onClose,
  onSaved,
}: {
  projectId: number;
  onClose: () => void;
  onSaved: (id: number) => void;
}) {
  const [title, setTitle] = useState(''),
    [file, setFile] = useState<File | null>(null);
  const action = useAction(),
    toast = useToast();
  return (
    <Modal
      title="Upload a meeting recording"
      onClose={() => {
        if (!action.busy) onClose();
      }}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!file) return;
          void action.run(async () => {
            const form = new FormData();
            form.append('title', title);
            form.append('file', file);
            const m = await upload<Meeting>(`/projects/${projectId}/meetings`, form);
            toast('Recording uploaded. You can now start transcription.');
            onSaved(m.id);
          });
        }}
      >
        <Field label="Meeting title">
          <input
            required
            maxLength={200}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Sprint planning · 3 December"
          />
        </Field>
        <FilePicker
          file={file}
          onChange={setFile}
          accept=".wav,.mp3,.m4a,.ogg,.webm,.flac"
          maxMB={100}
          label="Choose an audio recording"
        />
        <Notice>
          Only upload recordings your team is permitted to use. Transcripts stay in draft until a
          project manager approves them.
        </Notice>
        <ErrorBanner message={action.error} />
        <div className="modal-actions">
          <Button variant="secondary" onClick={onClose} disabled={action.busy}>
            Cancel
          </Button>
          <Button type="submit" busy={action.busy} disabled={!file} icon="upload">
            Upload recording
          </Button>
        </div>
      </form>
    </Modal>
  );
}
export function MeetingDialog({
  id,
  onClose,
  onChanged,
}: {
  id: number;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { user } = useAuth();
  const { projects } = useWorkspace();
  const resource = useResource(() => api<Meeting>(`/meetings/${id}`), [id]);
  const m = resource.data;
  const [title, setTitle] = useState(''),
    [transcript, setTranscript] = useState(''),
    [items, setItems] = useState<MeetingItem[]>([]),
    [approving, setApproving] = useState(false);
  const action = useAction(),
    toast = useToast();
  useEffect(() => {
    if (m) {
      setTitle(m.title);
      setTranscript(m.transcript || '');
      setItems(m.items || []);
    }
  }, [m?.id, m?.status]);
  useEffect(() => {
    if (m?.status !== 'processing' && !(m?.status === 'approved' && m?.index_status === 'pending'))
      return;
    const interval = window.setInterval(() => void resource.refresh(), 4000);
    return () => clearInterval(interval);
  }, [m?.status, m?.index_status, resource.refresh]);
  const project = projects.find((p) => p.id === m?.project_id);
  const active = project?.status === 'active';
  const canEdit =
    user?.role === 'pm' && active && m?.status !== 'approved' && m?.status !== 'processing';
  const canProcess =
    active &&
    (user?.role === 'pm' || user?.id === m?.created_by) &&
    ['uploaded', 'failed'].includes(m?.status || '');
  const dirty =
    !!m &&
    (title !== m.title ||
      transcript !== (m.transcript || '') ||
      JSON.stringify(items) !== JSON.stringify(m.items || []));
  const updateItem = (index: number, key: keyof MeetingItem, value: string) =>
    setItems((prev) => prev.map((item, i) => (i === index ? { ...item, [key]: value } : item)));
  return (
    <Modal
      title={m?.title || 'Meeting details'}
      onClose={() => {
        if (!action.busy) onClose();
      }}
      wide
    >
      <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
      {!m && resource.loading ? (
        <Loading />
      ) : (
        m && (
          <>
            <div className="detail-meta">
              <span>
                <Icon name="users" size={15} />
                {m.uploader_name}
              </span>
              <span>
                <Icon name="clock" size={15} />
                {dateTime(m.created_at)}
              </span>
              <Badge value={m.status} />
            </div>
            {m.error && <Notice kind="warning">{m.error}</Notice>}
            {m.status === 'processing' && (
              <Notice>
                <span className="inline-spinner">
                  <span className="spinner tiny" />
                  Transcribing audio and extracting decisions locally. This can take several
                  minutes. You can close this window; progress continues on the server.
                </span>
              </Notice>
            )}
            {m.status === 'approved' && (
              <Notice kind="success">
                Reviewed and approved. This meeting can now be used as a source in project answers.
              </Notice>
            )}
            {m.index_error && (
              <Notice kind="warning">
                The meeting is approved, but its knowledge index needs attention: {m.index_error}
              </Notice>
            )}
            {m.status === 'approved' &&
              user?.role === 'pm' &&
              active &&
              m.index_status !== 'indexed' &&
              m.index_status !== 'ready' && (
                <div className="detail-actions">
                  <Button
                    variant="secondary"
                    busy={action.busy}
                    icon="refresh"
                    onClick={() =>
                      void action.run(async () => {
                        await post(`/meetings/${id}/reindex`);
                        await resource.refresh();
                        onChanged();
                        toast('Meeting indexing retry requested.');
                      })
                    }
                  >
                    Retry meeting indexing
                  </Button>
                </div>
              )}
            {canProcess && (
              <div className="detail-actions">
                <Button
                  busy={action.busy}
                  icon="spark"
                  onClick={() =>
                    void action.run(async () => {
                      await post(`/meetings/${id}/process`);
                      await resource.refresh();
                      onChanged();
                      toast('Transcription started. This page updates as it progresses.');
                    })
                  }
                >
                  {m.status === 'failed' ? 'Retry transcription' : 'Transcribe & extract decisions'}
                </Button>
              </div>
            )}
            <ErrorBanner message={action.error} />
            {canEdit ? (
              <>
                <Field label="Meeting title">
                  <input
                    required
                    maxLength={200}
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                  />
                </Field>
                <Field
                  label="Transcript"
                  hint="Review the transcription against the recording. Correct names, figures, and decisions before approval."
                >
                  <textarea
                    className="transcript-editor"
                    rows={10}
                    value={transcript}
                    onChange={(e) => setTranscript(e.target.value)}
                    placeholder="The local transcription will appear here. You can also enter a verified transcript manually."
                  />
                </Field>
              </>
            ) : m.transcript ? (
              <div className="transcript-view">
                <h3>Transcript</h3>
                <pre>{m.transcript}</pre>
              </div>
            ) : (
              m.status !== 'processing' && (
                <EmptyState
                  icon="mic"
                  title="Ready for transcription"
                  description="Start local transcription to create a draft transcript and proposed action items."
                />
              )
            )}
            {(items.length > 0 || canEdit) && (
              <div className="meeting-items">
                <div className="section-heading">
                  <div>
                    <h3>Decisions & action items</h3>
                    <p>Review AI suggestions before they become project context.</p>
                  </div>
                  {canEdit && (
                    <Button
                      variant="secondary"
                      icon="plus"
                      onClick={() =>
                        setItems([...items, { kind: 'task', text: '', owner: '', due_date: '' }])
                      }
                    >
                      Add item
                    </Button>
                  )}
                </div>
                {items.map((item, index) =>
                  canEdit ? (
                    <div className="item-editor" key={index}>
                      <div className="item-editor-top">
                        <select
                          aria-label={`Item ${index + 1} type`}
                          value={item.kind}
                          onChange={(e) => updateItem(index, 'kind', e.target.value)}
                        >
                          <option value="task">Action item</option>
                          <option value="decision">Decision</option>
                          <option value="risk">Risk</option>
                        </select>
                        <IconButton
                          icon="trash"
                          label={`Remove item ${index + 1}`}
                          onClick={() => setItems(items.filter((_, i) => i !== index))}
                        />
                      </div>
                      <textarea
                        aria-label={`Item ${index + 1} text`}
                        rows={2}
                        value={item.text}
                        onChange={(e) => updateItem(index, 'text', e.target.value)}
                        placeholder="Describe the decision, action, or risk…"
                      />
                      <div className="two-fields">
                        <Field label="Owner (if known)">
                          <input
                            value={item.owner || ''}
                            onChange={(e) => updateItem(index, 'owner', e.target.value)}
                            placeholder="Name or team"
                          />
                        </Field>
                        <Field label="Due date (if stated)">
                          <input
                            type="date"
                            value={item.due_date || ''}
                            onChange={(e) => updateItem(index, 'due_date', e.target.value)}
                          />
                        </Field>
                      </div>
                    </div>
                  ) : (
                    <div className="meeting-item" key={index}>
                      <Badge value={item.kind} />
                      <p>{item.text}</p>
                      <small>
                        {[
                          item.owner && `Owner: ${item.owner}`,
                          item.due_date && `Due: ${item.due_date}`,
                        ]
                          .filter(Boolean)
                          .join(' · ')}
                      </small>
                    </div>
                  ),
                )}
              </div>
            )}
            {canEdit && (
              <div className="sticky-modal-footer">
                {approving ? (
                  <>
                    <p>Publish this reviewed transcript and its items to project knowledge?</p>
                    <div className="modal-actions">
                      <Button
                        variant="secondary"
                        disabled={action.busy}
                        onClick={() => setApproving(false)}
                      >
                        Go back
                      </Button>
                      <Button
                        busy={action.busy}
                        icon="check"
                        onClick={() =>
                          void action.run(async () => {
                            await post(`/meetings/${id}/approve`);
                            setApproving(false);
                            await resource.refresh();
                            onChanged();
                            toast('Meeting approved and published to project knowledge.');
                          })
                        }
                      >
                        Confirm approval
                      </Button>
                    </div>
                  </>
                ) : (
                  <div className="modal-actions">
                    {dirty && <span className="unsaved-note">Unsaved changes</span>}
                    <Button
                      variant="secondary"
                      busy={action.busy}
                      disabled={!dirty || !title.trim() || items.some((i) => !i.text.trim())}
                      onClick={() =>
                        void action.run(async () => {
                          await patch(`/meetings/${id}`, { title, transcript, items });
                          await resource.refresh();
                          onChanged();
                          toast('Meeting draft saved.');
                        })
                      }
                    >
                      Save draft
                    </Button>
                    <Button
                      icon="check"
                      disabled={dirty || !transcript.trim() || m.status !== 'draft' || action.busy}
                      onClick={() => setApproving(true)}
                    >
                      Approve meeting
                    </Button>
                  </div>
                )}
              </div>
            )}
          </>
        )
      )}
    </Modal>
  );
}
