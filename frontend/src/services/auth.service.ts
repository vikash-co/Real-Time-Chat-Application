import client from './api-client'
import type { TokenResponse, UserProfile } from '../types/api'

export interface LoginPayload {
  username: string
  password: string
  device: { name: string; platform: string }
}

export interface RegisterPayload {
  username: string
  email: string
  password: string
  display_name: string
  device: { name: string; platform: string }
}

export const authService = {
  async login(payload: LoginPayload): Promise<TokenResponse> {
    const { data } = await client.post<TokenResponse>('/auth/login', payload)
    return data
  },
  async register(payload: RegisterPayload): Promise<{ id: string; username: string }> {
    const { data } = await client.post('/auth/register', payload)
    return data
  },
  async refresh(refresh_token: string): Promise<TokenResponse> {
    const { data } = await client.post<TokenResponse>('/auth/refresh', { refresh_token })
    return data
  },
  async logout(): Promise<void> {
    await client.post('/auth/logout')
  },
  async getMe(): Promise<UserProfile> {
    const { data } = await client.get<UserProfile>('/users/me')
    return data
  },
}
