// ── WebSocket event types (mirrors Phase 3 §B contracts) ────────────────────

export interface WsEnvelope<T = unknown> {
  v: 1
  type: string
  id: string
  ts: string
  data: T
}

// Client → Server
export interface WsSendMessage {
  chat_id: string
  client_id: string
  type: 'text' | 'media'
  body?: string
  reply_to_id?: string
}

export interface WsMarkRead {
  chat_id: string
  up_to_message_id: string
}

export interface WsTyping {
  chat_id: string
}

// Server → Client
export interface WsConnectionReady {
  user_id: string
  device_id: string
  server_time: string
}

export interface WsMessageCreated {
  id: string
  chat_id: string
  sender_id: string
  type: string
  body: string | null
  client_id: string | null
  created_at: string
  reply_to_id?: string | null
  attachments?: Array<{
    id: string
    kind: 'image' | 'video' | 'audio' | 'file'
    storage_key: string
    mime_type: string
    size_bytes: number
    thumb_key: string | null
    width: number | null
    height: number | null
    duration_ms: number | null
  }>
}

export interface WsTypingEvent {
  chat_id: string
  user_id: string
  state: 'start' | 'stop'
}

export interface WsPresenceUpdate {
  user_id: string
  status: 'online' | 'offline'
  last_seen_at: string | null
}

export interface WsMessageAck {
  client_id: string | null
  id: string
  chat_id: string
  created_at: string
}

export interface WsFriendRequestReceived {
  id: string
  from_user_id: string
}

export interface WsFriendRequestAccepted {
  id: string
  from_user_id: string
  to_user_id: string
}

export interface WsMessageDeleted {
  message_id: string
  chat_id: string
  for_everyone: boolean
}

export interface WsMessageRead {
  chat_id: string
  up_to_message_id: string
  user_id: string
}

export interface WsMessageEdited {
  id: string
  chat_id: string
  body: string
  edited_at: string
}

export interface WsMessageReaction {
  message_id: string
  chat_id: string
  reactions: Array<{ emoji: string; count: number; user_ids: string[] }>
}

export interface WsMessagePinned {
  chat_id: string
  message_id: string
}

export interface WsMessageUnpinned {
  chat_id: string
  message_id: string
}
