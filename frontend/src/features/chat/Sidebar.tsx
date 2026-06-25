import { useState, useEffect } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { chatService, userService } from '../../services/chat.service'
import { useChatStore } from '../../stores/chat.store'
import { useAuthStore } from '../../stores/auth.store'
import { useFriendsStore } from '../../stores/friends.store'
import { friendsService } from '../../services/friends.service'
import { clsx } from 'clsx'
import { formatDistanceToNow, format, isToday } from 'date-fns'
import type { Chat } from '../../types/api'
import { AddFriendModal } from '../friends/AddFriendModal'
import { FriendRequestsPanel } from '../friends/FriendRequestsPanel'
import { ContactsList } from '../friends/ContactsList'
import { CreateGroupModal } from '../friends/CreateGroupModal'
import { ProfileModal } from '../profile/ProfileModal'

function timeLabel(dateStr: string): string {
  const d = new Date(dateStr)
  if (isToday(d)) return format(d, 'HH:mm')
  return formatDistanceToNow(d, { addSuffix: false }).replace('about ', '')
}

function ChatItem({ chat }: { chat: Chat }) {
  const { chatId } = useParams()
  const isActive = chatId === chat.id
  const me = useAuthStore((s) => s.user)
  const onlineUsers = useChatStore((s) => s.onlineUsers)
  const userProfiles = useChatStore((s) => s.userProfiles)
  const cacheProfile = useChatStore((s) => s.cacheProfile)

  const otherMember = chat.type === 'direct'
    ? chat.members.find((m) => m.user_id !== me?.id)
    : null

  const otherProfile = otherMember ? userProfiles[otherMember.user_id] : null

  // Fetch profile + presence on demand if not yet cached
  useEffect(() => {
    if (!otherMember) return
    if (!otherProfile) {
      userService.getUser(otherMember.user_id)
        .then((p) => cacheProfile({ id: p.id, username: p.username, display_name: p.display_name, avatar_key: p.avatar_key, status_text: p.status_text, last_seen_at: p.last_seen_at }))
        .catch(() => {})
    }
    // Pull initial online state (WS only delivers later changes)
    userService.getPresence(otherMember.user_id)
      .then((p) => useChatStore.getState().setOnline(otherMember.user_id, p.is_online))
      .catch(() => {})
  }, [otherMember?.user_id]) // eslint-disable-line

  const displayName =
    chat.type === 'direct'
      ? (otherProfile?.display_name ?? otherProfile?.username ?? 'Direct chat')
      : (chat.title ?? 'Group')

  const initial = displayName[0]?.toUpperCase() ?? '?'
  const isOnline = otherMember ? onlineUsers.has(otherMember.user_id) : false
  const lastMsg = chat.last_message
  const lastPreview = lastMsg?.deleted_at
    ? 'Deleted message'
    : lastMsg?.body
    ? lastMsg.body.length > 35
      ? lastMsg.body.slice(0, 35) + '…'
      : lastMsg.body
    : lastMsg?.attachments?.length
    ? '📎 Media'
    : 'Say hi!'

  return (
    <Link
      to={`/chats/${chat.id}`}
      className={clsx(
        'flex items-center gap-3 px-3 py-3 rounded-xl mx-2 transition-all group',
        isActive
          ? 'bg-brand-500/15 border border-brand-500/20'
          : 'hover:bg-gray-700/50 border border-transparent',
      )}
    >
      {/* Avatar */}
      <div className="relative flex-shrink-0">
        <div className={clsx(
          'w-12 h-12 rounded-full flex items-center justify-center text-sm font-bold uppercase shadow',
          isActive ? 'bg-brand-500 text-white' : 'bg-gradient-to-br from-gray-600 to-gray-700 text-gray-300 group-hover:from-brand-600 group-hover:to-brand-700 group-hover:text-white transition-all',
        )}>
          {initial}
        </div>
        {chat.type === 'direct' && (
          <span
            className={clsx(
              'absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full border-2 border-gray-800 transition',
              isOnline ? 'bg-emerald-400' : 'bg-gray-500',
            )}
          />
        )}
        {chat.type === 'group' && (
          <span className="absolute -bottom-0.5 -right-0.5 w-4 h-4 rounded-full border-2 border-gray-800 bg-gray-600 flex items-center justify-center">
            <svg className="w-2.5 h-2.5 text-gray-300" fill="currentColor" viewBox="0 0 20 20">
              <path d="M13 6a3 3 0 11-6 0 3 3 0 016 0zM18 8a2 2 0 11-4 0 2 2 0 014 0zM2 8a2 2 0 114 0A2 2 0 012 8zm12.44 5.54A7.965 7.965 0 0118 16H2a8 8 0 015.56-7.54l.44-.2A5 5 0 0010 9a5 5 0 002-.46l.44.2z" />
            </svg>
          </span>
        )}
      </div>

      {/* Content */}
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between mb-0.5">
          <p className={clsx('truncate font-semibold text-sm', isActive ? 'text-brand-300' : 'text-gray-100')}>
            {displayName}
          </p>
          {lastMsg && (
            <span className="text-[10px] text-gray-500 flex-shrink-0 ml-2">
              {timeLabel(lastMsg.created_at)}
            </span>
          )}
        </div>
        <div className="flex items-center justify-between">
          <p className="text-xs text-gray-500 truncate">{lastPreview}</p>
          {chat.unread_count > 0 && (
            <span className="flex-shrink-0 ml-2 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-brand-500 text-[10px] font-bold text-white px-1">
              {chat.unread_count > 99 ? '99+' : chat.unread_count}
            </span>
          )}
        </div>
      </div>
    </Link>
  )
}

export default function Sidebar() {
  const [modal, setModal] = useState<'none' | 'add' | 'requests' | 'contacts' | 'group' | 'profile' | 'starred'>('none')
  const [search, setSearch] = useState('')
  const [mobileOpen, setMobileOpen] = useState(false)
  const { chatId } = useParams()

  const { data } = useQuery({
    queryKey: ['chats'],
    queryFn: () => chatService.listChats(),
    refetchInterval: 30_000,
  })

  const { data: incomingData } = useQuery({
    queryKey: ['friend-requests', 'incoming'],
    queryFn: () => friendsService.listIncoming(),
    refetchInterval: 30_000,
  })

  const setChats = useChatStore((s) => s.setChats)
  const cacheProfile = useChatStore((s) => s.cacheProfile)
  const userProfiles = useChatStore((s) => s.userProfiles)
  const chats = useChatStore((s) => s.chats)
  const logout = useAuthStore((s) => s.logout)
  const user = useAuthStore((s) => s.user)
  const { setIncoming, setFriends, incoming } = useFriendsStore()

  // Load friends to populate profile cache for display names
  const { data: friendsData } = useQuery({
    queryKey: ['friends'],
    queryFn: () => friendsService.listFriends(),
    staleTime: 60_000,
  })

  useEffect(() => {
    if (data?.items) setChats(data.items)
  }, [data, setChats])

  useEffect(() => {
    if (incomingData) setIncoming(incomingData)
  }, [incomingData])

  useEffect(() => {
    if (friendsData) {
      setFriends(friendsData)
      friendsData.forEach((f) => cacheProfile({ id: f.id, username: f.username, display_name: f.display_name, avatar_key: f.avatar_key }))
    }
  }, [friendsData, setFriends, cacheProfile])

  // Also cache current user
  useEffect(() => {
    if (user) cacheProfile({ id: user.id, username: user.username, display_name: user.display_name })
  }, [user, cacheProfile])

  const pendingCount = incoming.length

  const filteredChats = chats.filter((c) => {
    if (!search.trim()) return true
    const name = c.type === 'direct'
      ? (() => {
          const otherMemberId = c.members.find((m) => m.user_id !== user?.id)?.user_id
          return otherMemberId ? (userProfiles[otherMemberId]?.display_name ?? '') : ''
        })()
      : (c.title ?? '')
    return name.toLowerCase().includes(search.toLowerCase())
  })

  // Sort: unread first, then by last message time
  const sortedChats = [...filteredChats].sort((a, b) => {
    if (a.unread_count > 0 && b.unread_count === 0) return -1
    if (b.unread_count > 0 && a.unread_count === 0) return 1
    const ta = a.last_message?.created_at ?? a.created_at
    const tb = b.last_message?.created_at ?? b.created_at
    return new Date(tb).getTime() - new Date(ta).getTime()
  })

  return (
    <>
      {/* Mobile overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-30 bg-black/60 md:hidden" onClick={() => setMobileOpen(false)} />
      )}

      <aside
        className={clsx(
          'flex flex-col bg-gray-850 border-r border-gray-700/50 transition-all duration-300 z-40',
          // Desktop: always visible
          'md:relative md:w-72 md:flex',
          // Mobile: slide in
          mobileOpen
            ? 'fixed inset-y-0 left-0 w-72 flex'
            : 'fixed inset-y-0 left-0 -translate-x-full md:translate-x-0 w-72 flex',
        )}
        style={{ willChange: 'transform' }}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-4 border-b border-gray-700/50">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center">
              <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
            </div>
            <span className="font-bold text-white text-lg tracking-tight">Chatrix</span>
          </div>
          <div className="flex items-center gap-1">
            <button
              onClick={() => setModal('starred')}
              title="Starred messages"
              className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-yellow-300 hover:bg-gray-700 transition"
            >
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
              </svg>
            </button>
            <button
              onClick={() => setModal('add')}
              title="Add friend"
              className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-gray-200 hover:bg-gray-700 transition"
            >
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M18 9v3m0 0v3m0-3h3m-3 0h-3m-2-5a4 4 0 11-8 0 4 4 0 018 0zM3 20a6 6 0 0112 0v1H3v-1z" />
              </svg>
            </button>
            <button
              onClick={() => setModal('group')}
              title="New group"
              className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-gray-200 hover:bg-gray-700 transition"
            >
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
              </svg>
            </button>
            {pendingCount > 0 && (
              <button
                onClick={() => setModal('requests')}
                title="Friend requests"
                className="relative w-8 h-8 flex items-center justify-center rounded-lg text-amber-400 hover:bg-gray-700 transition"
              >
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
                </svg>
                <span className="absolute top-1 right-1 w-2 h-2 bg-red-500 rounded-full" />
              </button>
            )}
          </div>
        </div>

        {/* User info bar */}
        <button
          onClick={() => setModal('profile')}
          className="flex items-center gap-3 px-4 py-3 border-b border-gray-700/50 hover:bg-gray-700/30 transition text-left"
        >
          <div className="w-9 h-9 rounded-full bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center text-white font-bold text-sm flex-shrink-0">
            {user?.display_name[0]?.toUpperCase() ?? '?'}
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold text-gray-100 truncate">{user?.display_name}</p>
            <p className="text-xs text-gray-500 truncate">@{user?.username}</p>
          </div>
          <svg className="w-4 h-4 text-gray-500 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
          </svg>
        </button>

        {/* Search */}
        <div className="px-3 py-2 border-b border-gray-700/50">
          <div className="relative">
            <svg className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search chats…"
              className="w-full pl-9 pr-4 py-2 text-sm bg-gray-700/50 text-gray-200 placeholder-gray-500 rounded-xl outline-none focus:ring-2 focus:ring-brand-500/50 transition"
            />
          </div>
        </div>

        {/* Chat list */}
        <div className="flex-1 overflow-y-auto py-2">
          {sortedChats.map((c) => (
            <ChatItem key={c.id} chat={c} />
          ))}
          {sortedChats.length === 0 && (
            <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
              <div className="w-16 h-16 rounded-2xl bg-gray-700/50 flex items-center justify-center mb-3">
                <svg className="w-8 h-8 text-gray-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
                </svg>
              </div>
              <p className="text-sm text-gray-500">
                {search ? 'No chats match your search' : 'Add friends to start chatting'}
              </p>
              {!search && (
                <button
                  onClick={() => setModal('add')}
                  className="mt-3 text-xs text-brand-400 hover:text-brand-300 font-medium"
                >
                  + Add a friend
                </button>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="border-t border-gray-700/50 px-4 py-3 flex items-center justify-between">
          <button
            onClick={() => setModal('contacts')}
            className="text-xs text-gray-500 hover:text-gray-300 transition flex items-center gap-1.5"
          >
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
            </svg>
            Contacts
          </button>
          <button
            onClick={logout}
            className="text-xs text-gray-500 hover:text-red-400 transition flex items-center gap-1.5"
          >
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
            </svg>
            Sign out
          </button>
        </div>
      </aside>

      {/* Mobile toggle button */}
      {!chatId && (
        <button
          onClick={() => setMobileOpen(true)}
          className="fixed top-4 left-4 z-20 md:hidden w-10 h-10 bg-brand-500 text-white rounded-xl shadow-lg flex items-center justify-center"
        >
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>
      )}

      {modal === 'add' && <AddFriendModal onClose={() => setModal('none')} />}
      {modal === 'requests' && <FriendRequestsPanel onClose={() => setModal('none')} />}
      {modal === 'contacts' && <ContactsList onClose={() => setModal('none')} />}
      {modal === 'group' && <CreateGroupModal onClose={() => setModal('none')} />}
      {modal === 'profile' && <ProfileModal onClose={() => setModal('none')} />}
      {modal === 'starred' && <StarredMessagesPanel onClose={() => setModal('none')} />}
    </>
  )
}

function StarredMessagesPanel({ onClose }: { onClose: () => void }) {
  const [msgs, setMsgs] = useState<import('../../types/api').Message[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    chatService.listStarred()
      .then((r) => setMsgs(r.items))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <div className="bg-gray-800 border border-gray-700 rounded-2xl shadow-2xl w-80 max-h-[70vh] flex flex-col overflow-hidden">
        <div className="flex items-center justify-between px-4 py-3 border-b border-gray-700">
          <div className="flex items-center gap-2">
            <svg className="w-4 h-4 text-yellow-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
            </svg>
            <span className="font-semibold text-gray-100">Starred messages</span>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white">
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
        <div className="p-3 overflow-y-auto flex-1">
          {loading ? (
            <div className="flex justify-center py-6">
              <div className="w-5 h-5 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
            </div>
          ) : msgs.length === 0 ? (
            <p className="text-gray-500 text-xs text-center py-6">No starred messages yet.<br />Right-click any message to star it.</p>
          ) : (
            msgs.map((m) => (
              <div key={m.id} className="mb-2 p-3 rounded-xl bg-gray-700/50 border border-gray-600/30">
                <p className="text-gray-200 text-sm whitespace-pre-wrap break-words">{m.body ?? '(media)'}</p>
                <p className="text-gray-500 text-[10px] mt-1">{new Date(m.created_at).toLocaleString()}</p>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
