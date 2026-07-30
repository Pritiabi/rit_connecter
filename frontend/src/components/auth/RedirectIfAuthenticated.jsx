import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import FullPageLoader from '../ui/FullPageLoader'

/** Keeps an already-logged-in admin from landing back on Login/Register. */
export default function RedirectIfAuthenticated() {
  const { isAuthenticated, loading } = useAuth()

  if (loading) {
    return <FullPageLoader />
  }

  if (isAuthenticated) {
    return <Navigate to="/admin/dashboard" replace />
  }

  return <Outlet />
}
