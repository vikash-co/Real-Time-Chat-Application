import { create } from 'zustand'
import type { Chat, Message, ReactionSummary } from '../types/api'

interface UserProfileSlim {
  id: string
  username: string
  display_name: string
  avatar_key?: string | null
  status_text?: string | null
  last_seen_at?: string | null
}

interface ChatState {
  chats: Chat[]
  activeChat: Chat | null
  messages: Record<string, Message[]>
  typingUsers: Record<string, Set<string>>
  onlineUsers: Set<string>
  userProfiles: Record<string, UserProfileSlim>
  pinnedMessageIds: Record<string, string | null>
  setChats: (chats: Chat[]) => void
  cacheProfile: (profile: UserProfileSlim) => void
  upsertChat: (chat: Chat) => void
  setActiveChat: (chat: Chat | null) => void
  addMessage: (msg: Message) => void
  setMessages: (chatId: string, msgs: Message[]) => void
  prependMessages: (chatId: string, msgs: Message[]) => void
  updateMessage: (msg: Message) => void
  editMessage: (chatId: string, messageId: string, body: string, editedAt: string) => void
  removeMessageForMe: (chatId: string, messageId: string) => void
  clearChatMessages: (chatId: string) => void
  markMessageDeleted: (chatId: string, messageId: string) => void
  setMessageReactions: (chatId: string, messageId: string, reactions: ReactionSummary[]) => void
  setTyping: (chatId: string, userId: string, typing: boolean) => void
  incrementUnread: (chatId: string) => void
  clearUnread: (chatId: string) => void
  setOnline: (userId: string, online: boolean) => void
  setLastMessage: (chatId: string, msg: Message) => void
  markReadUpTo: (chatId: string, upToMessageId: string, readerId: string) => void
  setPinnedMessage: (chatId: string, messageId: string | null) => void
}

export const useChatStore = create<ChatState>((set) => ({
  chats: [],
  activeChat: null,
  messages: {},
  typingUsers: {},
  onlineUsers: new Set(),
  userProfiles: {},
  pinnedMessageIds: {},

  setChats: (chats) => set({ chats }),

  cacheProfile: (profile) =>
    set((s) => ({ userProfiles: { ...s.userProfiles, [profile.id]: profile } })),

  upsertChat: (chat) =>
    set((s) => {
      const idx = s.chats.findIndex((c) => c.id === chat.id)
      if (idx >= 0) {
        const updated = [...s.chats]
        updated[idx] = chat
        return { chats: updated }
      }
      return { chats: [chat, ...s.chats] }
    }),

  setActiveChat: (chat) => set({ activeChat: chat }),

  addMessage: (msg) =>
    set((s) => {
      const existing = s.messages[msg.chat_id] ?? []
      // Dedup by server id or optimistic client_id (covers REST-add + WS fan-out).
      const dupeIdx = existing.findIndex(
        (m) => m.id === msg.id || (!!msg.client_id && m.client_id === msg.client_id),
      )
      let next: Message[]
      if (dupeIdx >= 0) {
        next = existing.slice()
        // Prefer the version that has attachments / final id.
        next[dupeIdx] = { ...existing[dupeIdx], ...msg }
      } else {
        next = [...existing, msg]
      }
      return { messages: { ...s.messages, [msg.chat_id]: next } }
    }),

  setMessages: (chatId, msgs) =>
    set((s) => ({ messages: { ...s.messages, [chatId]: msgs } })),

  prependMessages: (chatId, msgs) =>
    set((s) => ({
      messages: {
        ...s.messages,
        [chatId]: [...msgs, ...(s.messages[chatId] ?? [])],
      },
    })),

  updateMessage: (msg) =>
    set((s) => ({
      messages: {
        ...s.messages,
        [msg.chat_id]: (s.messages[msg.chat_id] ?? []).map((m) =>
          m.id === msg.id ? msg : m
        ),
      },
    })),

  editMessage: (chatId, messageId, body, editedAt) =>
    set((s) => ({
      messages: {
        ...s.messages,
        [chatId]: (s.messages[chatId] ?? []).map((m) =>
          m.id === messageId ? { ...m, body, edited_at: editedAt } : m
        ),
      },
    })),

  removeMessageForMe: (chatId, messageId) =>
    set((s) => ({
      messages: {
        ...s.messages,
        [chatId]: (s.messages[chatId] ?? []).filter((m) => m.id !== messageId),
      },
    })),

  clearChatMessages: (chatId) =>
    set((s) => ({
      messages: { ...s.messages, [chatId]: [] },
    })),

  markMessageDeleted: (chatId, messageId) =>
    set((s) => ({
      messages: {
        ...s.messages,
        [chatId]: (s.messages[chatId] ?? []).map((m) =>
          m.id === messageId
            ? { ...m, deleted_at: new Date().toISOString(), body: null }
            : m
        ),
      },
    })),

  setMessageReactions: (chatId, messageId, reactions) =>
    set((s) => ({
      messages: {
        ...s.messages,
        [chatId]: (s.messages[chatId] ?? []).map((m) =>
          m.id === messageId ? { ...m, reactions } : m
        ),
      },
    })),

  setTyping: (chatId, userId, typing) =>
    set((s) => {
      const current = new Set(s.typingUsers[chatId] ?? [])
      if (typing) current.add(userId)
      else current.delete(userId)
      return { typingUsers: { ...s.typingUsers, [chatId]: current } }
    }),

  incrementUnread: (chatId) =>
    set((s) => ({
      chats: s.chats.map((c) =>
        c.id === chatId ? { ...c, unread_count: c.unread_count + 1 } : c,
      ),
    })),

  clearUnread: (chatId) =>
    set((s) => ({
      chats: s.chats.map((c) => (c.id === chatId ? { ...c, unread_count: 0 } : c)),
    })),

  setOnline: (userId, online) =>
    set((s) => {
      const next = new Set(s.onlineUsers)
      if (online) next.add(userId)
      else next.delete(userId)
      return { onlineUsers: next }
    }),

  setLastMessage: (chatId, msg) =>
    set((s) => ({
      chats: s.chats.map((c) =>
        c.id === chatId ? { ...c, last_message: msg } : c
      ),
    })),

  markReadUpTo: (chatId, upToMessageId, readerId) =>
    set((s) => {
      const msgs = s.messages[chatId]
      if (!msgs) return {}
      // Mark all messages up to upToMessageId as read from reader's perspective
      let found = false
      const updated = [...msgs].reverse().map((m) => {
        if (m.id === upToMessageId) found = true
        if (found && m.sender_id !== readerId) {
          return { ...m, receipt_status: 'read' as const }
        }
        return m
      }).reverse()
      return { messages: { ...s.messages, [chatId]: updated } }
    }),

  setPinnedMessage: (chatId, messageId) =>
    set((s) => ({ pinnedMessageIds: { ...s.pinnedMessageIds, [chatId]: messageId } })),
}))
