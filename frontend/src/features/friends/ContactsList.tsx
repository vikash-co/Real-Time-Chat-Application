import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { friendsService } from '../../services/friends.service'
import { chatService } from '../../services/chat.service'
import { useFriendsStore } from '../../stores/friends.store'
import { useChatStore } from '../../stores/chat.store'

interface Props {
  onClose: () => void
}

export function ContactsList({ onClose }: Props) {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [loading, setLoading] = useState<string | null>(null) // userId being opened
  const setActiveChat = useChatStore((s) => s.setActiveChat)
  const setChats = useChatStore((s) => s.setChats)
  const cacheProfile = useChatStore((s) => s.cacheProfile)
  const setFriends = useFriendsStore((s) => s.setFriends)

  // Always fetch fresh — don't read from stale Zustand state
  const { data: friends = [], isLoading } = useQuery({
    queryKey: ['friends'],
    queryFn: () => friendsService.listFriends(),
    staleTime: 0,
  })

  // Keep stores in sync when query resolves (in an effect — never during render)
  useEffect(() => {
    if (friends.length > 0) {
      setFriends(friends)
      friends.forEach((f) =>
        cacheProfile({ id: f.id, username: f.username, display_name: f.display_name, avatar_key: f.avatar_key, status_text: f.status_text, last_seen_at: f.last_seen_at }),
      )
    }
  }, [friends, setFriends, cacheProfile])

  async function handleMessage(userId: string) {
    if (loading) return
    setLoading(userId)
    // Close modal immediately — feels instant
    onClose()
    const chat = await chatService.getOrCreateDirect(userId)
    setActiveChat(chat)
    navigate(`/chats/${chat.id}`)
    setLoading(null)
    // Refresh sidebar in background
    chatService.listChats().then((updated) => {
      setChats(updated.items)
      qc.invalidateQueries({ queryKey: ['chats'] })
    })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <div className="bg-gray-800 rounded-2xl p-6 w-full max-w-md shadow-xl max-h-[80vh] flex flex-col">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-100">Contacts</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-200 text-xl leading-none">
            ×
          </button>
        </div>

        <div className="overflow-y-auto flex-1 space-y-2">
          {isLoading && (
            <p className="text-sm text-gray-500 text-center py-8">Loading…</p>
          )}
          {!isLoading && friends.length === 0 && (
            <p className="text-sm text-gray-500 text-center py-8">
              No contacts yet. Add friends to start chatting.
            </p>
          )}
          {friends.map((user) => (
            <div
              key={user.id}
              className="flex items-center gap-3 bg-gray-700 rounded-xl px-4 py-3"
            >
              <div className="w-10 h-10 rounded-full bg-brand-500 flex items-center justify-center text-white font-bold shrink-0">
                {user.display_name.charAt(0).toUpperCase()}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-100 truncate">{user.display_name}</p>
                <p className="text-xs text-gray-400">@{user.username}</p>
              </div>
              <button
                onClick={() => handleMessage(user.id)}
                disabled={loading === user.id}
                className="px-3 py-1 text-xs rounded-lg bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white shrink-0"
              >
                {loading === user.id ? '…' : 'Message'}
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
