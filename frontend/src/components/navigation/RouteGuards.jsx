import { Navigate, useLocation } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { EmptyState, PageLoading } from '../common/ui';

// Everything except /login requires a signed-in user.
export function RequireAuth({ children }) {
  const { user, checking } = useAuth();
  const location = useLocation();
  if (checking) return <PageLoading />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return children;
}

// Role-limited pages. This only improves the UI: the API itself returns 403 to other roles.
export function RequireRole({ roles, children }) {
  const { user } = useAuth();
  if (!roles.includes(user.role)) {
    return <EmptyState icon={ShieldAlert} title="You do not have access to this page"
      message="Your role does not include this area. Ask an administrator if you need access." />;
  }
  return children;
}
