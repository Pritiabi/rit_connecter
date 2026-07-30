import { useEffect, useState } from 'react'

function remainingMs(closesAt, clockOffsetMs) {
  if (!closesAt) return 0
  const serverNow = Date.now() + clockOffsetMs
  return new Date(closesAt).getTime() - serverNow
}

/**
 * Countdown driven entirely by the server's `closes_at` timestamp — never
 * the browser's own timer. `clockOffsetMs` (server_time - local Date.now(),
 * computed once per fetch by the caller) corrects for client clock drift so
 * the displayed countdown always agrees with what the backend will actually
 * accept or reject.
 */
export function useCountdown(closesAt, clockOffsetMs = 0) {
  const [remaining, setRemaining] = useState(() => remainingMs(closesAt, clockOffsetMs))

  useEffect(() => {
    setRemaining(remainingMs(closesAt, clockOffsetMs))
    if (!closesAt) return undefined
    const interval = setInterval(() => setRemaining(remainingMs(closesAt, clockOffsetMs)), 250)
    return () => clearInterval(interval)
  }, [closesAt, clockOffsetMs])

  return Math.max(Math.ceil(remaining / 1000), 0)
}

export function clockOffsetFromServerTime(serverTime) {
  if (!serverTime) return 0
  return new Date(serverTime).getTime() - Date.now()
}
