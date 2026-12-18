import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import GoogleSignInButton from './GoogleSignInButton'
import { zodResolver } from '@hookform/resolvers/zod'
import {
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  Sparkles,
  UserPlus,
} from 'lucide-react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { toast } from 'sonner'

import { useAuth } from './auth-context-state'

const registerSchema = z
  .object({
    email: z.string().trim().email('Enter a valid email address'),
    password: z
      .string()
      .min(12, 'Password must contain at least 12 characters')
      .max(128, 'Password cannot exceed 128 characters'),
    confirmPassword: z.string().min(1, 'Confirm your password'),
  })
  .refine((values) => values.password === values.confirmPassword, {
    message: 'Passwords do not match',
    path: ['confirmPassword'],
  })

type RegisterFormValues = z.infer<typeof registerSchema>

export default function RegisterPage() {
  const { register: registerAccount } = useAuth()
  const navigate = useNavigate()

  const [showPassword, setShowPassword] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      email: '',
      password: '',
      confirmPassword: '',
    },
  })

  async function onSubmit(values: RegisterFormValues) {
    setIsSubmitting(true)

    try {
      await registerAccount({
        email: values.email.trim().toLowerCase(),
        password: values.password,
      })

      toast.success('Your AURA account has been created')
      navigate('/login', {
        replace: true,
        state: { email: values.email.trim().toLowerCase() },
      })
    } catch (error) {
      const status = (
        error as { response?: { status?: number } }
      )?.response?.status

      if (status === 409) {
        toast.error('An account with this email already exists')
      } else {
        toast.error('Unable to create your account. Please try again.')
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
        <Link to="/register" className="auth-brand">
          <span className="auth-brand-mark">
            <Sparkles size={22} />
          </span>
          <span>AURA<span className="auth-brand-light"> AI</span></span>
        </Link>

        <div className="auth-brand-content">
          <span className="auth-eyebrow">
            <span className="auth-status-dot" />
            START YOUR JOURNEY
          </span>

          <h1>
            Your work.
            <br />
            <span>Reimagined.</span>
          </h1>

          <p>
            Create your workspace and bring your documents, projects,
            tasks and AI knowledge assistant into one connected platform.
          </p>

          <div className="auth-feature-list">
            <div><Sparkles size={18} /> One intelligent workspace</div>
            <div><LockKeyhole size={18} /> Workspace-level data protection</div>
            <div><UserPlus size={18} /> Built for collaborative work</div>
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
            <span className="auth-form-eyebrow">GET STARTED</span>
            <h2>Create your account</h2>
            <p>Set up your account to start using AURA AI.</p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="auth-form">
            <div className="auth-field">
              <label htmlFor="register-email">Email address</label>
              <div className="auth-input-wrap">
                <Mail size={18} />
                <input
                  id="register-email"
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
              <label htmlFor="register-password">Password</label>
              <div className="auth-input-wrap">
                <LockKeyhole size={18} />
                <input
                  id="register-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  placeholder="At least 12 characters"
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

            <div className="auth-field">
              <label htmlFor="register-confirm-password">
                Confirm password
              </label>
              <div className="auth-input-wrap">
                <LockKeyhole size={18} />
                <input
                  id="register-confirm-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  placeholder="Re-enter your password"
                  {...register('confirmPassword')}
                />
              </div>
              {errors.confirmPassword && (
                <span className="auth-error">
                  {errors.confirmPassword.message}
                </span>
              )}
            </div>

            <button
              type="submit"
              className="auth-submit"
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Creating account...' : 'Create account'}
              {!isSubmitting && <span aria-hidden="true">â†’</span>}
            </button>
          </form>
          <GoogleSignInButton />

          <p className="auth-switch">
            Already have an account? <Link to="/login">Sign in</Link>
          </p>

          <div className="auth-security-note">
            <LockKeyhole size={16} />
            Your account is protected by secure authentication
          </div>
        </div>
      </section>
    </main>
  )
}
