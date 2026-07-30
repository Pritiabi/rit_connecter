import axios from 'axios'

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL

export const apiClient = axios.create({
  baseURL: `${BACKEND_URL}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
})

apiClient.interceptors.request.use((config) => {
  // Never override an Authorization header a caller set explicitly (e.g.
  // services/teamsApi.js attaching a team session token) — only fill it in
  // with the admin token when the caller didn't already decide.
  if (!config.headers.Authorization) {
    const token = localStorage.getItem('admin_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
  }
  return config
})

export const AUTH_EXPIRED_EVENT = 'admin-auth-expired'

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('admin_token')
      window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT))
    }
    return Promise.reject(error)
  },
)

/** Pulls a human-readable message out of a FastAPI error response. */
export function getErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
  return fallback
}

export default apiClient
