import { Outlet, useParams, useNavigate } from 'react-router-dom'
import Sidebar from '../features/chat/Sidebar'

export default function ChatLayout() {
  const { chatId } = useParams()
  const navigate = useNavigate()

  return (
    <div className="flex h-screen overflow-hidden bg-gray-900 text-gray-100">
      {/* Sidebar: always show on desktop, hide on mobile when in chat */}
      <div className={`${chatId ? 'hidden md:flex' : 'flex'} flex-col`}>
        <Sidebar />
      </div>

      {/* Main chat area */}
      <main className="flex flex-1 flex-col overflow-hidden relative">
        {/* Mobile back button */}
        {chatId && (
          <button
            onClick={() => navigate('/')}
            className="md:hidden absolute top-3 left-3 z-20 w-8 h-8 flex items-center justify-center text-gray-400 hover:text-gray-200 bg-gray-800 rounded-lg"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M15 19l-7-7 7-7" />
            </svg>
          </button>
        )}
        <Outlet />
      </main>
    </div>
  )
}
