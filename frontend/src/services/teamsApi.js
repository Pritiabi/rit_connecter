import apiClient from './apiClient'
import { getTeamToken } from './teamSession'

export async function registerTeam(joinCode, payload) {
  const { data } = await apiClient.post(`/events/by-code/${joinCode}/teams`, payload)
  return data
}

export async function fetchCurrentTeam() {
  const token = getTeamToken()
  const { data } = await apiClient.get('/teams/me', {
    headers: { Authorization: `Bearer ${token}` },
  })
  return data
}
