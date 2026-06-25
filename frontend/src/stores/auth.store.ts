import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { UserProfile } from '../types/api'
import { setTokens, clearTokens } from '../services/api-client'
import { wsClient } from '../websocket/ws-client'

interface AuthState {
  accessToken: string | null
  refreshToken: string | null
  user: UserProfile | null
  isAuthenticated: boolean
  login: (access: string, refresh: string, user: UserProfile) => void
  logout: () => void
  setUser: (user: UserProfile) => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      isAuthenticated: false,
      login(access, refresh, user) {
        setTokens(access, refresh)
        wsClient.connect(access)
        set({ accessToken: access, refreshToken: refresh, user, isAuthenticated: true })
      },
      logout() {
        clearTokens()
        wsClient.disconnect()
        set({ accessToken: null, refreshToken: null, user: null, isAuthenticated: false })
      },
      setUser(user) {
        set({ user })
      },
    }),
    {
      name: 'auth',
      partialize: (s) => ({
        accessToken: s.accessToken,
        refreshToken: s.refreshToken,
        user: s.user,
        isAuthenticated: s.isAuthenticated,
      }),
    },
  ),
)
