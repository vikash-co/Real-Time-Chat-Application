export default function EmptyChatPlaceholder() {
  return (
    <div className="flex flex-1 flex-col items-center justify-center p-8 text-center">
      <div className="relative mb-6">
        <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-brand-500/20 to-emerald-600/20 border border-brand-500/20 flex items-center justify-center">
          <svg
            className="w-12 h-12 text-brand-400"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={1.2}
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
            />
          </svg>
        </div>
        <div className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-brand-500/40 animate-pulse" />
        <div className="absolute -bottom-2 -left-2 w-3 h-3 rounded-full bg-emerald-500/30 animate-pulse" style={{ animationDelay: '0.5s' }} />
      </div>

      <h2 className="text-xl font-bold text-gray-200 mb-2">Start a conversation</h2>
      <p className="text-sm text-gray-500 max-w-xs leading-relaxed">
        Choose a chat from the sidebar, or add friends to start messaging.
      </p>

      <div className="mt-8 flex flex-col gap-3 text-left max-w-xs w-full">
        {[
          { icon: '⚡', title: 'Real-time messaging', desc: 'Messages delivered instantly via WebSocket' },
          { icon: '😊', title: 'Emoji reactions', desc: 'React to any message with quick emojis' },
          { icon: '📌', title: 'Pin messages', desc: 'Right-click any message to pin it' },
          { icon: '↩️', title: 'Reply & forward', desc: 'Reply in-thread or forward to other chats' },
          { icon: '🔍', title: 'Search (Ctrl+K)', desc: 'Search messages in any conversation' },
          { icon: '✏️', title: 'Edit & delete', desc: 'Fix mistakes after sending' },
        ].map(({ icon, title, desc }) => (
          <div key={title} className="flex items-center gap-3 p-3 rounded-xl bg-gray-800/50 border border-gray-700/50">
            <span className="text-lg w-6 text-center">{icon}</span>
            <div>
              <p className="text-xs font-medium text-gray-300">{title}</p>
              <p className="text-xs text-gray-500">{desc}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
