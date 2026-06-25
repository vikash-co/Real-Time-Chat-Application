import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Link, useNavigate } from 'react-router-dom'
import { authService } from '../services/auth.service'
import { useAuthStore } from '../stores/auth.store'
import { setTokens } from '../services/api-client'

const schema = z.object({
  // Normalize so "Vikash" matches the stored lowercase "vikash".
  username: z.string().trim().toLowerCase().pipe(z.string().min(2, 'Username must be at least 2 characters')),
  password: z.string().min(8, 'Password must be at least 8 characters'),
})
type Fields = z.infer<typeof schema>

export default function LoginPage() {
  const login = useAuthStore((s) => s.login)
  const navigate = useNavigate()
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
    setError,
  } = useForm<Fields>({ resolver: zodResolver(schema) })

  const onSubmit = async (data: Fields) => {
    try {
      const resp = await authService.login({
        username: data.username,
        password: data.password,
        device: { name: navigator.userAgent.slice(0, 64), platform: 'web' },
      })
      setTokens(resp.access_token, resp.refresh_token)
      const me = await authService.getMe()
      login(resp.access_token, resp.refresh_token, me)
      navigate('/')
    } catch {
      setError('root', { message: 'Invalid username or password' })
    }
  }

  return (
    <div className="flex min-h-screen bg-gray-900">
      {/* Left panel — branding */}
      <div className="hidden lg:flex lg:w-1/2 flex-col items-center justify-center p-12 bg-gradient-to-br from-gray-900 via-gray-850 to-gray-900 border-r border-gray-800">
        <div className="max-w-sm text-center">
          <div className="w-20 h-20 rounded-3xl bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center mx-auto mb-6 shadow-glow">
            <svg className="w-10 h-10 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
            </svg>
          </div>
          <h1 className="text-4xl font-bold text-white mb-3 tracking-tight">Chatrix</h1>
          <p className="text-gray-400 text-lg leading-relaxed">
            The next-generation messaging platform. Fast, secure, and beautifully designed.
          </p>
          <div className="mt-8 flex flex-col gap-3">
            {[
              { icon: '⚡', text: 'Real-time messaging with zero latency' },
              { icon: '🔒', text: 'End-to-end encrypted conversations' },
              { icon: '📱', text: 'Available on all your devices' },
              { icon: '🎉', text: 'Reactions, replies, and rich media' },
            ].map(({ icon, text }) => (
              <div key={text} className="flex items-center gap-3 text-left">
                <span className="text-xl">{icon}</span>
                <span className="text-sm text-gray-400">{text}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Right panel — form */}
      <div className="flex flex-1 items-center justify-center p-6">
        <div className="w-full max-w-sm">
          {/* Mobile logo */}
          <div className="lg:hidden flex items-center gap-3 mb-8">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center">
              <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
            </div>
            <span className="text-xl font-bold text-white">Chatrix</span>
          </div>

          <h2 className="text-2xl font-bold text-white mb-1">Welcome back</h2>
          <p className="text-gray-400 text-sm mb-6">Sign in to continue your conversations</p>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="text-xs font-medium text-gray-400 mb-1.5 block">Username</label>
              <input
                {...register('username')}
                autoComplete="username"
                placeholder="your_username"
                className="w-full rounded-xl bg-gray-800 border border-gray-700 px-4 py-3 text-white text-sm outline-none focus:ring-2 focus:ring-brand-500/60 focus:border-brand-500/50 placeholder-gray-600 transition"
              />
              {errors.username && <p className="mt-1 text-xs text-red-400">{errors.username.message}</p>}
            </div>

            <div>
              <label className="text-xs font-medium text-gray-400 mb-1.5 block">Password</label>
              <input
                type="password"
                {...register('password')}
                autoComplete="current-password"
                placeholder="••••••••"
                className="w-full rounded-xl bg-gray-800 border border-gray-700 px-4 py-3 text-white text-sm outline-none focus:ring-2 focus:ring-brand-500/60 focus:border-brand-500/50 placeholder-gray-600 transition"
              />
              {errors.password && <p className="mt-1 text-xs text-red-400">{errors.password.message}</p>}
            </div>

            {errors.root && (
              <div className="flex items-center gap-2 px-3 py-2.5 bg-red-900/30 border border-red-500/30 rounded-xl">
                <svg className="w-4 h-4 text-red-400 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <p className="text-sm text-red-300">{errors.root.message}</p>
              </div>
            )}

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full rounded-xl bg-gradient-to-r from-brand-500 to-brand-600 py-3 text-sm font-semibold text-white transition hover:from-brand-600 hover:to-brand-700 disabled:opacity-60 shadow-glow-sm"
            >
              {isSubmitting ? (
                <span className="flex items-center justify-center gap-2">
                  <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  Signing in…
                </span>
              ) : 'Sign in'}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-gray-500">
            Don't have an account?{' '}
            <Link to="/register" className="text-brand-400 hover:text-brand-300 font-medium transition">
              Create one
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}
