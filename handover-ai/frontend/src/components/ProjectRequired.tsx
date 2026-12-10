import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useAuth, useWorkspace } from '../context';
import { EmptyState, Loading, Notice } from './UI';
export default function ProjectRequired({ children }: { children: ReactNode }) {
  const { project, loading } = useWorkspace();
  const { user } = useAuth();
  if (loading && !project) return <Loading />;
  if (!project)
    return (
      <div className="card">
        <EmptyState
          title="Your next project starts here"
          description={
            user?.role === 'employee'
              ? 'Ask your project manager to assign you to a project. Your documents, meetings, and handovers will appear here.'
              : 'Create a project and add your team to bring its documents and decisions together.'
          }
          action={
            user?.role !== 'employee' && (
              <Link className="btn btn-primary" to="/projects">
                Create a project
              </Link>
            )
          }
        />
      </div>
    );
  return (
    <>
      {project.status === 'archived' && (
        <Notice kind="warning">
          This project is archived. Its knowledge is available to read; new changes are paused.
        </Notice>
      )}
      {children}
    </>
  );
}
