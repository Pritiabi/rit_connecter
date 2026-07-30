import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { AUTH_EXPIRED_EVENT } from '../services/apiClient'
import { fetchCurrentAdmin, loginAdmin, registerAdmin } from '../services/authApi'

const TOKEN_KEY = 'admin_token'
const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [admin, setAdmin] = useState(null)
  const [loading, setLoading] = useState(true) // true while the initial session-restore check runs

  const clearSession = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setAdmin(null)
  }, [])

  // Restore the logged-in admin after a page refresh by validating whatever
  // token is in localStorage against GET /auth/me.
  useEffect(() => {
    let cancelled = false

    async function restoreSession() {
      if (!localStorage.getItem(TOKEN_KEY)) {
        setLoading(false)
        return
      }
      try {
        const currentAdmin = await fetchCurrentAdmin()
        if (!cancelled) setAdmin(currentAdmin)
      } catch {
        if (!cancelled) clearSession()
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    restoreSession()
    return () => {
      cancelled = true
    }
  }, [clearSession])

  // If any request comes back 401 (expired/invalid token), drop the local
  // session immediately so protected routes redirect to login on next render.
  useEffect(() => {
    window.addEventListener(AUTH_EXPIRED_EVENT, clearSession)
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, clearSession)
  }, [clearSession])

  async function login(email, password) {
    const data = await loginAdmin({ email, password })
    localStorage.setItem(TOKEN_KEY, data.access_token)
    setAdmin(data.admin)
    return data.admin
  }

  async function register(name, email, password) {
    const data = await registerAdmin({ name, email, password })
    localStorage.setItem(TOKEN_KEY, data.access_token)
    setAdmin(data.admin)
    return data.admin
  }

  function logout() {
    clearSession()
  }

  const value = {
    admin,
    loading,
    isAuthenticated: Boolean(admin),
    login,
    register,
    logout,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
