/**
 * Thin native WebSocket wrapper shared by every real-time page (control room,
 * student quiz screen, leaderboards). Feature phases attach their own event
 * handlers via `on(type, handler)` rather than opening separate sockets.
 *
 * Event contract (populated as each backend phase ships):
 *   team_joined, quiz_started, question_started, answer_submitted,
 *   question_ended, answer_revealed, leaderboard_updated, quiz_completed
 */
const WS_URL = import.meta.env.VITE_WS_URL

export const CONNECTION_STATUS = {
  IDLE: 'idle',
  CONNECTING: 'connecting',
  OPEN: 'open',
  CLOSED: 'closed',
  ERROR: 'error',
}

export function createEventSocket(eventId, { token } = {}) {
  let socket = null
  let status = CONNECTION_STATUS.IDLE
  const listeners = new Map()
  const statusListeners = new Set()

  function setStatus(next) {
    status = next
    statusListeners.forEach((cb) => cb(status))
  }

  function connect() {
    const query = token ? `?token=${encodeURIComponent(token)}` : ''
    socket = new WebSocket(`${WS_URL}/ws/events/${eventId}${query}`)
    setStatus(CONNECTION_STATUS.CONNECTING)

    socket.onopen = () => setStatus(CONNECTION_STATUS.OPEN)
    socket.onclose = () => setStatus(CONNECTION_STATUS.CLOSED)
    socket.onerror = () => setStatus(CONNECTION_STATUS.ERROR)
    socket.onmessage = (event) => {
      let payload
      try {
        payload = JSON.parse(event.data)
      } catch {
        return
      }
      const handlers = listeners.get(payload.type)
      handlers?.forEach((handler) => handler(payload.payload))
    }
  }

  function send(type, payload = {}) {
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type, payload }))
    }
  }

  function on(type, handler) {
    if (!listeners.has(type)) listeners.set(type, new Set())
    listeners.get(type).add(handler)
    return () => listeners.get(type)?.delete(handler)
  }

  function onStatusChange(handler) {
    statusListeners.add(handler)
    handler(status)
    return () => statusListeners.delete(handler)
  }

  function close() {
    socket?.close()
  }

  return { connect, send, on, onStatusChange, close, getStatus: () => status }
}
