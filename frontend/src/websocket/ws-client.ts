/**
 * WebSocket client abstraction with automatic reconnect and event dispatch.
 * Never connects directly to a URL string in component code — use this module.
 */
import type { WsEnvelope } from '../types/ws'

type Handler = (data: unknown) => void

// Resolve the WebSocket host the same way as the HTTP client:
// explicit VITE_WS_URL wins; otherwise use the page's hostname on backend port 8000.
// This keeps WS working over localhost and over the LAN (e.g. 192.168.1.15).
function resolveWsBase(): string {
  const explicit = import.meta.env.VITE_WS_URL as string | undefined
  if (explicit) return explicit.replace(/\/$/, '')
  const host = typeof window !== 'undefined' ? window.location.hostname : 'localhost'
  const proto = typeof window !== 'undefined' && window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${host}:8000`
}

const WS_URL = resolveWsBase()
const RECONNECT_DELAYS = [1000, 2000, 5000, 10000, 30000]

class WsClient {
  private ws: WebSocket | null = null
  private handlers = new Map<string, Set<Handler>>()
  private retryCount = 0
  private token = ''
  private closed = false

  connect(token: string) {
    this.token = token
    this.closed = false
    this._open()
  }

  disconnect() {
    this.closed = true
    this.ws?.close()
    this.ws = null
  }

  send(type: string, data: unknown) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type, data }))
    }
  }

  on(type: string, handler: Handler) {
    if (!this.handlers.has(type)) this.handlers.set(type, new Set())
    this.handlers.get(type)!.add(handler)
    return () => this.handlers.get(type)?.delete(handler)
  }

  private _open() {
    const url = `${WS_URL}/ws?token=${this.token}`
    this.ws = new WebSocket(url)

    this.ws.onopen = () => {
      this.retryCount = 0
    }

    this.ws.onmessage = (ev) => {
      try {
        const envelope: WsEnvelope = JSON.parse(ev.data as string)
        const listeners = this.handlers.get(envelope.type)
        if (listeners) {
          for (const fn of listeners) fn(envelope.data)
        }
        // Wildcard listeners
        const all = this.handlers.get('*')
        if (all) for (const fn of all) fn(envelope)
      } catch {
        // ignore parse errors
      }
    }

    this.ws.onclose = () => {
      if (!this.closed) this._scheduleReconnect()
    }

    this.ws.onerror = () => {
      this.ws?.close()
    }
  }

  private _scheduleReconnect() {
    const delay = RECONNECT_DELAYS[Math.min(this.retryCount, RECONNECT_DELAYS.length - 1)]
    this.retryCount++
    setTimeout(() => {
      if (!this.closed) this._open()
    }, delay)
  }
}

export const wsClient = new WsClient()
