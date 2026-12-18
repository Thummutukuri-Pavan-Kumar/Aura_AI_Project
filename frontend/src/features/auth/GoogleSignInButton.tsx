import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'

import { useAuth } from './auth-context-state'

const GOOGLE_SCRIPT_URL = 'https://accounts.google.com/gsi/client'

let googleScriptPromise: Promise<void> | null = null
let googleInitialized = false

let credentialHandler:
  | ((credential: string) => Promise<void>)
  | null = null

function loadGoogleIdentityServices(): Promise<void> {
  if (window.google?.accounts.id) {
    return Promise.resolve(undefined)
  }

  if (googleScriptPromise) {
    return googleScriptPromise
  }

  const loadPromise = new Promise<void>((resolve, reject) => {
    let script = document.querySelector<HTMLScriptElement>(
      'script[data-google-identity="true"]',
    )

    const handleLoad = () => {
      if (window.google?.accounts.id) {
        resolve(undefined)
      } else {
        reject(
          new Error('Google Identity Services failed to initialize.'),
        )
      }
    }

    const handleError = () => {
      reject(new Error('Unable to load Google Identity Services.'))
    }

    if (!script) {
      script = document.createElement('script')
      script.src = GOOGLE_SCRIPT_URL
      script.async = true
      script.defer = true
      script.dataset.googleIdentity = 'true'
    }

    script.addEventListener('load', handleLoad, { once: true })
    script.addEventListener('error', handleError, { once: true })

    if (!script.isConnected) {
      document.head.appendChild(script)
    }
  }).catch((error: unknown) => {
    googleScriptPromise = null
    throw error
  })

  googleScriptPromise = loadPromise

  return loadPromise
}


export default function GoogleSignInButton() {
  const containerRef = useRef<HTMLDivElement>(null)
  const isProcessingRef = useRef(false)

  const [isLoading, setIsLoading] = useState(true)

  const { loginWithGoogle } = useAuth()
  const navigate = useNavigate()

  const handleCredential = useCallback(
    async (credential: string) => {
      if (isProcessingRef.current) {
        return
      }

      isProcessingRef.current = true
      setIsLoading(true)

      try {
        await loginWithGoogle(credential)

        toast.success('Welcome to AURA AI')
        navigate('/', { replace: true })
      } catch (error) {
        const status = (
          error as { response?: { status?: number } }
        )?.response?.status

        if (status === 401) {
          toast.error('Google authentication failed. Please try again.')
        } else if (status === 403) {
          toast.error('This AURA account is inactive.')
        } else if (status === 409) {
          toast.error(
            'An account with this email already exists. Sign in using your existing method.',
          )
        } else if (status === 503) {
          toast.error('Google sign-in is not configured on the server.')
        } else {
          toast.error('Unable to sign in with Google. Please try again.')
        }
      } finally {
        isProcessingRef.current = false
        setIsLoading(false)
      }
    },
    [loginWithGoogle, navigate],
  )

  useEffect(() => {
    let isActive = true

    credentialHandler = handleCredential

    async function initializeGoogleButton() {
      try {
        await loadGoogleIdentityServices()

        if (!isActive || !containerRef.current || !window.google) {
          return
        }

        if (!googleInitialized) {
          window.google.accounts.id.initialize({
            client_id: import.meta.env.VITE_GOOGLE_CLIENT_ID,
            callback: (response) => {
              const handler = credentialHandler

              if (response.credential && handler) {
                void handler(response.credential)
              }
            },
          })

          googleInitialized = true
        }

        containerRef.current.replaceChildren()

        window.google.accounts.id.renderButton(
          containerRef.current,
          {
            type: 'standard',
            theme: 'outline',
            size: 'large',
            text: 'continue_with',
            shape: 'rectangular',
            width: 360,
            logo_alignment: 'left',
          },
        )

        setIsLoading(false)
      } catch {
        if (isActive) {
          setIsLoading(false)
          toast.error('Unable to load Google sign-in. Please refresh the page.')
        }
      }
    }

    void initializeGoogleButton()

    return () => {
      isActive = false

      if (credentialHandler === handleCredential) {
        credentialHandler = null
      }
    }
  }, [handleCredential])

  return (
    <div className="google-auth-section">
      <div className="auth-divider">
        <span>OR CONTINUE WITH</span>
      </div>

      <div
        ref={containerRef}
        className="google-signin-container"
        aria-busy={isLoading}
      />

      {isLoading && (
        <p className="google-auth-status">
          Preparing secure Google sign-in...
        </p>
      )}
    </div>
  )
}
