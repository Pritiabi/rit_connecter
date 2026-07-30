import apiClient from './apiClient'
import { getTeamToken } from './teamSession'

// --- Admin --------------------------------------------------------------

export async function getLeaderboard(sessionId) {
  const { data } = await apiClient.get(`/sessions/${sessionId}/leaderboard`)
  return data
}

export async function getDistribution(sessionId, questionId) {
  const { data } = await apiClient.get(`/sessions/${sessionId}/questions/${questionId}/distribution`)
  return data
}

export async function recalculateLeaderboard(sessionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/leaderboard/recalculate`)
  return data
}

export async function revealLeaderboard(sessionId, visible) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/leaderboard/reveal`, { visible })
  return data
}

export async function announceWinner(sessionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/winner/announce`)
  return data
}

// --- Student --------------------------------------------------------------

export async function getLeaderboardTop(sessionId, limit = 5) {
  const token = getTeamToken()
  const { data } = await apiClient.get(`/sessions/${sessionId}/leaderboard/top`, {
    params: { limit },
    headers: { Authorization: `Bearer ${token}` },
  })
  return data
}

export async function getMyRank(sessionId) {
  const token = getTeamToken()
  const { data } = await apiClient.get(`/sessions/${sessionId}/my-rank`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  return data
}
