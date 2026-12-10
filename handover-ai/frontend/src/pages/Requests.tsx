import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, post } from '../api';
import { useAuth, useWorkspace } from '../context';
import { dateTime, useResource } from '../hooks';
import type { ChangeRequest, Preview } from '../types';
import { Icon } from '../components/Icon';
import { PreviewSections } from '../components/DataViews';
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
export default function Requests() {
  const { user } = useAuth();
  const { projects } = useWorkspace();
  const [params, setParams] = useSearchParams();
  const [linkedMissing, setLinkedMissing] = useState(false);
  const [status, setStatus] = useState(params.get('request') ? '' : 'pending'),
    [project, setProject] = useState(''),
    [search, setSearch] = useState(''),
    [selected, setSelected] = useState<ChangeRequest | null>(null);
  const resource = useResource(
    () =>
      api<ChangeRequest[]>(
        `/requests?${new URLSearchParams({ ...(status ? { status } : {}), ...(project ? { project_id: project } : {}) })}`,
      ),
    [status, project],
  );
  useEffect(() => {
    const requestId = Number(params.get('request'));
    if (!requestId || !resource.data || resource.loading) return;
    const linked = resource.data.find((request) => request.id === requestId);
    if (linked) setSelected(linked);
    else setLinkedMissing(true);
    setParams({}, { replace: true });
  }, [params, resource.data, resource.loading, setParams]);
  const items = (resource.data || []).filter((r) =>
    `${r.document_name} ${r.requester_name} ${r.reason}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  return (
    <>
      <PageHeader
        eyebrow="CHANGES WITH ACCOUNTABILITY"
        title={user?.role === 'employee' ? 'My requests' : 'Document approvals'}
        description={
          user?.role === 'employee'
            ? 'Follow your update and deletion requests from submission to decision.'
            : 'Review proposed changes before they become part of the project knowledge.'
        }
      />
      <div className="toolbar toolbar-wrap">
        <div className="filter-tabs" role="group" aria-label="Request status">
          {['pending', 'approved', 'rejected', ''].map((s) => (
            <button className={status === s ? 'active' : ''} key={s} onClick={() => setStatus(s)}>
              {s ? s.charAt(0).toUpperCase() + s.slice(1) : 'All requests'}
            </button>
          ))}
        </div>
        <select
          className="compact-select"
          aria-label="Filter by project"
          value={project}
          onChange={(e) => setProject(e.target.value)}
        >
          <option value="">All accessible projects</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <SearchInput value={search} onChange={setSearch} placeholder="Find a request…" />
      </div>
      {linkedMissing && (
        <Notice>
          This notification's request is no longer available in your recent accessible requests.
        </Notice>
      )}
      <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
      {resource.loading ? (
        <Loading />
      ) : (
        <div className="card">
          {items.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Proposed change</th>
                    <th>Requested by</th>
                    <th>Project</th>
                    <th>Status</th>
                    <th>Submitted</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {items.map((r) => (
                    <tr key={r.id}>
                      <td>
                        <div className="table-title">
                          <span className={`request-type-icon ${r.kind}`}>
                            <Icon name={r.kind === 'delete' ? 'trash' : 'edit'} size={18} />
                          </span>
                          <span>
                            <strong>{r.document_name}</strong>
                            <small>
                              {r.kind === 'update' ? 'Replace document' : 'Delete document'} · Based
                              on v{r.base_version}
                            </small>
                          </span>
                        </div>
                      </td>
                      <td>{r.requester_name}</td>
                      <td>{r.project_name}</td>
                      <td>
                        <Badge value={r.status} />
                      </td>
                      <td className="text-muted nowrap">{dateTime(r.created_at)}</td>
                      <td>
                        <Button variant="ghost" onClick={() => setSelected(r)}>
                          {r.status === 'pending' && user?.role === 'pm' ? 'Review' : 'Details'}{' '}
                          <Icon name="chevron" size={14} />
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              icon="approval"
              title={status === 'pending' ? 'Nothing waiting for review' : 'No requests to show'}
              description={
                status === 'pending'
                  ? 'You are up to date. New employee update and deletion requests will appear here.'
                  : 'Try another filter or submit a change from a document.'
              }
            />
          )}
        </div>
      )}
      {selected && (
        <RequestReview
          request={selected}
          onClose={() => setSelected(null)}
          onChanged={() => {
            setSelected(null);
            void resource.refresh();
          }}
        />
      )}
    </>
  );
}
function RequestReview({
  request: r,
  onClose,
  onChanged,
}: {
  request: ChangeRequest;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { user } = useAuth();
  const { projects } = useWorkspace();
  const [note, setNote] = useState(''),
    [showPreview, setShowPreview] = useState(false),
    [decision, setDecision] = useState<'approve' | 'reject' | null>(null),
    [cancelConfirm, setCancelConfirm] = useState(false);
  const preview = useResource(
    () =>
      showPreview
        ? api<Preview>(`/requests/${r.id}/preview`)
        : Promise.resolve<Preview>({ name: '', sections: [] }),
    [showPreview],
  );
  const action = useAction(),
    toast = useToast();
  const active = projects.find((p) => p.id === r.project_id)?.status === 'active';
  const canReview = user?.role === 'pm' && r.status === 'pending' && active;
  return (
    <Modal
      title={`${r.kind === 'update' ? 'Update' : 'Deletion'} request`}
      onClose={() => {
        if (!action.busy) onClose();
      }}
      wide
    >
      <div className="request-summary">
        <span className={`request-type-icon ${r.kind}`}>
          <Icon name={r.kind === 'delete' ? 'trash' : 'edit'} size={23} />
        </span>
        <div>
          <h3>{r.document_name}</h3>
          <p>
            {r.project_name} · Version {r.base_version}
          </p>
        </div>
        <Badge value={r.status} />
      </div>
      <dl className="detail-grid">
        <div>
          <dt>Requested by</dt>
          <dd>{r.requester_name}</dd>
        </div>
        <div>
          <dt>Submitted</dt>
          <dd>{dateTime(r.created_at)}</dd>
        </div>
        {r.reviewer_name && (
          <div>
            <dt>Reviewed by</dt>
            <dd>{r.reviewer_name}</dd>
          </div>
        )}
        {r.reviewed_at && (
          <div>
            <dt>Reviewed</dt>
            <dd>{dateTime(r.reviewed_at)}</dd>
          </div>
        )}
      </dl>
      <div className="reason-box">
        <span className="small-label">REASON FOR CHANGE</span>
        <p>{r.reason}</p>
      </div>
      {r.review_note && (
        <div className="reason-box">
          <span className="small-label">REVIEW NOTE</span>
          <p>{r.review_note}</p>
        </div>
      )}
      {r.kind === 'update' && (user?.role === 'pm' || user?.id === r.requested_by) && (
        <div className="request-preview">
          <Button variant="secondary" icon="eye" onClick={() => setShowPreview(!showPreview)}>
            {showPreview ? 'Hide proposed document' : 'Preview proposed document'}
          </Button>
          {showPreview && (
            <>
              <ErrorBanner message={preview.error} retry={() => void preview.refresh()} />
              {preview.loading ? (
                <Loading />
              ) : (
                preview.data && <PreviewSections preview={preview.data} />
              )}
            </>
          )}
        </div>
      )}
      {r.status === 'stale' && (
        <Notice kind="warning">
          The document changed after this request was submitted. Submit a new request against its
          current version.
        </Notice>
      )}
      <ErrorBanner message={action.error} />
      {canReview && (
        <>
          <Notice kind={r.kind === 'delete' ? 'warning' : 'info'}>
            {r.kind === 'delete'
              ? 'Approval removes this document from project views and future AI answers. Its audit and version history remain.'
              : 'Approval publishes the proposed file as the next version. The existing version stays in the history.'}
          </Notice>
          <Field
            label="Review note"
            hint="Explain your decision. A note is required when rejecting a request."
          >
            <textarea
              rows={3}
              maxLength={1000}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Add feedback for the employee…"
            />
          </Field>
          {decision ? (
            <div className="decision-confirm">
              <p>
                {decision === 'approve'
                  ? `Apply this ${r.kind === 'delete' ? 'deletion' : 'update'} now?`
                  : 'Reject this request with your review note?'}
              </p>
              <Button variant="secondary" disabled={action.busy} onClick={() => setDecision(null)}>
                Go back
              </Button>
              <Button
                variant={decision === 'reject' || r.kind === 'delete' ? 'danger' : 'primary'}
                busy={action.busy}
                onClick={() =>
                  void action.run(async () => {
                    await post(`/requests/${r.id}/review`, { decision, note });
                    toast(
                      decision === 'approve'
                        ? 'Request approved and change applied.'
                        : 'Request rejected. The employee has been notified.',
                    );
                    onChanged();
                  })
                }
              >
                Confirm {decision === 'approve' ? 'approval' : 'rejection'}
              </Button>
            </div>
          ) : (
            <div className="modal-actions">
              <Button variant="secondary" onClick={onClose}>
                Close
              </Button>
              <Button
                variant="danger"
                onClick={() => setDecision('reject')}
                disabled={note.trim().length < 3}
              >
                Reject request
              </Button>
              <Button icon="check" onClick={() => setDecision('approve')}>
                Approve change
              </Button>
            </div>
          )}
        </>
      )}
      {r.status === 'pending' && r.requested_by === user?.id && active && (
        <div className="modal-actions">
          {cancelConfirm ? (
            <>
              <span className="text-muted">Cancel this request?</span>
              <Button
                variant="secondary"
                onClick={() => setCancelConfirm(false)}
                disabled={action.busy}
              >
                Keep request
              </Button>
              <Button
                variant="danger"
                busy={action.busy}
                onClick={() =>
                  void action.run(async () => {
                    await post(`/requests/${r.id}/cancel`);
                    toast('Request cancelled.');
                    onChanged();
                  })
                }
              >
                Confirm cancellation
              </Button>
            </>
          ) : (
            <Button variant="secondary" onClick={() => setCancelConfirm(true)}>
              Cancel my request
            </Button>
          )}
        </div>
      )}
    </Modal>
  );
}
