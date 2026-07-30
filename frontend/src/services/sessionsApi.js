import apiClient from './apiClient'
import { getTeamToken } from './teamSession'

// --- Admin --------------------------------------------------------------

export async function createSession(eventId, { quizId, mode }) {
  const { data } = await apiClient.post(`/events/${eventId}/sessions`, { quiz_id: quizId, mode: mode || null })
  return data
}

export async function getActiveSession(eventId) {
  const { data } = await apiClient.get(`/events/${eventId}/active-session`)
  return data
}

export async function getSession(sessionId) {
  const { data } = await apiClient.get(`/sessions/${sessionId}`)
  return data
}

export async function startSession(sessionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/start`)
  return data
}

export async function pauseSession(sessionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/pause`)
  return data
}

export async function resumeSession(sessionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/resume`)
  return data
}

export async function completeSession(sessionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/complete`)
  return data
}

export async function openNextQuestion(sessionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/questions/next`)
  return data
}

export async function reopenQuestion(sessionId, questionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/questions/${questionId}/open`)
  return data
}

export async function closeQuestion(sessionId, questionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/questions/${questionId}/close`)
  return data
}

export async function revealQuestion(sessionId, questionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/questions/${questionId}/reveal`)
  return data
}

export async function skipQuestion(sessionId, questionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/questions/${questionId}/skip`)
  return data
}

export async function showAllQuestions(sessionId) {
  const { data } = await apiClient.post(`/sessions/${sessionId}/show-all`)
  return data
}

export async function updateScoreSettings(sessionId, settings) {
  const { data } = await apiClient.patch(`/sessions/${sessionId}/score-settings`, settings)
  return data
}

export async function getAnswerSummary(sessionId, questionId) {
  const { data } = await apiClient.get(`/sessions/${sessionId}/questions/${questionId}/answer-summary`)
  return data
}

// --- Student --------------------------------------------------------------

export async function getMyLiveState() {
  const token = getTeamToken()
  const { data } = await apiClient.get('/teams/me/live-state', {
    headers: { Authorization: `Bearer ${token}` },
  })
  return data
}

export async function submitAnswer(sessionId, questionId, selectedOption) {
  const token = getTeamToken()
  const { data } = await apiClient.post(
    `/sessions/${sessionId}/questions/${questionId}/answers`,
    { selected_option: selectedOption },
    { headers: { Authorization: `Bearer ${token}` } },
  )
  return data
}

export async function getMyAnswer(sessionId, questionId) {
  const token = getTeamToken()
  const { data } = await apiClient.get(`/sessions/${sessionId}/questions/${questionId}/my-answer`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  return data
}

export async function getMyProgress(sessionId) {
  const token = getTeamToken()
  const { data } = await apiClient.get(`/sessions/${sessionId}/my-progress`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  return data
}
