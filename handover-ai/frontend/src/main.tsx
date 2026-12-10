import React from 'react';
import ReactDOM from 'react-dom/client';
import { HashRouter, Routes, Route } from 'react-router-dom';
import { AuthProvider, WorkspaceProvider, useAuth } from './context';
import { ToastProvider } from './components/UI';
import Layout from './components/Layout';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Projects from './pages/Projects';
import Documents from './pages/Documents';
import Requests from './pages/Requests';
import Meetings from './pages/Meetings';
import Chat from './pages/Chat';
import Summaries from './pages/Summaries';
import { ActivityPage, Notifications, Settings, Users } from './pages/Workspace';
import './styles.css';
function Application() {
  const { user } = useAuth();
  if (!user) return <Login />;
  return (
    <WorkspaceProvider>
      <HashRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="projects" element={<Projects />} />
            <Route path="documents" element={<Documents />} />
            <Route path="requests" element={<Requests />} />
            <Route path="meetings" element={<Meetings />} />
            <Route path="chat" element={<Chat />} />
            <Route path="summaries" element={<Summaries />} />
            <Route path="activity" element={<ActivityPage />} />
            <Route path="notifications" element={<Notifications />} />
            <Route path="users" element={<Users />} />
            <Route path="settings" element={<Settings />} />
            <Route path="*" element={<Dashboard />} />
          </Route>
        </Routes>
      </HashRouter>
    </WorkspaceProvider>
  );
}
ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ToastProvider>
      <AuthProvider>
        <Application />
      </AuthProvider>
    </ToastProvider>
  </React.StrictMode>,
);
