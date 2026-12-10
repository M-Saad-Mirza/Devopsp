import { Link } from 'react-router-dom';
import { api } from '../api';
import { useAuth, useWorkspace } from '../context';
import { dateTime, useResource } from '../hooks';
import type { Dashboard as DashboardData } from '../types';
import { Icon } from '../components/Icon';
import { ActivityList } from '../components/DataViews';
import { Badge, EmptyState, ErrorBanner, Loading, PageHeader } from '../components/UI';
export default function Dashboard() {
  const { user } = useAuth();
  const { projects, selectProject } = useWorkspace();
  const resource = useResource(() => api<DashboardData>('/dashboard'), []);
  const data = resource.data;
  const stats = [
    {
      label: 'Your projects',
      value: data?.project_count,
      icon: 'folder',
      color: 'purple',
      to: '/projects',
    },
    {
      label: 'Documents',
      value: data?.document_count,
      icon: 'file',
      color: 'blue',
      to: '/documents',
    },
    {
      label: 'Pending requests',
      value: data?.pending_requests,
      icon: 'approval',
      color: 'amber',
      to: '/requests',
    },
    { label: 'Meetings', value: data?.meeting_count, icon: 'mic', color: 'green', to: '/meetings' },
  ];
  return (
    <>
      <PageHeader
        eyebrow="YOUR WORKSPACE AT A GLANCE"
        title={`Welcome back, ${user?.full_name.split(' ')[0] || 'there'}.`}
        description="A little context today. A smoother handover tomorrow."
        actions={
          <Link className="btn btn-primary" to="/chat">
            <Icon name="spark" size={17} />
            Ask Handover
          </Link>
        }
      />
      <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
      {resource.loading && !data ? (
        <Loading />
      ) : (
        <>
          <div className="stats-grid">
            {stats.map((s) => (
              <Link to={s.to} key={s.label} className="stat-card">
                <div className="stat-top">
                  <span>{s.label}</span>
                  <span className={`stat-icon ${s.color}`}>
                    <Icon name={s.icon} size={20} />
                  </span>
                </div>
                <strong className="stat-value">{s.value ?? '—'}</strong>
                <span className="stat-link">
                  View {s.label.toLowerCase()} <Icon name="arrow" size={14} />
                </span>
              </Link>
            ))}
          </div>
          <section className="knowledge-banner">
            <div className="knowledge-art">
              <Icon name="spark" size={31} />
              <span className="orbit orbit-one" />
              <span className="orbit orbit-two" />
            </div>
            <div>
              <span className="eyebrow">ANSWERS WITH CONTEXT</span>
              <h2>Your project knowledge, one question away.</h2>
              <p>
                Ask about current documents and approved meetings. Follow every answer back to its
                source.
              </p>
            </div>
            <Link className="btn btn-light" to="/chat">
              Start a conversation <Icon name="arrow" size={17} />
            </Link>
          </section>
          <div className="dashboard-columns">
            <section className="card">
              <div className="card-heading">
                <div>
                  <h2>Recent documents</h2>
                  <p>The latest knowledge added to your workspace</p>
                </div>
                <Link className="text-link" to="/documents">
                  View all <Icon name="arrow" size={14} />
                </Link>
              </div>
              {data?.recent_documents.length ? (
                <div className="document-short-list">
                  {data.recent_documents.slice(0, 5).map((doc) => (
                    <Link
                      className="document-short-item"
                      key={doc.id}
                      to={`/documents?open=${doc.id}`}
                      onClick={() => selectProject(doc.project_id)}
                    >
                      <span className="file-icon">
                        <Icon name="file" />
                      </span>
                      <div>
                        <strong>{doc.name}</strong>
                        <small>
                          {projects.find((p) => p.id === doc.project_id)?.name || 'Project'} ·{' '}
                          {dateTime(doc.created_at)}
                        </small>
                      </div>
                      <Badge value="version" label={`v${doc.current_version}`} />
                      <Icon name="chevron" size={15} />
                    </Link>
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon="file"
                  title="A fresh start"
                  description="Your team's documents will appear here after the first upload."
                />
              )}
            </section>
            <section className="card">
              <div className="card-heading">
                <div>
                  <h2>Team activity</h2>
                  <p>A shared record of progress</p>
                </div>
                <Link className="text-link" to="/activity">
                  View all <Icon name="arrow" size={14} />
                </Link>
              </div>
              {data?.recent_activity.length ? (
                <ActivityList items={data.recent_activity.slice(0, 5)} />
              ) : (
                <EmptyState
                  icon="activity"
                  title="All quiet for now"
                  description="Project changes and approvals will appear in this activity feed."
                />
              )}
            </section>
          </div>
          <div className="section-heading">
            <h2>Keep your handover moving</h2>
            <span>Three places to start</span>
          </div>
          <div className="quick-actions">
            <Link to="/documents">
              <span className="quick-icon purple">
                <Icon name="upload" />
              </span>
              <div>
                <strong>Build the knowledge base</strong>
                <p>Keep project documents in one place.</p>
              </div>
              <Icon name="arrow" size={18} />
            </Link>
            <Link to="/meetings">
              <span className="quick-icon green">
                <Icon name="mic" />
              </span>
              <div>
                <strong>Capture the decisions</strong>
                <p>Turn meetings into reviewed context.</p>
              </div>
              <Icon name="arrow" size={18} />
            </Link>
            <Link to="/summaries">
              <span className="quick-icon amber">
                <Icon name="summary" />
              </span>
              <div>
                <strong>Prepare the next handover</strong>
                <p>Share a clear, reviewed project summary.</p>
              </div>
              <Icon name="arrow" size={18} />
            </Link>
          </div>
        </>
      )}
    </>
  );
}
