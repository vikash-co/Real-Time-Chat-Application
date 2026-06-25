/**
 * Periodically pings the server to keep the user's online presence alive.
 * Also handles page visibility changes gracefully.
 */
import { useEffect, useRef } from 'react'
import { userService } from '../services/chat.service'

const PING_INTERVAL = 60_000 // 60 seconds

export function usePresencePing() {
  const intervalRef = useRef<ReturnType<typeof setInterval>>()

  useEffect(() => {
    const ping = () => {
      userService.pingPresence().catch(() => {})
    }

    ping() // immediate on mount
    intervalRef.current = setInterval(ping, PING_INTERVAL)

    const handleVisibility = () => {
      if (!document.hidden) ping()
    }
    document.addEventListener('visibilitychange', handleVisibility)

    return () => {
      clearInterval(intervalRef.current)
      document.removeEventListener('visibilitychange', handleVisibility)
    }
  }, [])
}
