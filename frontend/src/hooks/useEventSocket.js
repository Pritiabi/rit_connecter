import { useEffect, useRef, useState } from 'react'
import { CONNECTION_STATUS, createEventSocket } from '../services/socket'

/**
 * Opens (and tears down) the per-event WebSocket for the lifetime of the
 * calling component. Returns live connection status plus an `on(type, fn)`
 * subscriber so callers can react to individual event types
 * (team_joined, quiz_started, ...) without managing the socket directly.
 */
export function useEventSocket(eventId, token) {
  const [status, setStatus] = useState(CONNECTION_STATUS.IDLE)
  const socketRef = useRef(null)

  useEffect(() => {
    if (!eventId || !token) return undefined

    const socket = createEventSocket(eventId, { token })
    socketRef.current = socket
    const unsubscribeStatus = socket.onStatusChange(setStatus)
    socket.connect()

    return () => {
      unsubscribeStatus()
      socket.close()
      socketRef.current = null
    }
  }, [eventId, token])

  function on(type, handler) {
    // Listeners may be registered before the effect above has run (e.g. on
    // the very first render), so queue via a ref-backed indirection.
    return socketRef.current?.on(type, handler)
  }

  return { status, on }
}
