import { Navigate, Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import { useAuth } from '../../context/AuthContext';
import { FullPageSpinner } from '../ui/Spinner';

/**
 * AppLayout — Main layout with sidebar + content area.
 * Wraps protected routes.
 */
export default function AppLayout() {
  const { isAuthenticated, loading } = useAuth();

  if (loading) return <FullPageSpinner />;

  if (!isAuthenticated) return <Navigate to="/login" replace />;

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      <Sidebar />
      <main className="flex-1 flex flex-col overflow-hidden">
        <Outlet />
      </main>
    </div>
  );
}

/**
 * AdminRoute — Only accessible by admin users.
 */
export function AdminRoute() {
  const { isAdmin, loading } = useAuth();

  if (loading) return <FullPageSpinner />;

  if (!isAdmin) return <Navigate to="/" replace />;

  return <Outlet />;
}
