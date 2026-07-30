import apiClient from './apiClient'

export async function getEventHistory() {
  const { data } = await apiClient.get('/events/history')
  return data
}

export async function getEventAnalytics(eventId) {
  const { data } = await apiClient.get(`/events/${eventId}/analytics`)
  return data
}

export async function getTeamReport(eventId, teamId) {
  const { data } = await apiClient.get(`/events/${eventId}/teams/${teamId}`)
  return data
}

export async function getQuestionReport(eventId, questionId) {
  const { data } = await apiClient.get(`/events/${eventId}/questions/${questionId}`)
  return data
}

export const REPORT_KINDS = [
  { value: 'overall', label: 'Overall Event Report' },
  { value: 'leaderboard', label: 'Leaderboard' },
  { value: 'team_results', label: 'Team Results' },
  { value: 'question_analytics', label: 'Question Analytics' },
]

export async function fetchExportBlob(eventId, format, report) {
  const response = await apiClient.get(`/events/${eventId}/export/${format}`, {
    params: { report },
    responseType: 'blob',
  })
  return response.data
}

/** Triggers a browser download for a blob without navigating away from the
 * current page (a plain <a href> can't carry the Authorization header these
 * endpoints require, so the file has to be fetched first). */
export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
