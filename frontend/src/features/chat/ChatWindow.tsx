import { useCallback, useEffect, useRef, useState } from 'react'
import { playSentSound } from '../../hooks/useNotificationSound'
import { useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { chatService, userService, type AttachmentInput } from '../../services/chat.service'
import { mediaUrl } from '../../services/api-client'
import { useChatStore } from '../../stores/chat.store'
import { useAuthStore } from '../../stores/auth.store'
import { wsClient } from '../../websocket/ws-client'
import { clsx } from 'clsx'
import { format, isToday, isYesterday } from 'date-fns'
import type { Message, ReactionSummary } from '../../types/api'
import type { WsSendMessage } from '../../types/ws'

// ── Date separator ────────────────────────────────────────────────────────────

function dateSeparatorLabel(date: Date): string {
  if (isToday(date)) return 'Today'
  if (isYesterday(date)) return 'Yesterday'
  return format(date, 'MMMM d, yyyy')
}

function shouldShowSeparator(prev: Message | undefined, curr: Message): boolean {
  if (!prev) return true
  const a = new Date(prev.created_at)
  const b = new Date(curr.created_at)
  return a.toDateString() !== b.toDateString()
}

function DateSeparator({ date }: { date: string }) {
  return (
    <div className="flex items-center gap-3 my-3 px-4">
      <div className="flex-1 h-px bg-gray-700/60" />
      <span className="text-xs text-gray-500 font-medium px-2 py-1 bg-gray-800 rounded-full">
        {dateSeparatorLabel(new Date(date))}
      </span>
      <div className="flex-1 h-px bg-gray-700/60" />
    </div>
  )
}

// ── Tick icons ────────────────────────────────────────────────────────────────

function Ticks({ status }: { status: Message['receipt_status'] }) {
  const cls = status === 'read' ? 'text-sky-400' : 'text-gray-500'
  const double = status === 'delivered' || status === 'read'
  return (
    <span className={clsx('inline-flex items-center', cls)} title={status ?? 'sent'}>
      <svg className="w-3.5 h-3.5" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M1 8l4 4 9-9" />
      </svg>
      {double && (
        <svg className="w-3.5 h-3.5 -ml-2" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M1 8l4 4 9-9" />
        </svg>
      )}
    </span>
  )
}

// ── Reactions strip ───────────────────────────────────────────────────────────

function ReactionsStrip({
  reactions,
  myId,
  onToggle,
}: {
  reactions: ReactionSummary[]
  myId: string
  onToggle: (emoji: string) => void
}) {
  if (!reactions || reactions.length === 0) return null
  return (
    <div className="flex flex-wrap gap-1 mt-1">
      {reactions.map((r) => {
        const isMine = r.user_ids.includes(myId)
        return (
          <button
            key={r.emoji}
            onClick={() => onToggle(r.emoji)}
            className={clsx(
              'flex items-center gap-1 text-xs px-2 py-0.5 rounded-full border transition',
              isMine
                ? 'bg-sky-500/20 border-sky-500/60 text-sky-300'
                : 'bg-gray-700/60 border-gray-600/60 text-gray-300 hover:bg-gray-600/60',
            )}
          >
            <span>{r.emoji}</span>
            <span className="font-medium">{r.count}</span>
          </button>
        )
      })}
    </div>
  )
}

// ── Reply preview (quoted bubble) ─────────────────────────────────────────────

function ReplyPreview({ msg, onCancel }: { msg: Message; onCancel: () => void }) {
  return (
    <div className="flex items-start gap-2 mx-4 mb-1 px-3 py-2 rounded-xl bg-gray-700/50 border-l-4 border-sky-500">
      <div className="flex-1 min-w-0">
        <p className="text-xs text-sky-400 font-medium mb-0.5">Replying</p>
        <p className="text-xs text-gray-300 truncate">{msg.body ?? '📎 Media'}</p>
      </div>
      <button onClick={onCancel} className="text-gray-400 hover:text-white mt-0.5 flex-shrink-0">
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>
    </div>
  )
}

// ── Context menu ──────────────────────────────────────────────────────────────

const QUICK_EMOJIS = ['👍', '❤️', '😂', '😮', '😢', '🙏']

interface CtxMenu {
  x: number
  y: number
  msg: Message
}

function MessageContextMenu({
  menu,
  isMe,
  onReact,
  onReply,
  onEdit,
  onPin,
  onForward,
  onStar,
  onCopy,
  onInfo,
  onDeleteForMe,
  onDeleteForEveryone,
  onClose,
}: {
  menu: CtxMenu
  isMe: boolean
  onReact: (msg: Message, emoji: string) => void
  onReply: (msg: Message) => void
  onEdit: (msg: Message) => void
  onPin: (msg: Message) => void
  onForward: (msg: Message) => void
  onStar: (msg: Message) => void
  onCopy: (msg: Message) => void
  onInfo: (msg: Message) => void
  onDeleteForMe: (msg: Message) => void
  onDeleteForEveryone: (msg: Message) => void
  onClose: () => void
}) {
  return (
    <>
      <div className="fixed inset-0 z-40" onClick={onClose} />
      <div
        className="fixed z-50 bg-gray-800 border border-gray-700 rounded-2xl shadow-2xl py-2 min-w-[200px] text-sm overflow-hidden"
        style={{ left: Math.min(menu.x, window.innerWidth - 220), top: Math.min(menu.y, window.innerHeight - 300) }}
      >
        {/* Quick reactions */}
        <div className="flex gap-1 px-3 py-2 border-b border-gray-700">
          {QUICK_EMOJIS.map((emoji) => (
            <button
              key={emoji}
              onClick={() => { onReact(menu.msg, emoji); onClose() }}
              className="text-xl hover:scale-125 transition-transform"
            >
              {emoji}
            </button>
          ))}
        </div>
        <button
          onClick={() => { onReply(menu.msg); onClose() }}
          className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-gray-200 flex items-center gap-3"
        >
          <svg className="w-4 h-4 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M3 10h10a8 8 0 018 8v2M3 10l6 6m-6-6l6-6" />
          </svg>
          Reply
        </button>
        {menu.msg.body && !menu.msg.deleted_at && (
          <button
            onClick={() => { onCopy(menu.msg); onClose() }}
            className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-gray-200 flex items-center gap-3"
          >
            <svg className="w-4 h-4 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
            </svg>
            Copy text
          </button>
        )}
        {!menu.msg.deleted_at && (
          <button
            onClick={() => { onPin(menu.msg); onClose() }}
            className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-amber-300 flex items-center gap-3"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
            </svg>
            Pin message
          </button>
        )}
        {!menu.msg.deleted_at && (
          <button
            onClick={() => { onForward(menu.msg); onClose() }}
            className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-gray-200 flex items-center gap-3"
          >
            <svg className="w-4 h-4 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M17 8l4 4m0 0l-4 4m4-4H3" />
            </svg>
            Forward
          </button>
        )}
        {isMe && !menu.msg.deleted_at && (
          <button
            onClick={() => { onInfo(menu.msg); onClose() }}
            className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-gray-200 flex items-center gap-3"
          >
            <svg className="w-4 h-4 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            Message info
          </button>
        )}
        {!menu.msg.deleted_at && (
          <button
            onClick={() => { onStar(menu.msg); onClose() }}
            className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-yellow-300 flex items-center gap-3"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
            </svg>
            Star message
          </button>
        )}
        {menu.msg.body && !menu.msg.deleted_at && (
          <button
            onClick={() => { navigator.clipboard.writeText(menu.msg.body ?? ''); onClose() }}
            className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-gray-200 flex items-center gap-3"
          >
            <svg className="w-4 h-4 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
            </svg>
            Copy text
          </button>
        )}
        {isMe && !menu.msg.deleted_at && (
          <button
            onClick={() => { onEdit(menu.msg); onClose() }}
            className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-gray-200 flex items-center gap-3"
          >
            <svg className="w-4 h-4 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
            </svg>
            Edit
          </button>
        )}
        <button
          onClick={() => { onDeleteForMe(menu.msg); onClose() }}
          className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-gray-300 flex items-center gap-3"
        >
          <svg className="w-4 h-4 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
          </svg>
          Delete for me
        </button>
        {isMe && !menu.msg.deleted_at && (
          <button
            onClick={() => { onDeleteForEveryone(menu.msg); onClose() }}
            className="w-full text-left px-4 py-2.5 hover:bg-gray-700 text-red-400 flex items-center gap-3"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
            </svg>
            Delete for everyone
          </button>
        )}
      </div>
    </>
  )
}

// ── Quoted reply in bubble ────────────────────────────────────────────────────

function QuotedReply({ messages, replyToId }: { messages: Message[]; replyToId: string }) {
  const quoted = messages.find((m) => m.id === replyToId)
  if (!quoted) return null
  return (
    <div className="mb-1.5 px-2 py-1 rounded-lg bg-black/20 border-l-2 border-sky-400 text-xs">
      <p className="text-sky-400 font-medium truncate">{quoted.deleted_at ? 'Deleted message' : (quoted.body ?? '📎 Media')}</p>
    </div>
  )
}

// ── Link renderer — makes URLs in text clickable without external fetches ────
const URL_REGEX = /https?:\/\/[^\s<>'"]+/g

function MessageText({ body, isMe }: { body: string; isMe: boolean }) {
  const parts: React.ReactNode[] = []
  let last = 0
  let match: RegExpExecArray | null
  URL_REGEX.lastIndex = 0
  while ((match = URL_REGEX.exec(body)) !== null) {
    if (match.index > last) parts.push(body.slice(last, match.index))
    const url = match[0]
    let host = url
    try { host = new URL(url).hostname.replace(/^www\./, '') } catch {}
    parts.push(
      <a
        key={match.index}
        href={url}
        target="_blank"
        rel="noopener noreferrer"
        onClick={(e) => e.stopPropagation()}
        className={clsx(
          'underline underline-offset-2 font-medium break-all',
          isMe ? 'text-white/90 hover:text-white' : 'text-brand-400 hover:text-brand-300'
        )}
        title={host}
      >
        {url}
      </a>
    )
    last = match.index + url.length
  }
  if (last < body.length) parts.push(body.slice(last))
  return <p className="whitespace-pre-wrap break-words">{parts}</p>
}

// ── Attachment renderer (image / video / audio / file) ────────────────────────

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`
  return `${(n / (1024 * 1024)).toFixed(1)} MB`
}

function AttachmentView({ att }: { att: Message['attachments'][number] }) {
  const url = mediaUrl(att.storage_key)
  const thumb = att.thumb_key ? mediaUrl(`thumb/${att.thumb_key.replace(/^thumb\//, '')}`) : url

  if (att.kind === 'image') {
    return (
      <a href={url} target="_blank" rel="noopener noreferrer" className="block">
        <img
          src={thumb}
          alt="image"
          loading="lazy"
          className="rounded-xl max-w-full max-h-72 object-cover cursor-zoom-in"
          style={{ width: att.width && att.width < 320 ? att.width : undefined }}
        />
      </a>
    )
  }

  if (att.kind === 'video') {
    return (
      <video
        src={url}
        controls
        preload="metadata"
        className="rounded-xl max-w-full max-h-72 bg-black"
      />
    )
  }

  if (att.kind === 'audio') {
    return <audio src={url} controls preload="metadata" className="w-56 max-w-full" />
  }

  // generic file → download card
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      download
      className="flex items-center gap-3 px-3 py-2 rounded-xl bg-black/20 hover:bg-black/30 transition min-w-[180px]"
    >
      <span className="w-9 h-9 rounded-lg bg-brand-500/30 flex items-center justify-center flex-shrink-0">
        <svg className="w-5 h-5 text-brand-200" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
      </span>
      <div className="min-w-0">
        <p className="text-sm truncate">{att.storage_key.split('/').pop()}</p>
        <p className="text-[11px] opacity-60">{formatBytes(att.size_bytes)} · tap to open</p>
      </div>
    </a>
  )
}

// ── Message bubble ────────────────────────────────────────────────────────────

function MessageBubble({
  msg,
  isMe,
  messages,
  myId,
  senderName,
  onContextMenu,
  onReact,
}: {
  msg: Message
  isMe: boolean
  messages: Message[]
  myId: string
  senderName?: string
  onContextMenu: (e: React.MouseEvent, msg: Message) => void
  onReact: (msg: Message, emoji: string) => void
}) {
  const isDeleted = !!msg.deleted_at || msg.deleted_for_me
  const isEdited = !!msg.edited_at && !isDeleted

  return (
    <div
      className={clsx('flex group', isMe ? 'justify-end' : 'justify-start')}
      onContextMenu={(e) => { e.preventDefault(); onContextMenu(e, msg) }}
    >
      <div className={clsx('max-w-[70%] flex flex-col', isMe ? 'items-end' : 'items-start')}>
        {senderName && !isMe && (
          <span className="text-[11px] font-semibold text-brand-400 px-1 mb-0.5">{senderName}</span>
        )}
        <div className={clsx('flex items-center gap-1', isMe ? 'flex-row' : 'flex-row-reverse')}>
          {/* Hover menu button — opens the same actions menu as right-click */}
          <button
            onClick={(e) => { e.stopPropagation(); onContextMenu(e, msg) }}
            title="Message actions"
            className="opacity-0 group-hover:opacity-100 transition w-7 h-7 flex-shrink-0 flex items-center justify-center rounded-full text-gray-400 hover:text-gray-100 hover:bg-gray-700/70"
          >
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
              <circle cx="12" cy="5" r="1.6" /><circle cx="12" cy="12" r="1.6" /><circle cx="12" cy="19" r="1.6" />
            </svg>
          </button>
        <div
          className={clsx(
            'relative rounded-2xl px-4 py-2.5 shadow-sm text-sm leading-relaxed cursor-pointer select-text',
            isMe
              ? 'rounded-br-sm bg-gradient-to-br from-brand-500 to-brand-600 text-white'
              : 'rounded-bl-sm bg-gray-750 text-gray-100 border border-gray-700/50',
          )}
        >
          {msg.reply_to_id && !isDeleted && (
            <QuotedReply messages={messages} replyToId={msg.reply_to_id} />
          )}
          {isDeleted ? (
            <span className="italic text-white/50 text-xs flex items-center gap-1.5">
              <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <circle cx="12" cy="12" r="10" /><path d="M4.93 4.93l14.14 14.14" />
              </svg>
              {msg.deleted_for_me && !msg.deleted_at ? 'You deleted this message' : 'This message was deleted'}
            </span>
          ) : (
            <>
              {msg.attachments && msg.attachments.length > 0 && (
                <div className="flex flex-col gap-1.5 mb-1">
                  {msg.attachments.map((att) => (
                    <AttachmentView key={att.id} att={att} />
                  ))}
                </div>
              )}
              {msg.body && <MessageText body={msg.body} isMe={isMe} />}
            </>
          )}
          <div className="mt-1 flex items-center justify-end gap-1 text-[10px] opacity-60">
            {isEdited && <span className="italic">edited</span>}
            <span>{format(new Date(msg.created_at), 'HH:mm')}</span>
            {isMe && !isDeleted && <Ticks status={msg.receipt_status} />}
          </div>
        </div>
        </div>
        {!isDeleted && (
          <ReactionsStrip
            reactions={msg.reactions ?? []}
            myId={myId}
            onToggle={(emoji) => onReact(msg, emoji)}
          />
        )}
      </div>
    </div>
  )
}

// ── Typing indicator ──────────────────────────────────────────────────────────

function TypingIndicator({ names }: { names: string[] }) {
  if (names.length === 0) return <div className="h-6" />
  const label = names.length === 1 ? `${names[0]} is typing…` : `${names.join(', ')} are typing…`
  return (
    <div className="px-4 pb-1 flex items-center gap-2 text-xs text-gray-400">
      <span className="flex gap-0.5">
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            className="inline-block w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce"
            style={{ animationDelay: `${i * 0.15}s` }}
          />
        ))}
      </span>
      <span>{label}</span>
    </div>
  )
}

// ── Emoji picker (simple) ─────────────────────────────────────────────────────

const EMOJI_CATEGORIES = {
  '😀': ['😀','😁','😂','🤣','😃','😄','😅','😆','😉','😊','😋','😎','😍','🥰','😘','🤗','🤔','😐','😑','😶','😏','😒','😞','😔','😟','😕','🙁','☹️','😣','😖','😫','😩','🥺','😢','😭','😤','😠','😡','🤬','🤯','😳','🥵','😱','😨','😰','😥','😓','🤫','🤭','🫡','🤥','😬','😶','😪','🤐','🥱','😴','😷','🤒','🤕'],
  '👍': ['👍','👎','👌','🤌','🤏','✌️','🤞','🤙','🤘','🤟','🤜','🤛','👊','✊','👏','🙌','🫶','👐','🤲','🙏','🫰','🫵','💪','🦾','🦿','👋','🤚','🖐️','✋','🖖'],
  '❤️': ['❤️','🧡','💛','💚','💙','💜','🖤','🤍','🤎','❤️‍🔥','💔','❣️','💕','💞','💓','💗','💖','💘','💝','💟','☮️','✌️','🕊️','🌈','⭐','🌟','✨','💫','🔥','💥','🎉','🎊','🎈','🎁'],
  '🐶': ['🐶','🐱','🐭','🐹','🐰','🦊','🐻','🐼','🐨','🐯','🦁','🐮','🐷','🐸','🐵','🙈','🙉','🙊','🐔','🐧','🐦','🐤','🦆','🦅','🦉','🦇','🐺','🐗','🐴','🦄'],
  '🍎': ['🍎','🍊','🍋','🍇','🍓','🫐','🍈','🍒','🍑','🥭','🍍','🥥','🥝','🍅','🍆','🥑','🥦','🥬','🥒','🌽','🌶️','🥕','🧅','🥔','🍠','🫘','🌰','🥜','🍞','🥐','🫓','🧀','🍳','🥚','🍗','🍖','🦴','🌮','🌯','🥙'],
  '⚽': ['⚽','🏀','🏈','⚾','🎾','🏐','🏉','🥏','🎱','🏓','🏸','🏒','🥅','⛳','🎯','🎿','🛷','🥌','🎽','🏋️','🤸','⛹️','🏊','🚴','🧘','🎮','🕹️','🎲','🎯'],
}

function EmojiPicker({ onSelect, onClose }: { onSelect: (e: string) => void; onClose: () => void }) {
  const [cat, setCat] = useState<keyof typeof EMOJI_CATEGORIES>('😀')
  const [search, setSearch] = useState('')
  const displayed = search
    ? Object.values(EMOJI_CATEGORIES).flat().filter((e) => e.includes(search))
    : EMOJI_CATEGORIES[cat]
  return (
    <>
      <div className="fixed inset-0 z-30" onClick={onClose} />
      <div className="absolute bottom-full left-0 mb-2 z-40 bg-gray-800 border border-gray-700 rounded-2xl shadow-2xl w-72">
        <div className="p-2 border-b border-gray-700">
          <input
            autoFocus
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search emoji…"
            className="w-full px-3 py-1.5 text-sm bg-gray-700/60 text-gray-100 placeholder-gray-500 rounded-lg outline-none"
            onClick={(e) => e.stopPropagation()}
          />
        </div>
        {!search && (
          <div className="flex gap-1 px-2 pt-2">
            {(Object.keys(EMOJI_CATEGORIES) as Array<keyof typeof EMOJI_CATEGORIES>).map((c) => (
              <button
                key={c}
                onClick={() => setCat(c)}
                className={clsx('text-lg w-8 h-8 rounded-lg transition', cat === c ? 'bg-brand-500/30' : 'hover:bg-gray-700')}
              >{c}</button>
            ))}
          </div>
        )}
        <div className="p-2 grid grid-cols-8 gap-0.5 max-h-48 overflow-y-auto">
          {displayed.map((emoji) => (
            <button
              key={emoji}
              onClick={() => { onSelect(emoji); onClose() }}
              className="text-xl w-8 h-8 flex items-center justify-center rounded-lg hover:bg-gray-700 transition"
            >
              {emoji}
            </button>
          ))}
        </div>
      </div>
    </>
  )
}

// ── Chat header ───────────────────────────────────────────────────────────────

function ChatHeader({
  chatTitle,
  typingNames,
  isOnline,
  memberCount,
  onSearchClick,
  onInfoClick,
  onClearChat,
  lastSeenAt,
  statusText,
}: {
  chatTitle: string
  typingNames: string[]
  isOnline: boolean
  memberCount: number
  onSearchClick: () => void
  onInfoClick?: () => void
  onClearChat?: () => void
  lastSeenAt?: string | null
  statusText?: string | null
}) {
  const initial = chatTitle[0]?.toUpperCase() ?? '?'

  const lastSeenLabel = (() => {
    if (isOnline) return 'Online'
    if (!lastSeenAt) return 'Offline'
    const d = new Date(lastSeenAt)
    const diff = (Date.now() - d.getTime()) / 1000
    if (diff < 60) return 'just now'
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`
    return `${Math.floor(diff / 86400)}d ago`
  })()

  return (
    <div className="flex items-center gap-3 px-4 py-3 border-b border-gray-700 bg-gray-850 backdrop-blur">
      <div className="relative flex-shrink-0">
        <div className="w-10 h-10 rounded-full bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center text-white font-bold text-sm">
          {initial}
        </div>
        {memberCount <= 2 && (
          <span
            className={clsx(
              'absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full border-2 border-gray-850',
              isOnline ? 'bg-emerald-400' : 'bg-gray-500',
            )}
          />
        )}
      </div>
      <div
        className={clsx('flex-1 min-w-0', onInfoClick && 'cursor-pointer')}
        onClick={onInfoClick}
      >
        <p className="font-semibold text-gray-100 truncate">{chatTitle}</p>
        <p className="text-xs text-gray-400 truncate">
          {typingNames.length > 0
            ? `${typingNames[0]} is typing…`
            : memberCount > 2
            ? `${memberCount} members · tap to manage`
            : statusText
            ? statusText
            : lastSeenLabel}
        </p>
      </div>
      <button
        onClick={onSearchClick}
        title="Search messages (Ctrl+K)"
        className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-gray-200 hover:bg-gray-700/60 transition"
      >
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
      </button>
      {onClearChat && (
        <button
          onClick={onClearChat}
          title="Clear chat (delete all messages for me)"
          className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-red-400 hover:bg-gray-700/60 transition"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
          </svg>
        </button>
      )}
    </div>
  )
}

// ── Main ChatWindow ───────────────────────────────────────────────────────────

export default function ChatWindow() {
  const { chatId } = useParams<{ chatId: string }>()
  const me = useAuthStore((s) => s.user)
  const messages = useChatStore((s) => (chatId ? (s.messages[chatId] ?? []) : []))
  const chats = useChatStore((s) => s.chats)
  const typingUsers = useChatStore((s) => (chatId ? s.typingUsers[chatId] : undefined))
  const onlineUsers = useChatStore((s) => s.onlineUsers)
  const userProfiles = useChatStore((s) => s.userProfiles)
  const setMessages = useChatStore((s) => s.setMessages)
  const prependMessages = useChatStore((s) => s.prependMessages)
  const clearUnread = useChatStore((s) => s.clearUnread)
  const removeMessageForMe = useChatStore((s) => s.removeMessageForMe)
  const clearChatMessages = useChatStore((s) => s.clearChatMessages)
  const markMessageDeleted = useChatStore((s) => s.markMessageDeleted)
  const editMessageInStore = useChatStore((s) => s.editMessage)
  const setMessageReactions = useChatStore((s) => s.setMessageReactions)
  const pinnedMessageId = useChatStore((s) => chatId ? s.pinnedMessageIds[chatId] : null)
  const setPinnedMessage = useChatStore((s) => s.setPinnedMessage)
  const upsertChat = useChatStore((s) => s.upsertChat)

  const chat = chats.find((c) => c.id === chatId)

  const [body, setBody] = useState('')
  const [ctxMenu, setCtxMenu] = useState<CtxMenu | null>(null)
  const [replyTo, setReplyTo] = useState<Message | null>(null)
  const [editingMsg, setEditingMsg] = useState<Message | null>(null)
  const [showEmoji, setShowEmoji] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(false)
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [showScrollBtn, setShowScrollBtn] = useState(false)
  const [newMsgCount, setNewMsgCount] = useState(0)
  const [showSearch, setShowSearch] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<Message[] | null>(null)
  const [forwardMsg, setForwardMsg] = useState<Message | null>(null)
  const [infoMsg, setInfoMsg] = useState<Message | null>(null)
  const [msgReceipts, setMsgReceipts] = useState<Array<{user_id: string; status: string; at: string}> | null>(null)
  const [showGroupInfo, setShowGroupInfo] = useState(false)
  const [editGroupTitle, setEditGroupTitle] = useState('')
  const [searchLoading, setSearchLoading] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadPct, setUploadPct] = useState(0)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const bottomRef = useRef<HTMLDivElement>(null)
  const scrollRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const typingTimerRef = useRef<ReturnType<typeof setTimeout>>()

  // Fetch initial messages
  const { data } = useQuery({
    queryKey: ['messages', chatId],
    queryFn: () => chatService.listMessages(chatId!),
    enabled: !!chatId,
  })

  useEffect(() => {
    if (data?.items && chatId) {
      const reversed = [...data.items].reverse()
      setMessages(chatId, reversed)
      setHasMore(data.has_more)
      setNextCursor(data.next_cursor)
      clearUnread(chatId)
      setNewMsgCount(0)
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: 'instant' }), 50)
    }
  }, [data, chatId, setMessages, clearUnread])

  // Reset search when changing chats
  useEffect(() => {
    setShowSearch(false)
    setSearchQuery('')
    setSearchResults(null)
  }, [chatId])

  // Fetch profiles for group members not yet in cache
  useEffect(() => {
    if (!chat || chat.type !== 'group') return
    const unknown = chat.members
      .map((m) => m.user_id)
      .filter((id) => id !== me?.id && !userProfiles[id])
    unknown.forEach((uid) => {
      userService.getUser(uid)
        .then((p) => useChatStore.getState().cacheProfile({ id: p.id, username: p.username, display_name: p.display_name, avatar_key: p.avatar_key, status_text: p.status_text, last_seen_at: p.last_seen_at }))
        .catch(() => {})
    })
  }, [chat?.id, chat?.members.length]) // eslint-disable-line

  // Fetch initial presence for chat members (WS only sends *changes*, so the
  // initial online state must be pulled once when entering the chat).
  useEffect(() => {
    if (!chat) return
    const others = chat.members.map((m) => m.user_id).filter((id) => id !== me?.id)
    others.forEach((uid) => {
      userService.getPresence(uid)
        .then((p) => useChatStore.getState().setOnline(uid, p.is_online))
        .catch(() => {})
    })
  }, [chat?.id, chat?.members.length]) // eslint-disable-line

  // Load pinned messages when entering a chat
  useEffect(() => {
    if (!chatId) return
    chatService.listPinned(chatId).then((res) => {
      if (res.items.length > 0) {
        setPinnedMessage(chatId, res.items[0].id)
      } else {
        setPinnedMessage(chatId, null)
      }
    }).catch(() => {})
  }, [chatId, setPinnedMessage])

  const handleSearch = useCallback(async (q: string) => {
    if (!chatId || !q.trim()) { setSearchResults(null); return }
    setSearchLoading(true)
    try {
      const res = await chatService.searchMessages(chatId, q)
      setSearchResults([...res.items].reverse())
    } catch {
      setSearchResults([])
    } finally {
      setSearchLoading(false)
    }
  }, [chatId])

  // Keyboard shortcuts
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setShowSearch(false); setCtxMenu(null); setReplyTo(null); setEditingMsg(null); setShowEmoji(false)
      }
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault(); setShowSearch((s) => !s)
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [])

  // Auto-scroll on new messages (only if near bottom); show "N new messages" banner if scrolled up
  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
    if (distFromBottom < 150) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
      setNewMsgCount(0)
    } else {
      setNewMsgCount((n) => n + 1)
    }
  }, [messages.length])

  // Detect scroll for "scroll to bottom" button
  const handleScroll = useCallback(() => {
    const el = scrollRef.current
    if (!el) return
    const dist = el.scrollHeight - el.scrollTop - el.clientHeight
    setShowScrollBtn(dist > 300)
  }, [])

  // Load more on scroll to top
  const handleScrollTop = useCallback(async () => {
    const el = scrollRef.current
    if (!el || !hasMore || loadingMore || !chatId || !nextCursor) return
    if (el.scrollTop < 80) {
      setLoadingMore(true)
      const prevHeight = el.scrollHeight
      try {
        const result = await chatService.listMessages(chatId, nextCursor)
        const older = [...result.items].reverse()
        prependMessages(chatId, older)
        setHasMore(result.has_more)
        setNextCursor(result.next_cursor)
        requestAnimationFrame(() => {
          el.scrollTop = el.scrollHeight - prevHeight
        })
      } finally {
        setLoadingMore(false)
      }
    }
  }, [hasMore, loadingMore, chatId, nextCursor, prependMessages])

  const otherMember = chat?.type === 'direct'
    ? chat.members.find((m) => m.user_id !== me?.id)
    : null

  const isOtherOnline = otherMember ? onlineUsers.has(otherMember.user_id) : false

  const typingNames = Array.from(typingUsers ?? [])
    .filter((uid) => uid !== me?.id)
    .map((uid) => userProfiles[uid]?.display_name ?? 'Someone')

  const otherProfile = otherMember ? userProfiles[otherMember.user_id] : null
  const chatTitle =
    chat?.type === 'direct'
      ? (otherProfile?.display_name ?? otherProfile?.username ?? 'Direct chat')
      : chat?.title ?? 'Group'

  const send = useCallback(() => {
    const trimmed = body.trim()
    if (!trimmed || !chatId) return

    if (editingMsg) {
      chatService.editMessage(chatId, editingMsg.id, trimmed)
        .then((msg) => {
          editMessageInStore(chatId, msg.id, msg.body ?? '', msg.edited_at ?? '')
        })
        .catch(() => {})
      setEditingMsg(null)
    } else {
      const clientId = crypto.randomUUID()
      const payload: WsSendMessage = {
        chat_id: chatId,
        client_id: clientId,
        type: 'text',
        body: trimmed,
        reply_to_id: replyTo?.id,
      }
      wsClient.send('message.send', payload)
      playSentSound()
      setReplyTo(null)
    }
    setBody('')
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
  }, [body, chatId, editingMsg, replyTo, editMessageInStore])

  const handleFilesSelected = useCallback(async (files: FileList | null) => {
    if (!files || files.length === 0 || !chatId) return
    setUploading(true)
    setUploadPct(0)
    try {
      for (const file of Array.from(files)) {
        const result = await chatService.uploadFile(file, setUploadPct)
        const attachment: AttachmentInput = {
          kind: result.kind,
          storage_key: result.storage_key,
          mime_type: result.mime_type,
          size_bytes: result.size_bytes,
          thumb_key: result.thumb_key,
          width: result.width,
          height: result.height,
          duration_ms: result.duration_ms,
        }
        const clientId = crypto.randomUUID()
        // Send via REST (carries attachments). The message.created fan-out + the
        // server response both populate the store; we add it here for immediacy
        // and the client_id dedup in the store prevents duplicates.
        const msg = await chatService.sendMediaMessage(
          chatId, [attachment], body.trim() || undefined, clientId, replyTo?.id,
        )
        useChatStore.getState().addMessage(msg)
        useChatStore.getState().setLastMessage(chatId, msg)
        playSentSound()
      }
      setBody('')
      setReplyTo(null)
    } catch (err) {
      console.error('upload failed', err)
      window.alert('Upload failed. The file may be too large (max 25MB) or an unsupported type.')
    } finally {
      setUploading(false)
      setUploadPct(0)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }, [chatId, body, replyTo])

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
    if (e.key !== 'Enter' && chatId) {
      wsClient.send('typing.start', { chat_id: chatId })
      clearTimeout(typingTimerRef.current)
      typingTimerRef.current = setTimeout(() => {
        wsClient.send('typing.stop', { chat_id: chatId })
      }, 3000)
    }
    if (e.key === 'Escape') {
      setReplyTo(null)
      setEditingMsg(null)
    }
  }

  const handleTextareaChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setBody(e.target.value)
    e.target.style.height = 'auto'
    e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'
  }

  const handleContextMenu = (e: React.MouseEvent, msg: Message) => {
    setCtxMenu({ x: e.clientX, y: e.clientY, msg })
  }

  const handleDeleteForMe = async (msg: Message) => {
    if (!chatId) return
    try {
      await chatService.deleteMessage(chatId, msg.id, false)
      removeMessageForMe(chatId, msg.id)
    } catch {}
  }

  const handleDeleteForEveryone = async (msg: Message) => {
    if (!chatId) return
    try {
      await chatService.deleteMessage(chatId, msg.id, true)
      markMessageDeleted(chatId, msg.id)
    } catch {}
  }

  const handleClearChat = async () => {
    if (!chatId) return
    if (!window.confirm('Clear this chat? Messages will be removed for you only.')) return
    try {
      await chatService.clearChat(chatId)
      clearChatMessages(chatId)
    } catch {}
  }

  const handleReact = async (msg: Message, emoji: string) => {
    if (!chatId) return
    try {
      const reactions = await chatService.toggleReaction(chatId, msg.id, emoji)
      setMessageReactions(chatId, msg.id, reactions)
    } catch {}
  }

  const handleEdit = (msg: Message) => {
    setEditingMsg(msg)
    setReplyTo(null)
    setBody(msg.body ?? '')
    setTimeout(() => textareaRef.current?.focus(), 50)
  }

  const handlePin = async (msg: Message) => {
    if (!chatId) return
    try {
      await chatService.pinMessage(chatId, msg.id)
      setPinnedMessage(chatId, msg.id)
    } catch {}
  }

  const handleForward = (msg: Message) => setForwardMsg(msg)

  const handleStar = async (msg: Message) => {
    if (!chatId) return
    try { await chatService.starMessage(chatId, msg.id) } catch {}
  }

  const handleCopy = (msg: Message) => {
    if (msg.body) navigator.clipboard.writeText(msg.body).catch(() => {})
  }

  const handleInfo = async (msg: Message) => {
    if (!chatId) return
    setInfoMsg(msg)
    setMsgReceipts(null)
    try {
      const res = await fetch(`/api/v1/chats/${chatId}/messages/${msg.id}/receipts`, {
        headers: { Authorization: `Bearer ${useAuthStore.getState().accessToken}` },
      })
      if (res.ok) setMsgReceipts(await res.json())
    } catch {}
  }

  const doForward = async (targetChatId: string) => {
    if (!forwardMsg) return
    try {
      await chatService.sendMessage(targetChatId, forwardMsg.body ?? '', undefined, undefined)
    } catch {}
    setForwardMsg(null)
  }

  const handleReply = (msg: Message) => {
    setReplyTo(msg)
    setEditingMsg(null)
    setTimeout(() => textareaRef.current?.focus(), 50)
  }

  const handleEmojiSelect = (emoji: string) => {
    setBody((prev) => prev + emoji)
    textareaRef.current?.focus()
  }

  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      {/* Header */}
      {chat && (
        <ChatHeader
          chatTitle={chatTitle}
          typingNames={typingNames}
          isOnline={isOtherOnline}
          memberCount={chat.members.length}
          onSearchClick={() => setShowSearch((s) => !s)}
          onInfoClick={chat.type === 'group' ? () => { setEditGroupTitle(chat.title ?? ''); setShowGroupInfo(true) } : undefined}
          onClearChat={handleClearChat}
          lastSeenAt={otherProfile?.last_seen_at}
          statusText={otherProfile?.status_text}
        />
      )}

      {/* Pinned message banner */}
      {pinnedMessageId && (() => {
        const pinned = messages.find((m) => m.id === pinnedMessageId)
        return (
          <div className="flex items-center gap-2 px-4 py-2 bg-amber-500/10 border-b border-amber-500/30 text-sm">
            <svg className="w-3.5 h-3.5 text-amber-400 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
            </svg>
            <span className="text-amber-300 font-medium flex-shrink-0">Pinned:</span>
            <span className="text-gray-300 truncate flex-1">{pinned?.body ?? 'Message'}</span>
            <button
              onClick={() => chatId && chatService.unpinMessage(chatId, pinnedMessageId).then(() => setPinnedMessage(chatId!, null))}
              className="text-gray-500 hover:text-gray-300 flex-shrink-0"
              title="Unpin"
            >
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        )
      })()}

      {/* Search bar */}
      {showSearch && (
        <div className="px-4 py-2 border-b border-gray-700 bg-gray-800/80">
          <div className="relative flex items-center gap-2">
            <input
              autoFocus
              type="text"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value)
                if (e.target.value.length >= 2) handleSearch(e.target.value)
                else setSearchResults(null)
              }}
              onKeyDown={(e) => e.key === 'Escape' && setShowSearch(false)}
              placeholder="Search in conversation…"
              className="flex-1 px-4 py-2 text-sm bg-gray-700/60 text-gray-100 placeholder-gray-500 rounded-xl outline-none focus:ring-2 focus:ring-brand-500/50"
            />
            {searchLoading && (
              <div className="w-4 h-4 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
            )}
            {searchResults !== null && !searchLoading && (
              <span className="text-xs text-gray-400">{searchResults.length} result{searchResults.length !== 1 ? 's' : ''}</span>
            )}
            <button onClick={() => { setShowSearch(false); setSearchQuery(''); setSearchResults(null) }} className="text-gray-500 hover:text-gray-300">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
          {searchResults !== null && searchResults.length > 0 && (
            <div className="mt-2 max-h-48 overflow-y-auto space-y-1">
              {searchResults.map((m) => (
                <div key={m.id} className="px-3 py-2 rounded-lg bg-gray-700/40 text-sm text-gray-200 cursor-pointer hover:bg-gray-700/70 transition"
                  onClick={() => {
                    setShowSearch(false)
                    setSearchQuery('')
                    setSearchResults(null)
                  }}
                >
                  <p className="text-xs text-gray-500 mb-0.5">{format(new Date(m.created_at), 'MMM d, HH:mm')}</p>
                  <p className="truncate">{m.body}</p>
                </div>
              ))}
            </div>
          )}
          {searchResults !== null && searchResults.length === 0 && !searchLoading && searchQuery.length >= 2 && (
            <p className="mt-2 text-xs text-gray-500 text-center">No messages found</p>
          )}
        </div>
      )}

      {/* Messages area */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto px-3 py-2 space-y-1 scroll-smooth"
        onScroll={() => { handleScroll(); handleScrollTop() }}
      >
        {loadingMore && (
          <div className="flex justify-center py-2">
            <div className="w-5 h-5 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
          </div>
        )}

        {messages.map((msg, idx) => {
          const isMe = msg.sender_id === me?.id
          const isGroup = chat?.type === 'group'
          const senderName = isGroup && !isMe
            ? (userProfiles[msg.sender_id]?.display_name ?? userProfiles[msg.sender_id]?.username)
            : undefined
          return (
            <div key={msg.id}>
              {shouldShowSeparator(messages[idx - 1], msg) && (
                <DateSeparator date={msg.created_at} />
              )}
              <MessageBubble
                msg={msg}
                isMe={isMe}
                messages={messages}
                myId={me?.id ?? ''}
                senderName={senderName}
                onContextMenu={handleContextMenu}
                onReact={handleReact}
              />
            </div>
          )
        })}

        <TypingIndicator names={typingNames} />
        <div ref={bottomRef} />
      </div>

      {/* Scroll to bottom button with new message count */}
      {showScrollBtn && (
        <button
          onClick={() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }); setNewMsgCount(0) }}
          className="absolute bottom-24 right-6 bg-brand-500 hover:bg-brand-600 text-white rounded-full shadow-lg flex flex-col items-center justify-center transition z-20 overflow-hidden"
          style={{ minWidth: '40px', minHeight: '40px', padding: newMsgCount > 0 ? '4px 10px' : '0' }}
        >
          {newMsgCount > 0 && (
            <span className="text-[10px] font-bold leading-tight">{newMsgCount} new</span>
          )}
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
          </svg>
        </button>
      )}

      {/* Context menu */}
      {ctxMenu && (
        <MessageContextMenu
          menu={ctxMenu}
          isMe={ctxMenu.msg.sender_id === me?.id}
          onReact={handleReact}
          onReply={handleReply}
          onEdit={handleEdit}
          onPin={handlePin}
          onForward={handleForward}
          onStar={handleStar}
          onCopy={handleCopy}
          onInfo={handleInfo}
          onDeleteForMe={handleDeleteForMe}
          onDeleteForEveryone={handleDeleteForEveryone}
          onClose={() => setCtxMenu(null)}
        />
      )}

      {/* Input area */}
      <div className="border-t border-gray-700 bg-gray-800/95 backdrop-blur-sm">
        {/* Edit mode banner */}
        {editingMsg && (
          <div className="flex items-center gap-2 px-4 pt-2 pb-0">
            <div className="flex-1 px-3 py-1.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-300">
              <span className="font-medium">Editing message</span>
            </div>
            <button onClick={() => { setEditingMsg(null); setBody('') }} className="text-gray-400 hover:text-white">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        )}

        {/* Reply preview */}
        {replyTo && <ReplyPreview msg={replyTo} onCancel={() => setReplyTo(null)} />}

        <div className="flex items-end gap-2 px-3 py-2.5 relative">
          {/* Attach file button */}
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept="image/*,video/*,audio/*,.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.zip"
            className="hidden"
            onChange={(e) => handleFilesSelected(e.target.files)}
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            title="Attach photo, video or file"
            className="w-9 h-9 flex items-center justify-center text-gray-400 hover:text-gray-200 rounded-xl hover:bg-gray-700 transition disabled:opacity-40"
          >
            {uploading ? (
              <span className="text-[10px] font-semibold text-brand-300">{uploadPct}%</span>
            ) : (
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20 11.5" />
              </svg>
            )}
          </button>

          {/* Emoji button */}
          <div className="relative">
            <button
              onClick={() => setShowEmoji(!showEmoji)}
              className="w-9 h-9 flex items-center justify-center text-gray-400 hover:text-gray-200 rounded-xl hover:bg-gray-700 transition"
            >
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                <circle cx="12" cy="12" r="10" />
                <path strokeLinecap="round" d="M8 13s1.5 2 4 2 4-2 4-2" />
                <circle cx="9" cy="9.5" r="1" fill="currentColor" />
                <circle cx="15" cy="9.5" r="1" fill="currentColor" />
              </svg>
            </button>
            {showEmoji && (
              <EmojiPicker onSelect={handleEmojiSelect} onClose={() => setShowEmoji(false)} />
            )}
          </div>

          {/* Text input */}
          <textarea
            ref={textareaRef}
            rows={1}
            value={body}
            onChange={handleTextareaChange}
            onKeyDown={onKeyDown}
            placeholder={editingMsg ? 'Edit message…' : 'Type a message…'}
            className="flex-1 resize-none rounded-2xl bg-gray-700 px-4 py-2.5 text-sm text-white placeholder-gray-500 outline-none focus:ring-2 focus:ring-brand-500/60 max-h-[120px] leading-relaxed transition"
          />

          {/* Send button */}
          <button
            onClick={send}
            disabled={!body.trim()}
            className={clsx(
              'w-9 h-9 flex items-center justify-center rounded-xl text-white transition-all',
              body.trim()
                ? 'bg-brand-500 hover:bg-brand-600 shadow-lg shadow-brand-500/30 scale-100'
                : 'bg-gray-700 opacity-40 cursor-not-allowed',
            )}
          >
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
              <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z" />
            </svg>
          </button>
        </div>
      </div>

      {/* Group info modal */}
      {showGroupInfo && chat?.type === 'group' && (
        <div className="fixed inset-0 z-60 flex items-center justify-center bg-black/60 backdrop-blur-sm">
          <div className="bg-gray-800 border border-gray-700 rounded-2xl shadow-2xl w-80 overflow-hidden">
            <div className="flex items-center justify-between px-4 py-3 border-b border-gray-700">
              <span className="font-semibold text-gray-100">Group info</span>
              <button onClick={() => setShowGroupInfo(false)} className="text-gray-400 hover:text-white">
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
            <div className="p-4 space-y-4">
              <div>
                <label className="text-xs text-gray-400 mb-1 block">Group name</label>
                <div className="flex gap-2">
                  <input
                    value={editGroupTitle}
                    onChange={(e) => setEditGroupTitle(e.target.value)}
                    className="flex-1 px-3 py-2 text-sm bg-gray-700 text-gray-100 rounded-xl outline-none focus:ring-2 focus:ring-brand-500/50"
                    placeholder="Group name…"
                  />
                  <button
                    onClick={async () => {
                      if (!editGroupTitle.trim() || !chatId) return
                      try {
                        const updated = await chatService.updateGroup(chatId, editGroupTitle.trim())
                        upsertChat(updated)
                        setShowGroupInfo(false)
                      } catch {}
                    }}
                    className="px-3 py-2 bg-brand-500 hover:bg-brand-600 text-white text-sm rounded-xl font-medium"
                  >
                    Save
                  </button>
                </div>
              </div>
              <div>
                <p className="text-xs text-gray-400 mb-2">{chat.members.length} members</p>
                <div className="space-y-2 max-h-48 overflow-y-auto">
                  {chat.members.map((m) => {
                    const profile = userProfiles[m.user_id]
                    const name = profile?.display_name ?? profile?.username ?? m.user_id.slice(0, 8)
                    const isCurrentUser = m.user_id === me?.id
                    return (
                      <div key={m.id} className="flex items-center gap-2 px-2 py-1.5 rounded-lg">
                        <div className="w-7 h-7 rounded-full bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center text-white text-xs font-bold flex-shrink-0">
                          {name[0]?.toUpperCase()}
                        </div>
                        <span className="flex-1 text-sm text-gray-200 truncate">{name}</span>
                        <span className="text-[10px] text-gray-500">{m.role}</span>
                        {!isCurrentUser && me?.id === chat.created_by && (
                          <button
                            onClick={async () => {
                              if (!chatId) return
                              try {
                                await chatService.removeMember(chatId, m.user_id)
                                const updated = await chatService.getChat(chatId)
                                upsertChat(updated)
                              } catch {}
                            }}
                            className="text-red-400 hover:text-red-300 text-xs"
                          >
                            Remove
                          </button>
                        )}
                      </div>
                    )
                  })}
                </div>
              </div>
              <button
                onClick={async () => {
                  if (!chatId) return
                  try {
                    await chatService.removeMember(chatId, me!.id)
                    upsertChat({ ...chat, members: chat.members.filter((m) => m.user_id !== me!.id) })
                    setShowGroupInfo(false)
                  } catch {}
                }}
                className="w-full px-3 py-2 text-sm text-red-400 hover:text-red-300 hover:bg-red-500/10 rounded-xl text-left"
              >
                Leave group
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Forward modal */}
      {forwardMsg && (
        <div className="fixed inset-0 z-60 flex items-center justify-center bg-black/60 backdrop-blur-sm">
          <div className="bg-gray-800 border border-gray-700 rounded-2xl shadow-2xl w-80 max-h-[70vh] flex flex-col overflow-hidden">
            <div className="flex items-center justify-between px-4 py-3 border-b border-gray-700">
              <span className="font-semibold text-gray-100">Forward to…</span>
              <button onClick={() => setForwardMsg(null)} className="text-gray-400 hover:text-white">
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
            <div className="p-2 overflow-y-auto flex-1">
              {chats.filter((c) => c.id !== chatId).map((c) => (
                <button
                  key={c.id}
                  onClick={() => doForward(c.id)}
                  className="w-full text-left px-3 py-2.5 rounded-xl hover:bg-gray-700 text-gray-200 text-sm flex items-center gap-3"
                >
                  <div className="w-8 h-8 rounded-full bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center text-white font-bold text-xs flex-shrink-0">
                    {(c.title ?? 'D')[0].toUpperCase()}
                  </div>
                  <span className="truncate">{c.title ?? 'Direct message'}</span>
                </button>
              ))}
              {chats.filter((c) => c.id !== chatId).length === 0 && (
                <p className="text-gray-500 text-xs text-center py-4">No other chats to forward to</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Message info modal */}
      {infoMsg && (
        <div className="fixed inset-0 z-60 flex items-center justify-center bg-black/60 backdrop-blur-sm">
          <div className="bg-gray-800 border border-gray-700 rounded-2xl shadow-2xl w-72 overflow-hidden">
            <div className="flex items-center justify-between px-4 py-3 border-b border-gray-700">
              <span className="font-semibold text-gray-100">Message info</span>
              <button onClick={() => { setInfoMsg(null); setMsgReceipts(null) }} className="text-gray-400 hover:text-white">
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
            <div className="p-4 space-y-3">
              <div className="p-3 rounded-xl bg-gray-700/40 text-sm text-gray-200 max-h-24 overflow-y-auto">
                {infoMsg.body ?? '(media)'}
              </div>
              <p className="text-[10px] text-gray-500">Sent: {new Date(infoMsg.created_at).toLocaleString()}</p>
              {msgReceipts === null ? (
                <div className="flex justify-center py-2">
                  <div className="w-4 h-4 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
                </div>
              ) : msgReceipts.length === 0 ? (
                <p className="text-xs text-gray-500 text-center py-2">No receipts yet</p>
              ) : (
                <div className="space-y-2">
                  {msgReceipts.map((r) => (
                    <div key={r.user_id} className="flex items-center justify-between text-xs">
                      <span className="text-gray-300">{userProfiles[r.user_id]?.display_name ?? r.user_id.slice(0,8)}</span>
                      <span className={clsx('font-medium', r.status === 'read' ? 'text-brand-400' : 'text-gray-400')}>
                        {r.status === 'read' ? 'Read' : 'Delivered'} · {new Date(r.at).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
