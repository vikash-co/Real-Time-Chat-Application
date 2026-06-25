import client from './api-client'
import type { AttachmentKind, Chat, Message, PaginatedResponse, ReactionSummary, UserProfile } from '../types/api'

export interface UploadResult {
  storage_key: string
  thumb_key: string | null
  mime_type: string
  size_bytes: number
  kind: AttachmentKind
  width: number | null
  height: number | null
  duration_ms: number | null
  url: string
  thumb_url: string | null
}

export interface AttachmentInput {
  kind: AttachmentKind
  storage_key: string
  mime_type: string
  size_bytes: number
  thumb_key?: string | null
  width?: number | null
  height?: number | null
  duration_ms?: number | null
}

export const chatService = {
  async listChats(cursor?: string, limit = 30): Promise<PaginatedResponse<Chat>> {
    const { data } = await client.get<PaginatedResponse<Chat>>('/chats', {
      params: { cursor, limit },
    })
    return data
  },

  async getOrCreateDirect(target_user_id: string): Promise<Chat> {
    const { data } = await client.post<Chat>('/chats/direct', { target_user_id })
    return data
  },

  async createGroup(title: string, member_ids: string[]): Promise<Chat> {
    const { data } = await client.post<Chat>('/chats/group', { title, member_ids })
    return data
  },

  async getChat(chatId: string): Promise<Chat> {
    const { data } = await client.get<Chat>(`/chats/${chatId}`)
    return data
  },

  async listMessages(chatId: string, cursor?: string, limit = 30): Promise<PaginatedResponse<Message>> {
    const { data } = await client.get<PaginatedResponse<Message>>(`/chats/${chatId}/messages`, {
      params: { cursor, limit },
    })
    return data
  },

  async sendMessage(chatId: string, body: string, clientId?: string, replyToId?: string): Promise<Message> {
    const { data } = await client.post<Message>(`/chats/${chatId}/messages`, {
      type: 'text',
      body,
      client_id: clientId,
      reply_to_id: replyToId,
    })
    return data
  },

  async uploadFile(file: File, onProgress?: (pct: number) => void): Promise<UploadResult> {
    const form = new FormData()
    form.append('file', file)
    const { data } = await client.post<UploadResult>('/media', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        if (onProgress && e.total) onProgress(Math.round((e.loaded / e.total) * 100))
      },
    })
    return data
  },

  async sendMediaMessage(
    chatId: string,
    attachments: AttachmentInput[],
    body?: string,
    clientId?: string,
    replyToId?: string,
  ): Promise<Message> {
    const { data } = await client.post<Message>(`/chats/${chatId}/messages`, {
      type: 'media',
      body: body || null,
      client_id: clientId,
      reply_to_id: replyToId,
      attachments,
    })
    return data
  },

  async editMessage(chatId: string, messageId: string, body: string): Promise<Message> {
    const { data } = await client.patch<Message>(`/chats/${chatId}/messages/${messageId}`, { body })
    return data
  },

  async markRead(chatId: string, up_to_message_id: string): Promise<void> {
    await client.post(`/chats/${chatId}/read`, { up_to_message_id })
  },

  async deleteMessage(chatId: string, messageId: string, forEveryone: boolean): Promise<Message> {
    const { data } = await client.delete<Message>(
      `/chats/${chatId}/messages/${messageId}`,
      { params: { for_everyone: forEveryone } }
    )
    return data
  },

  async clearChat(chatId: string): Promise<number> {
    const { data } = await client.delete<{ cleared: number }>(`/chats/${chatId}/messages`)
    return data.cleared
  },

  async toggleReaction(chatId: string, messageId: string, emoji: string): Promise<ReactionSummary[]> {
    const { data } = await client.post<ReactionSummary[]>(
      `/chats/${chatId}/messages/${messageId}/reactions`,
      { emoji }
    )
    return data
  },

  async getReactions(chatId: string, messageId: string): Promise<ReactionSummary[]> {
    const { data } = await client.get<ReactionSummary[]>(
      `/chats/${chatId}/messages/${messageId}/reactions`
    )
    return data
  },

  async searchMessages(chatId: string, q: string, limit = 20): Promise<PaginatedResponse<Message>> {
    const { data } = await client.get<PaginatedResponse<Message>>(`/chats/${chatId}/search`, {
      params: { q, limit },
    })
    return data
  },

  async listPinned(chatId: string): Promise<PaginatedResponse<Message>> {
    const { data } = await client.get<PaginatedResponse<Message>>(`/chats/${chatId}/pinned`)
    return data
  },

  async pinMessage(chatId: string, messageId: string): Promise<void> {
    await client.post(`/chats/${chatId}/messages/${messageId}/pin`)
  },

  async unpinMessage(chatId: string, messageId: string): Promise<void> {
    await client.delete(`/chats/${chatId}/messages/${messageId}/pin`)
  },

  async listStarred(): Promise<PaginatedResponse<Message>> {
    const { data } = await client.get<PaginatedResponse<Message>>('/chats/starred')
    return data
  },

  async starMessage(chatId: string, messageId: string): Promise<void> {
    await client.post(`/chats/${chatId}/messages/${messageId}/star`)
  },

  async unstarMessage(chatId: string, messageId: string): Promise<void> {
    await client.delete(`/chats/${chatId}/messages/${messageId}/star`)
  },

  async updateGroup(chatId: string, title: string): Promise<Chat> {
    const { data } = await client.patch<Chat>(`/chats/${chatId}`, { title })
    return data
  },

  async addMember(chatId: string, userId: string): Promise<void> {
    await client.post(`/chats/${chatId}/members`, { user_id: userId })
  },

  async removeMember(chatId: string, userId: string): Promise<void> {
    await client.delete(`/chats/${chatId}/members/${userId}`)
  },
}

export const userService = {
  async getMe(): Promise<UserProfile> {
    const { data } = await client.get<UserProfile>('/users/me')
    return data
  },

  async updateMe(profile: { display_name?: string; status_text?: string }): Promise<UserProfile> {
    const { data } = await client.patch<UserProfile>('/users/me', profile)
    return data
  },

  async getUser(userId: string): Promise<UserProfile> {
    const { data } = await client.get<UserProfile>(`/users/${userId}`)
    return data
  },

  async getPresence(userId: string): Promise<{ user_id: string; is_online: boolean }> {
    const { data } = await client.get(`/users/${userId}/presence`)
    return data
  },

  async pingPresence(): Promise<void> {
    await client.post('/users/me/presence/ping')
  },
}
