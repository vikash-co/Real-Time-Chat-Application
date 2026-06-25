import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Link, useNavigate } from 'react-router-dom'
import { authService } from '../services/auth.service'
import { useAuthStore } from '../stores/auth.store'
import { setTokens } from '../services/api-client'

const schema = z.object({
  // Auto-normalize: trim + lowercase so "Vikash" becomes "vikash" instead of erroring.
  username: z
    .string()
    .trim()
    .toLowerCase()
    .pipe(
      z
        .string()
        .min(2, 'At least 2 characters')
        .max(64)
        .regex(/^[a-z0-9_.-]+$/, 'Use letters, numbers, . _ - only'),
    ),
  email: z.string().trim().email('Enter a valid email'),
  display_name: z.string().trim().min(1, 'Required').max(128),
  password: z.string().min(8, 'At least 8 characters').max(128),
})
type Fields = z.infer<typeof schema>

const fieldConfig: { key: keyof Fields; label: string; type: string; placeholder: string }[] = [
  { key: 'username', label: 'Username', type: 'text', placeholder: 'your_username' },
  { key: 'display_name', label: 'Display Name', type: 'text', placeholder: 'Your Name' },
  { key: 'email', label: 'Email', type: 'email', placeholder: 'you@example.com' },
  { key: 'password', label: 'Password', type: 'password', placeholder: '••••••••' },
]

export default function RegisterPage() {
  const navigate = useNavigate()
  const login = useAuthStore((s) => s.login)
  const { register, handleSubmit, formState: { errors, isSubmitting }, setError } = useForm<Fields>({
    resolver: zodResolver(schema),
  })

  const onSubmit = async (data: Fields) => {
    const device = { name: navigator.userAgent.slice(0, 64), platform: 'web' }
    try {
      // 1. Create the account
      await authService.register({ ...data, device })
    } catch (e: any) {
      const status = e?.response?.status
      const serverMsg = e?.response?.data?.detail?.message as string | undefined
      if (status === 409) {
        // Pinpoint which field clashed so the user knows what to change
        if (serverMsg?.toLowerCase().includes('email')) {
          setError('email', { message: 'This email is already registered' })
        } else {
          setError('username', { message: 'This username is already taken' })
        }
      } else if (status === 422) {
        setError('root', { message: serverMsg ?? 'Please check the form fields and try again.' })
      } else {
        setError('root', { message: serverMsg ?? 'Could not reach the server. Is the backend running?' })
      }
      return
    }

    // 2. Account created — log straight in so the user isn't bounced to /login
    try {
      const resp = await authService.login({ username: data.username, password: data.password, device })
      setTokens(resp.access_token, resp.refresh_token)
      const me = await authService.getMe()
      login(resp.access_token, resp.refresh_token, me)
      navigate('/')
    } catch {
      // Registration succeeded but auto-login failed — send them to login to sign in manually
      navigate('/login')
    }
  }

  return (
    <div className="flex min-h-screen bg-gray-900">
      {/* Left panel */}
      <div className="hidden lg:flex lg:w-1/2 flex-col items-center justify-center p-12 bg-gradient-to-br from-gray-900 via-gray-850 to-gray-900 border-r border-gray-800">
        <div className="max-w-sm text-center">
          <div className="w-20 h-20 rounded-3xl bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center mx-auto mb-6 shadow-glow">
            <svg className="w-10 h-10 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
            </svg>
          </div>
          <h1 className="text-4xl font-bold text-white mb-3">Join Chatrix</h1>
          <p className="text-gray-400 text-lg leading-relaxed">
            Create your free account and start connecting with friends and colleagues instantly.
          </p>
        </div>
      </div>

      {/* Right panel */}
      <div className="flex flex-1 items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="lg:hidden flex items-center gap-3 mb-8">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-brand-500 to-emerald-600 flex items-center justify-center">
              <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
            </div>
            <span className="text-xl font-bold text-white">Chatrix</span>
          </div>

          <h2 className="text-2xl font-bold text-white mb-1">Create account</h2>
          <p className="text-gray-400 text-sm mb-6">It's free and takes less than a minute</p>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {fieldConfig.map(({ key, label, type, placeholder }) => (
              <div key={key}>
                <label className="text-xs font-medium text-gray-400 mb-1.5 block">{label}</label>
                <input
                  type={type}
                  {...register(key)}
                  placeholder={placeholder}
                  autoComplete={key === 'password' ? 'new-password' : key}
                  className="w-full rounded-xl bg-gray-800 border border-gray-700 px-4 py-3 text-white text-sm outline-none focus:ring-2 focus:ring-brand-500/60 focus:border-brand-500/50 placeholder-gray-600 transition"
                />
                {errors[key] && <p className="mt-1 text-xs text-red-400">{errors[key]?.message}</p>}
              </div>
            ))}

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
                  Creating account…
                </span>
              ) : 'Create Account'}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-gray-500">
            Already have an account?{' '}
            <Link to="/login" className="text-brand-400 hover:text-brand-300 font-medium transition">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}
