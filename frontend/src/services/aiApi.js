import apiClient from './apiClient'

export async function generateFromTopic({ topic, question_count, difficulty, question_type }) {
  const { data } = await apiClient.post('/ai/topic', {
    topic,
    question_count,
    difficulty,
    question_type,
  })
  return data
}

export async function generateFromDocument(file, { question_count, difficulty, question_type }) {
  const form = new FormData()
  form.append('file', file)
  form.append('question_count', question_count)
  form.append('difficulty', difficulty)
  form.append('question_type', question_type)
  const { data } = await apiClient.post('/ai/document', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function generateMixed(file, { topic, question_count, difficulty, question_type }) {
  const form = new FormData()
  form.append('file', file)
  form.append('topic', topic)
  form.append('question_count', question_count)
  form.append('difficulty', difficulty)
  form.append('question_type', question_type)
  const { data } = await apiClient.post('/ai/mixed', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function regenerate(payload) {
  const { data } = await apiClient.post('/ai/regenerate', payload)
  return data
}
