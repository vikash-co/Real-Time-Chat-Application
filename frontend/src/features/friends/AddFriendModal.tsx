import { useState } from 'react'
import { friendsService } from '../../services/friends.service'
import { useFriendsStore } from '../../stores/friends.store'

interface Props {
  onClose: () => void
}

export function AddFriendModal({ onClose }: Props) {
  const [username, setUsername] = useState('')
  const [status, setStatus] = useState<'idle' | 'loading' | 'sent' | 'error'>('idle')
  const [error, setError] = useState('')
  const setOutgoing = useFriendsStore((s) => s.setOutgoing)
  const outgoing = useFriendsStore((s) => s.outgoing)

  async function handleSend() {
    const trimmed = username.replace(/^@/, '').trim()
    if (!trimmed) return
    setStatus('loading')
    setError('')
    try {
      const req = await friendsService.sendRequest(trimmed)
      setOutgoing([req, ...outgoing])
      setStatus('sent')
    } catch (e: any) {
      setError(e?.response?.data?.detail?.message ?? 'Failed to send request')
      setStatus('error')
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <div className="bg-gray-800 rounded-2xl p-6 w-full max-w-sm shadow-xl">
        <h2 className="text-lg font-semibold text-gray-100 mb-4">Add Friend</h2>
        <p className="text-sm text-gray-400 mb-4">
          Enter their username to send a friend request.
        </p>

        {status === 'sent' ? (
          <div className="text-center py-4">
            <p className="text-green-400 font-medium">Friend request sent!</p>
            <button
              onClick={onClose}
              className="mt-4 px-4 py-2 rounded-lg bg-brand-500 hover:bg-brand-600 text-white text-sm"
            >
              Done
            </button>
          </div>
        ) : (
          <>
            <div className="flex items-center gap-2 mb-3">
              <span className="text-gray-400 text-sm">@</span>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                placeholder="username"
                className="flex-1 bg-gray-700 text-gray-100 rounded-lg px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-brand-500"
                autoFocus
              />
            </div>
            {error && <p className="text-red-400 text-xs mb-3">{error}</p>}
            <div className="flex gap-2 justify-end">
              <button
                onClick={onClose}
                className="px-4 py-2 rounded-lg text-sm text-gray-400 hover:text-gray-200"
              >
                Cancel
              </button>
              <button
                onClick={handleSend}
                disabled={status === 'loading' || !username.trim()}
                className="px-4 py-2 rounded-lg bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white text-sm"
              >
                {status === 'loading' ? 'Sending…' : 'Send Request'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
