import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { useAuthStore } from '../stores/auth.store'
import { useWsEvents } from '../hooks/useWsEvents'
import { usePresencePing } from '../hooks/usePresencePing'
import { ToastContainer } from '../components/Toast'
import LoginPage from '../pages/LoginPage'
import RegisterPage from '../pages/RegisterPage'
import ChatLayout from '../layouts/ChatLayout'
import ChatWindow from '../features/chat/ChatWindow'
import EmptyChatPlaceholder from '../features/chat/EmptyChatPlaceholder'

function AuthenticatedApp() {
  useWsEvents()
  usePresencePing()

  return (
    <Routes>
      <Route path="/" element={<ChatLayout />}>
        <Route index element={<EmptyChatPlaceholder />} />
        <Route path="chats/:chatId" element={<ChatWindow />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)

  return (
    <BrowserRouter>
      {isAuthenticated ? (
        <AuthenticatedApp />
      ) : (
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      )}
      <ToastContainer />
    </BrowserRouter>
  )
}
