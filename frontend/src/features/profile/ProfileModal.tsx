import { useState } from 'react'
import { useAuthStore } from '../../stores/auth.store'
import { userService } from '../../services/chat.service'

interface Props {
  onClose: () => void
}

export function ProfileModal({ onClose }: Props) {
  const user = useAuthStore((s) => s.user)
  const setUser = useAuthStore((s) => s.setUser)
  const [displayName, setDisplayName] = useState(user?.display_name ?? '')
  const [statusText, setStatusText] = useState(user?.status_text ?? '')
  const [loading, setLoading] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')

  const handleSave = async () => {
    if (!displayName.trim()) { setError('Display name is required'); return }
    setLoading(true)
    setError('')
    try {
      const updated = await userService.updateMe({ display_name: displayName.trim(), status_text: statusText.trim() || undefined })
      setUser(updated)
      setSaved(true)
      setTimeout(() => { setSaved(false); }, 2000)
    } catch (e: any) {
      setError(e?.response?.data?.detail?.message ?? 'Failed to save')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
      <div className="bg-gray-850 border border-gray-700 rounded-2xl p-6 w-full max-w-sm shadow-2xl">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-bold text-gray-100">Profile</h2>
          <button onClick={onClose} className="text-gray-500 hover:text-gray-300">
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Avatar */}
        <div className="flex flex-col items-center mb-6">
          <div className="relative">
            <div className="w-20 h-20 rounded-full bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center text-white text-2xl font-bold shadow-lg">
              {user?.display_name[0]?.toUpperCase() ?? '?'}
            </div>
          </div>
          <p className="mt-2 text-sm text-gray-400">@{user?.username}</p>
        </div>

        <div className="space-y-4">
          <div>
            <label className="text-xs text-gray-400 font-medium block mb-1">Display Name</label>
            <input
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="w-full bg-gray-700 text-gray-100 rounded-xl px-4 py-2.5 text-sm outline-none focus:ring-2 focus:ring-brand-500/60 placeholder-gray-500"
              placeholder="Your name…"
            />
          </div>
          <div>
            <label className="text-xs text-gray-400 font-medium block mb-1">Status</label>
            <input
              value={statusText}
              onChange={(e) => setStatusText(e.target.value)}
              className="w-full bg-gray-700 text-gray-100 rounded-xl px-4 py-2.5 text-sm outline-none focus:ring-2 focus:ring-brand-500/60 placeholder-gray-500"
              placeholder="What's on your mind?"
              maxLength={255}
            />
          </div>
        </div>

        {error && <p className="text-xs text-red-400 mt-3">{error}</p>}
        {saved && <p className="text-xs text-emerald-400 mt-3">Saved successfully!</p>}

        <div className="flex gap-2 mt-5">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 rounded-xl text-sm text-gray-400 hover:text-gray-200 hover:bg-gray-700 transition"
          >
            Cancel
          </button>
          <button
            onClick={handleSave}
            disabled={loading}
            className="flex-1 py-2.5 rounded-xl text-sm font-semibold bg-brand-500 hover:bg-brand-600 text-white disabled:opacity-50 transition"
          >
            {loading ? 'Saving…' : 'Save Changes'}
          </button>
        </div>
      </div>
    </div>
  )
}
