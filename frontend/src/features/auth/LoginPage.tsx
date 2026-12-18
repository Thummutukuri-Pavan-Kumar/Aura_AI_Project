import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { zodResolver } from '@hookform/resolvers/zod'
import { Eye, EyeOff, LockKeyhole, Mail, ShieldCheck, Sparkles } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { toast } from 'sonner'
import GoogleSignInButton from './GoogleSignInButton'
import { useAuth } from './auth-context-state'

const loginSchema = z.object({
  email: z.string().trim().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required').max(128),
})

type LoginFormValues = z.infer<typeof loginSchema>

interface LoginLocationState {
  email?: string
}

export default function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const locationState = location.state as LoginLocationState | null

  const [showPassword, setShowPassword] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: locationState?.email ?? '',
      password: '',
    },
  })

  async function onSubmit(values: LoginFormValues) {
    setIsSubmitting(true)

    try {
      await login({
        email: values.email.trim().toLowerCase(),
        password: values.password,
      })

      toast.success('Welcome back to AURA AI')
      navigate('/', { replace: true })
    } catch (error) {
      const status = (
        error as { response?: { status?: number } }
      )?.response?.status

      if (status === 401) {
        toast.error('Invalid email or password')
      } else {
        toast.error('Unable to sign in. Please try again.')
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-glow auth-glow-one" />
      <div className="auth-glow auth-glow-two" />

      <section className="auth-brand-panel">
        <Link to="/login" className="auth-brand">
          <span className="auth-brand-mark">
            <Sparkles size={22} />
          </span>
          <span>AURA<span className="auth-brand-light"> AI</span></span>
        </Link>

        <div className="auth-brand-content">
          <span className="auth-eyebrow">
            <span className="auth-status-dot" />
            YOUR INTELLIGENT WORKSPACE
          </span>

          <h1>
            Think smarter.
            <br />
            <span>Work beyond.</span>
          </h1>

          <p>
            Bring your knowledge, projects, documents and AI-powered
            productivity together in one secure workspace.
          </p>

          <div className="auth-feature-list">
            <div><ShieldCheck size={18} /> Secure workspace intelligence</div>
            <div><Sparkles size={18} /> AI-powered knowledge assistance</div>
            <div><LockKeyhole size={18} /> Your data, under your control</div>
          </div>
        </div>

        <p className="auth-brand-footer">
          AURA AI Â· Intelligent work, unified.
        </p>
      </section>

      <section className="auth-form-panel">
        <div className="auth-form-container">
          <div className="auth-mobile-brand">
            <span className="auth-brand-mark"><Sparkles size={20} /></span>
            AURA<span> AI</span>
          </div>

          <div className="auth-heading">
            <span className="auth-form-eyebrow">WELCOME BACK</span>
            <h2>Sign in to your account</h2>
            <p>Enter your credentials to access your workspace.</p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="auth-form">
            <div className="auth-field">
              <label htmlFor="login-email">Email address</label>
              <div className="auth-input-wrap">
                <Mail size={18} />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  placeholder="you@company.com"
                  {...register('email')}
                />
              </div>
              {errors.email && (
                <span className="auth-error">{errors.email.message}</span>
              )}
            </div>

            <div className="auth-field">
              <label htmlFor="login-password">Password</label>
              <div className="auth-input-wrap">
                <LockKeyhole size={18} />
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  {...register('password')}
                />
                <button
                  type="button"
                  className="auth-password-toggle"
                  onClick={() => setShowPassword((current) => !current)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
              {errors.password && (
                <span className="auth-error">{errors.password.message}</span>
              )}
            </div>

            <button
              type="submit"
              className="auth-submit"
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Signing in...' : 'Sign in to AURA'}
              {!isSubmitting && <span aria-hidden="true">â†’</span>}
            </button>
          </form>
          <GoogleSignInButton />

          <p className="auth-switch">
            Don't have an account? <Link to="/register">Create account</Link>
          </p>

          <div className="auth-security-note">
            <ShieldCheck size={16} />
            Protected by secure authentication
          </div>
        </div>
      </section>
    </main>
  )
}
