import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, post, upload } from '../api';
import { useAuth, useWorkspace } from '../context';
import { dateTime, useResource } from '../hooks';
import type { DocumentRecord, Preview } from '../types';
import { Icon } from '../components/Icon';
import { PreviewSections } from '../components/DataViews';
import ProjectRequired from '../components/ProjectRequired';
import {
  Badge,
  Button,
  EmptyState,
  ErrorBanner,
  Field,
  FilePicker,
  Loading,
  Modal,
  Notice,
  PageHeader,
  SearchInput,
  useAction,
  useToast,
} from '../components/UI';
export default function Documents() {
  const { user } = useAuth();
  const { project, projectId, refreshProjects } = useWorkspace();
  const resource = useResource(
    () =>
      projectId
        ? api<DocumentRecord[]>(`/projects/${projectId}/documents`)
        : Promise.resolve<DocumentRecord[]>([]),
    [projectId],
  );
  const [search, setSearch] = useState(''),
    [adding, setAdding] = useState(false),
    [selected, setSelected] = useState<number | null>(null);
  const [params, setParams] = useSearchParams();
  useEffect(() => {
    const id = Number(params.get('open'));
    if (id) {
      setSelected(id);
      setParams({}, { replace: true });
    }
  }, [params, setParams]);
  useEffect(() => {
    setSearch('');
  }, [projectId]);
  const indexing = resource.data?.some((d) => ['pending', 'processing'].includes(d.index_status));
  useEffect(() => {
    if (!indexing) return;
    const timer = window.setInterval(() => void resource.refresh(), 5000);
    return () => clearInterval(timer);
  }, [indexing, resource.refresh]);
  const canUpload = user?.role !== 'admin' && project?.status === 'active';
  const documents = (resource.data || []).filter((d) =>
    d.name.toLowerCase().includes(search.toLowerCase()),
  );
  const changed = () => {
    void resource.refresh();
    void refreshProjects();
  };
  return (
    <>
      <PageHeader
        eyebrow={project?.name || 'PROJECT KNOWLEDGE'}
        title="Documents"
        description="One trusted place for your project's documents and their history."
        actions={
          canUpload && (
            <Button icon="upload" onClick={() => setAdding(true)}>
              Upload document
            </Button>
          )
        }
      />
      <ProjectRequired>
        <div className="toolbar">
          <SearchInput value={search} onChange={setSearch} placeholder="Search documents…" />
          <div className="toolbar-note">
            <Icon name="shield" size={16} />
            {user?.role === 'employee'
              ? 'Updates and deletions need PM approval'
              : 'Version history is kept automatically'}
          </div>
        </div>
        <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
        {resource.loading && !resource.data ? (
          <Loading />
        ) : (
          <div className="card">
            {documents.length ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Document name</th>
                      <th>Added by</th>
                      <th>Version</th>
                      <th>Knowledge status</th>
                      <th>Added</th>
                      <th>
                        <span className="sr-only">Actions</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {documents.map((doc) => (
                      <tr key={doc.id}>
                        <td>
                          <button className="table-title" onClick={() => setSelected(doc.id)}>
                            <span className="file-icon">
                              <Icon name="file" size={20} />
                              <small>{doc.name.split('.').pop()?.slice(0, 4).toUpperCase()}</small>
                            </span>
                            <span>
                              <strong>{doc.name}</strong>
                              {doc.pending_request_id && (
                                <small className="pending-note">Change awaiting approval</small>
                              )}
                              {doc.is_deleted && (
                                <small className="pending-note">Deleted · history retained</small>
                              )}
                            </span>
                          </button>
                        </td>
                        <td>{doc.uploaded_by}</td>
                        <td>
                          <Badge value="version" label={`v${doc.current_version}`} />
                        </td>
                        <td>
                          <Badge value={doc.is_deleted ? 'deleted' : doc.index_status} />
                        </td>
                        <td className="text-muted nowrap">{dateTime(doc.created_at)}</td>
                        <td>
                          <Button variant="ghost" onClick={() => setSelected(doc.id)}>
                            View <Icon name="chevron" size={14} />
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState
                icon="file"
                title={
                  search ? 'No documents match your search' : 'Your knowledge base starts here'
                }
                description={
                  search
                    ? 'Try another file name.'
                    : 'Upload PDF, Word, Excel, or text files. Current document versions become sources for project questions.'
                }
                action={
                  canUpload &&
                  !search && (
                    <Button icon="upload" onClick={() => setAdding(true)}>
                      Upload the first document
                    </Button>
                  )
                }
              />
            )}
          </div>
        )}
        <div className="page-footnote">
          <Icon name="info" size={15} />
          Only current, non-deleted versions can be used in answers. Proposed replacements stay
          private until approved.
        </div>
      </ProjectRequired>
      {adding && projectId && (
        <UploadDocument
          projectId={projectId}
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false);
            changed();
          }}
        />
      )}
      {selected && (
        <DocumentDialog id={selected} onClose={() => setSelected(null)} onChanged={changed} />
      )}
    </>
  );
}
function UploadDocument({
  projectId,
  onClose,
  onSaved,
}: {
  projectId: number;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const action = useAction(),
    toast = useToast();
  return (
    <Modal
      title="Upload a document"
      onClose={() => {
        if (!action.busy) onClose();
      }}
    >
      <p className="dialog-description">
        Add a new source to this project. New uploads do not require approval. Documents must
        contain readable text.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!file) return;
          void action.run(async () => {
            const form = new FormData();
            form.append('file', file);
            const result = await upload<DocumentRecord>(`/projects/${projectId}/documents`, form);
            toast(
              result.index_status === 'failed'
                ? 'Document saved. Indexing needs attention; you can retry it when AI services are ready.'
                : 'Document uploaded.',
            );
            onSaved();
          });
        }}
      >
        <FilePicker file={file} onChange={setFile} accept=".pdf,.docx,.xlsx,.txt" maxMB={25} />
        <ErrorBanner message={action.error} />
        {action.busy && (
          <p className="field-hint">
            Reading your document and preparing its knowledge index. The first upload can take
            longer while the model loads.
          </p>
        )}
        <div className="modal-actions">
          <Button variant="secondary" onClick={onClose} disabled={action.busy}>
            Cancel
          </Button>
          <Button type="submit" icon="upload" busy={action.busy} disabled={!file}>
            Upload document
          </Button>
        </div>
      </form>
    </Modal>
  );
}
export function DocumentDialog({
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
  const resource = useResource(() => api<DocumentRecord>(`/documents/${id}`), [id]);
  const doc = resource.data;
  const [version, setVersion] = useState<number | null>(null),
    [mode, setMode] = useState<'update' | 'delete' | null>(null),
    [file, setFile] = useState<File | null>(null),
    [reason, setReason] = useState('');
  const preview = useResource(
    () =>
      doc
        ? api<Preview>(`/documents/${id}/versions/${version || doc.current_version}/preview`)
        : Promise.resolve<Preview>({ name: '', sections: [] }),
    [id, version, doc?.current_version],
  );
  const action = useAction(),
    toast = useToast();
  const indexPending = !!doc && ['pending', 'processing'].includes(doc.index_status);
  useEffect(() => {
    if (!indexPending) return;
    const timer = window.setInterval(() => void resource.refresh(), 5000);
    return () => clearInterval(timer);
  }, [indexPending, resource.refresh]);
  const isPM = user?.role === 'pm';
  const isOwner = doc?.created_by === user?.id;
  const project = projects.find((p) => p.id === doc?.project_id);
  const editable = project?.status === 'active' && !doc?.is_deleted;
  const after = async () => {
    await resource.refresh();
    onChanged();
    setMode(null);
    setFile(null);
    setReason('');
    setVersion(null);
  };
  return (
    <Modal
      title={doc?.name || 'Document details'}
      onClose={() => {
        if (!action.busy) onClose();
      }}
      wide
    >
      <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
      {resource.loading && !doc ? (
        <Loading />
      ) : (
        doc && (
          <>
            <div className="detail-meta">
              <span>
                <Icon name="users" size={15} />
                {doc.uploaded_by}
              </span>
              <span>
                <Icon name="clock" size={15} />
                {dateTime(doc.created_at)}
              </span>
              <Badge value={doc.is_deleted ? 'deleted' : doc.index_status} />
            </div>
            {doc.index_error && (
              <Notice kind="warning">
                This file is saved, but its knowledge index needs attention: {doc.index_error}
              </Notice>
            )}
            {doc.pending_request_id && (
              <Notice>
                A document change is awaiting review. The current approved version remains
                available.
              </Notice>
            )}
            <ErrorBanner message={action.error} />
            {!mode && editable && (
              <div className="detail-actions">
                {(isPM || (user?.role === 'employee' && isOwner && !doc.pending_request_id)) && (
                  <Button
                    variant="secondary"
                    icon="edit"
                    onClick={() => {
                      setMode('update');
                      action.setError('');
                    }}
                  >
                    {isPM ? 'Replace document' : 'Request update'}
                  </Button>
                )}
                {user?.role === 'employee' && isOwner && !doc.pending_request_id && (
                  <Button
                    variant="ghost"
                    icon="trash"
                    onClick={() => {
                      setMode('delete');
                      action.setError('');
                    }}
                  >
                    Request deletion
                  </Button>
                )}
                {isPM && !['indexed', 'ready'].includes(doc.index_status) && (
                  <Button
                    variant="secondary"
                    busy={action.busy}
                    icon="refresh"
                    onClick={() =>
                      void action.run(async () => {
                        await post(`/documents/${id}/reindex`);
                        await after();
                        toast('Indexing attempt completed. Check the document status.');
                      })
                    }
                  >
                    Retry indexing
                  </Button>
                )}
              </div>
            )}
            {mode ? (
              <div className="change-form">
                <div className="section-heading">
                  <h3>
                    {mode === 'delete'
                      ? 'Request document deletion'
                      : isPM
                        ? 'Replace with a new version'
                        : 'Request a document update'}
                  </h3>
                </div>
                <Notice kind={mode === 'delete' ? 'warning' : 'info'}>
                  {isPM
                    ? 'Your replacement becomes the current version. Earlier versions stay in the history.'
                    : mode === 'delete'
                      ? 'Your project manager must approve this request before the document is removed.'
                      : 'Your current document stays unchanged until your project manager approves this replacement.'}
                </Notice>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (mode === 'update' && !file) return;
                    void action.run(async () => {
                      const form = new FormData();
                      form.append('reason', reason);
                      form.append('base_version', String(doc.current_version));
                      if (file) form.append('file', file);
                      if (isPM) {
                        await upload(`/documents/${id}/replace`, form);
                        toast('New document version saved.');
                      } else {
                        form.append('kind', mode);
                        await upload(`/documents/${id}/requests`, form);
                        toast('Your request has been sent to the project manager.');
                      }
                      await after();
                    });
                  }}
                >
                  {mode === 'update' && (
                    <FilePicker
                      file={file}
                      onChange={setFile}
                      accept=".pdf,.docx,.xlsx,.txt"
                      maxMB={25}
                      label="Choose the replacement file"
                    />
                  )}
                  <Field
                    label={
                      mode === 'delete' ? 'Why should this document be deleted?' : 'What changed?'
                    }
                    hint="A clear reason helps the project manager and keeps the history understandable."
                  >
                    <textarea
                      required
                      minLength={3}
                      maxLength={1000}
                      rows={3}
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      placeholder="Explain the reason for this change…"
                    />
                  </Field>
                  <div className="modal-actions">
                    <Button
                      variant="secondary"
                      disabled={action.busy}
                      onClick={() => setMode(null)}
                    >
                      Cancel
                    </Button>
                    <Button
                      type="submit"
                      variant={mode === 'delete' ? 'danger' : 'primary'}
                      busy={action.busy}
                      disabled={mode === 'update' && !file}
                    >
                      {isPM ? 'Save new version' : 'Submit request'}
                    </Button>
                  </div>
                </form>
              </div>
            ) : (
              <>
                <div className="document-detail-grid">
                  <aside className="version-panel">
                    <h3>Version history</h3>
                    <p>Every change has a record.</p>
                    {(doc.versions || [])
                      .slice()
                      .sort((a, b) => b.version - a.version)
                      .map((v) => (
                        <button
                          className={`version-item ${(version || doc.current_version) === v.version ? 'selected' : ''}`}
                          key={v.id}
                          onClick={() => setVersion(v.version)}
                        >
                          <div>
                            <strong>Version {v.version}</strong>
                            {v.is_current && <Badge value="active" label="Current" />}
                          </div>
                          <small>
                            {dateTime(v.created_at)} · {v.uploaded_by}
                          </small>
                          <p>{v.reason || 'Initial upload'}</p>
                        </button>
                      ))}
                  </aside>
                  <section className="document-preview">
                    <div className="preview-heading">
                      <h3>Document preview</h3>
                      <span>Version {version || doc.current_version} · Extracted text</span>
                    </div>
                    <ErrorBanner message={preview.error} retry={() => void preview.refresh()} />
                    {preview.loading ? (
                      <Loading label="Loading document text…" />
                    ) : (
                      preview.data && <PreviewSections preview={preview.data} />
                    )}
                  </section>
                </div>
              </>
            )}
          </>
        )
      )}
    </Modal>
  );
}
