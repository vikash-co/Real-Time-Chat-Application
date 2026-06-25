/**
 * Typed Axios-based API client.
 * All backend URLs come from env vars — no hardcoded strings.
 */
import axios, { type AxiosInstance, type AxiosRequestConfig } from 'axios'

// Resolve the backend host:
// 1. Explicit VITE_API_URL wins (production / custom setups).
// 2. Otherwise use the same hostname the page was loaded from, on the backend port 8000.
//    This makes it work over localhost AND over the LAN (e.g. http://192.168.1.15:5173).
function resolveApiBase(): string {
  const explicit = import.meta.env.VITE_API_URL as string | undefined
  if (explicit) return explicit.replace(/\/$/, '') + '/api/v1'
  const host = typeof window !== 'undefined' ? window.location.hostname : 'localhost'
  return `http://${host}:8000/api/v1`
}

const BASE_URL = resolveApiBase()

/** Origin of the backend API (without the /api/v1 suffix), for building media URLs. */
export const API_ORIGIN = BASE_URL.replace(/\/api\/v1$/, '')

/** Resolve a storage public_url (e.g. "/api/v1/media/<key>") to an absolute URL. */
export function mediaUrl(pathOrKey: string | null | undefined): string {
  if (!pathOrKey) return ''
  if (/^https?:\/\//.test(pathOrKey)) return pathOrKey
  if (pathOrKey.startsWith('/api/v1/')) return `${API_ORIGIN}${pathOrKey}`
  // bare storage key
  return `${API_ORIGIN}/api/v1/media/${pathOrKey}`
}

let _accessToken: string | null = null
let _refreshToken: string | null = null
let _onTokenRefreshed: ((token: string) => void) | null = null

export function setTokens(access: string, refresh: string) {
  _accessToken = access
  _refreshToken = refresh
}

export function clearTokens() {
  _accessToken = null
  _refreshToken = null
}

export function onTokenRefreshed(cb: (token: string) => void) {
  _onTokenRefreshed = cb
}

const client: AxiosInstance = axios.create({ baseURL: BASE_URL })

client.interceptors.request.use((config) => {
  if (_accessToken) {
    config.headers.Authorization = `Bearer ${_accessToken}`
  }
  return config
})

client.interceptors.response.use(
  (r) => r,
  async (error) => {
    const original = error.config as AxiosRequestConfig & { _retry?: boolean }
    if (error.response?.status === 401 && !original._retry && _refreshToken) {
      original._retry = true
      try {
        const { data } = await axios.post(`${BASE_URL}/auth/refresh`, {
          refresh_token: _refreshToken,
        })
        _accessToken = data.access_token
        _refreshToken = data.refresh_token
        _onTokenRefreshed?.(data.access_token)
        return client(original)
      } catch {
        clearTokens()
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  },
)

export default client
