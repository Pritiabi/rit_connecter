import apiClient from './apiClient'

export async function listQuizQuestions(quizId) {
  const { data } = await apiClient.get(`/quiz/${quizId}/questions`)
  return data
}

export async function createQuestion(quizId, payload) {
  const { data } = await apiClient.post(`/quiz/${quizId}/questions`, payload)
  return data
}

export async function updateQuestion(questionId, payload) {
  const { data } = await apiClient.put(`/questions/${questionId}`, payload)
  return data
}

export async function deleteQuestion(questionId) {
  await apiClient.delete(`/questions/${questionId}`)
}

export async function duplicateQuestion(questionId) {
  const { data } = await apiClient.post(`/questions/${questionId}/duplicate`)
  return data
}

export async function reorderQuestions(quizId, questionIds) {
  const { data } = await apiClient.patch('/questions/reorder', {
    quiz_id: quizId,
    question_ids: questionIds,
  })
  return data
}
