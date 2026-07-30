import apiClient from './apiClient'

export async function createQuiz(eventId, payload) {
  const { data } = await apiClient.post(`/events/${eventId}/quiz`, payload)
  return data
}

export async function listEventQuizzes(eventId) {
  const { data } = await apiClient.get(`/events/${eventId}/quiz`)
  return data
}

export async function getQuiz(quizId) {
  const { data } = await apiClient.get(`/quiz/${quizId}`)
  return data
}

export async function updateQuiz(quizId, payload) {
  const { data } = await apiClient.put(`/quiz/${quizId}`, payload)
  return data
}

export async function deleteQuiz(quizId) {
  await apiClient.delete(`/quiz/${quizId}`)
}

export async function publishQuiz(quizId) {
  const { data } = await apiClient.post(`/quiz/${quizId}/publish`)
  return data
}

export async function unpublishQuiz(quizId) {
  const { data } = await apiClient.post(`/quiz/${quizId}/unpublish`)
  return data
}
