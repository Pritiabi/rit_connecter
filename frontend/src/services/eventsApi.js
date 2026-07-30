import apiClient from './apiClient'

export async function createEvent(payload) {
  const { data } = await apiClient.post('/events', payload)
  return data
}

export async function listEvents() {
  const { data } = await apiClient.get('/events')
  return data
}

export async function getEvent(eventId) {
  const { data } = await apiClient.get(`/events/${eventId}`)
  return data
}

export async function updateEvent(eventId, payload) {
  const { data } = await apiClient.patch(`/events/${eventId}`, payload)
  return data
}

export async function deleteEvent(eventId) {
  await apiClient.delete(`/events/${eventId}`)
}

export async function openRegistration(eventId) {
  const { data } = await apiClient.post(`/events/${eventId}/open-registration`)
  return data
}

export async function closeRegistration(eventId) {
  const { data } = await apiClient.post(`/events/${eventId}/close-registration`)
  return data
}

export async function getEventByCode(joinCode) {
  const { data } = await apiClient.get(`/events/by-code/${joinCode}`)
  return data
}

export async function listEventTeams(eventId) {
  const { data } = await apiClient.get(`/events/${eventId}/teams`)
  return data
}
