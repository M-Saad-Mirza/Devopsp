import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { api, post, token } from './api';
import type { Project, User } from './types';
import { useResource } from './hooks';
import { Loading } from './components/UI';
interface AuthState {
  user: User | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
}
const AuthContext = createContext<AuthState>(null!);
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null),
    [loading, setLoading] = useState(!!token.get());
  const logout = useCallback(() => {
    token.clear();
    sessionStorage.removeItem('handover.project');
    setUser(null);
  }, []);
  useEffect(() => {
    let alive = true;
    if (token.get())
      api<User>('/auth/me')
        .then((u) => {
          if (alive) setUser(u);
        })
        .catch(() => {
          if (alive) logout();
        })
        .finally(() => {
          if (alive) setLoading(false);
        });
    const onUnauthorized = () => logout();
    window.addEventListener('handover:unauthorized', onUnauthorized);
    return () => {
      alive = false;
      window.removeEventListener('handover:unauthorized', onUnauthorized);
    };
  }, [logout]);
  const login = async (username: string, password: string) => {
    const result = await post<{ access_token: string; user: User }>('/auth/login', {
      username,
      password,
    });
    token.set(result.access_token);
    setUser(result.user);
  };
  return (
    <AuthContext.Provider value={{ user, login, logout }}>
      {loading ? (
        <div className="boot-screen">
          <Loading />
        </div>
      ) : (
        children
      )}
    </AuthContext.Provider>
  );
}
export const useAuth = () => useContext(AuthContext);
interface WorkspaceState {
  projects: Project[];
  project: Project | null;
  projectId: number | null;
  selectProject: (id: number) => void;
  refreshProjects: () => Promise<void>;
  loading: boolean;
  error: string;
}
const WorkspaceContext = createContext<WorkspaceState>(null!);
export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const resource = useResource(() => api<Project[]>('/projects'), [user?.id]);
  const [selected, setSelected] = useState<number | null>(
    () => Number(sessionStorage.getItem('handover.project')) || null,
  );
  const projects = resource.data || [];
  const project = projects.find((p) => p.id === selected) || projects[0] || null;
  const selectProject = useCallback((id: number) => {
    sessionStorage.setItem('handover.project', String(id));
    setSelected(id);
  }, []);
  return (
    <WorkspaceContext.Provider
      value={{
        projects,
        project,
        projectId: project?.id || null,
        selectProject,
        refreshProjects: resource.refresh,
        loading: resource.loading,
        error: resource.error,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}
export const useWorkspace = () => useContext(WorkspaceContext);
