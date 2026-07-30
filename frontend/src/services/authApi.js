import apiClient from './apiClient'

export async function registerAdmin({ name, email, password }) {
  const { data } = await apiClient.post('/auth/register', { name, email, password })
  return data
}

export async function loginAdmin({ email, password }) {
  console.log('[authApi] POST /auth/login payload:', { email, password })
  const response = await apiClient.post('/auth/login', { email, password })
  console.log('[authApi] /auth/login response.status:', response.status)
  console.log('[authApi] /auth/login response.data:', response.data)
  return response.data
}

export async function fetchCurrentAdmin() {
  const { data } = await apiClient.get('/auth/me')
  return data
}
