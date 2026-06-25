import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { friendsService } from '../../services/friends.service'
import { chatService } from '../../services/chat.service'
import { useChatStore } from '../../stores/chat.store'
import { useNavigate } from 'react-router-dom'

interface Props {
  onClose: () => void
}

export function CreateGroupModal({ onClose }: Props) {
  const [title, setTitle] = useState('')
  const [selected, setSelected] = useState<string[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()
  const upsertChat = useChatStore((s) => s.upsertChat)

  const { data: friends } = useQuery({
    queryKey: ['friends'],
    queryFn: () => friendsService.listFriends(),
  })

  const toggle = (id: string) =>
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    )

  const handleCreate = async () => {
    if (!title.trim()) { setError('Group name is required'); return }
    if (selected.length === 0) { setError('Select at least one member'); return }
    setLoading(true)
    setError('')
    try {
      const chat = await chatService.createGroup(title.trim(), selected)
      upsertChat(chat)
      navigate(`/chats/${chat.id}`)
      onClose()
    } catch (e: any) {
      setError(e?.response?.data?.detail?.message ?? 'Failed to create group')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
      <div className="bg-gray-850 border border-gray-700 rounded-2xl p-6 w-full max-w-sm shadow-2xl">
        <div className="flex items-center justify-between mb-5">
          <h2 className="text-lg font-bold text-gray-100">New Group</h2>
          <button onClick={onClose} className="text-gray-500 hover:text-gray-300">
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div className="mb-4">
          <label className="text-xs text-gray-400 font-medium mb-1 block">Group Name</label>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Enter group name…"
            autoFocus
            className="w-full bg-gray-700 text-gray-100 rounded-xl px-4 py-2.5 text-sm outline-none focus:ring-2 focus:ring-brand-500/60 placeholder-gray-500"
          />
        </div>

        <div className="mb-4">
          <label className="text-xs text-gray-400 font-medium mb-2 block">Add Members</label>
          <div className="max-h-48 overflow-y-auto space-y-1">
            {friends?.map((f) => (
              <button
                key={f.id}
                onClick={() => toggle(f.id)}
                className="w-full flex items-center gap-3 px-3 py-2 rounded-xl hover:bg-gray-700 transition text-left"
              >
                <div className="w-8 h-8 rounded-full bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center text-white text-xs font-bold flex-shrink-0">
                  {f.display_name[0]?.toUpperCase()}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-gray-200 font-medium truncate">{f.display_name}</p>
                  <p className="text-xs text-gray-500 truncate">@{f.username}</p>
                </div>
                <div className={`w-5 h-5 rounded-full border-2 flex items-center justify-center transition ${
                  selected.includes(f.id)
                    ? 'border-brand-500 bg-brand-500'
                    : 'border-gray-600'
                }`}>
                  {selected.includes(f.id) && (
                    <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                    </svg>
                  )}
                </div>
              </button>
            ))}
            {!friends?.length && (
              <p className="text-sm text-gray-500 text-center py-4">No friends yet. Add some first!</p>
            )}
          </div>
        </div>

        {selected.length > 0 && (
          <p className="text-xs text-gray-500 mb-3">{selected.length} member{selected.length !== 1 ? 's' : ''} selected</p>
        )}

        {error && <p className="text-xs text-red-400 mb-3">{error}</p>}

        <div className="flex gap-2">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 rounded-xl text-sm text-gray-400 hover:text-gray-200 hover:bg-gray-700 transition"
          >
            Cancel
          </button>
          <button
            onClick={handleCreate}
            disabled={loading || !title.trim() || selected.length === 0}
            className="flex-1 py-2.5 rounded-xl text-sm font-semibold bg-brand-500 hover:bg-brand-600 text-white disabled:opacity-50 transition"
          >
            {loading ? 'Creating…' : 'Create Group'}
          </button>
        </div>
      </div>
    </div>
  )
}
