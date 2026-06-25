// ── Shared API types (mirrors backend Phase 3 §A contracts) ──────────────────

export interface ApiError {
  code: string
  message: string
  details?: Record<string, unknown>
}

export interface PaginatedResponse<T> {
  items: T[]
  next_cursor: string | null
  has_more: boolean
}

// ── Auth ────────────────────────────────────────────────────────────────────

export interface UserOut {
  id: string
  username: string
  display_name: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: UserOut
}

export interface UserProfile {
  id: string
  username: string
  email: string
  display_name: string
  avatar_key: string | null
  status_text: string | null
  last_seen_at: string | null
  created_at: string
}

// ── Chat ────────────────────────────────────────────────────────────────────

export type ChatType = 'direct' | 'group'
export type MemberRole = 'admin' | 'member'
export type MessageType = 'text' | 'media' | 'system'
export type AttachmentKind = 'image' | 'video' | 'audio' | 'file'

export interface Member {
  id: string
  user_id: string
  chat_id: string
  role: MemberRole
  joined_at: string
}

export interface Chat {
  id: string
  type: ChatType
  title: string | null
  avatar_key: string | null
  created_by: string
  created_at: string
  unread_count: number
  members: Member[]
  last_message?: Message | null
}

export interface Attachment {
  id: string
  kind: AttachmentKind
  storage_key: string
  mime_type: string
  size_bytes: number
  thumb_key: string | null
  width: number | null
  height: number | null
  duration_ms: number | null
}

export type ReceiptStatus = 'delivered' | 'read'
export type FriendStatus = 'pending' | 'accepted' | 'rejected' | 'blocked'

export interface ReactionSummary {
  emoji: string
  count: number
  user_ids: string[]
}

export interface Message {
  id: string
  chat_id: string
  sender_id: string
  type: MessageType
  body: string | null
  reply_to_id: string | null
  reply_to?: Message | null
  edited_at: string | null
  deleted_at: string | null
  created_at: string
  client_id: string | null
  attachments: Attachment[]
  receipt_status: ReceiptStatus | null
  deleted_for_me: boolean
  reactions?: ReactionSummary[]
}

export interface FriendRequest {
  id: string
  from_user_id: string
  to_user_id: string
  from_username: string
  to_username: string
  from_display_name: string
  to_display_name: string
  status: FriendStatus
  created_at: string
  updated_at: string
}

export interface PresenceOut {
  user_id: string
  is_online: boolean
}
