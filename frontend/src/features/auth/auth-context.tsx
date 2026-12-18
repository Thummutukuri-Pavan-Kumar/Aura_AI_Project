
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from 'react'

import type { ReactNode } from 'react'

import { useQueryClient } from '@tanstack/react-query'

import {
  getCurrentUser,
  login as loginApi,
  loginWithGoogle as loginWithGoogleApi,
  logout as logoutApi,
  register as registerApi,
} from './auth-api'

import { getAccessToken } from './token-storage'

import {
  AuthContext,
} from './auth-context-state'

import type {
  AuthContextValue,
} from './auth-context-state'

import type {
  LoginRequest,
  RegistrationRequest,
  RegistrationResponse,
  User,
} from './types'

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({
  children,
}: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  const queryClient = useQueryClient()

  // Authenticate using Google and retrieve the current user.
  const loginWithGoogle = useCallback(
    async (credential: string): Promise<User> => {
      await loginWithGoogleApi({ credential })

      try {
        const currentUser = await getCurrentUser()

        setUser(currentUser)

        return currentUser
      } catch (error) {
        logoutApi()
        setUser(null)
        queryClient.clear()

        throw error
      }
    },
    [queryClient],
  )

  // Restore the existing authentication session.
  useEffect(() => {
    let isActive = true

    async function restoreSession() {
      const token = getAccessToken()

      if (!token) {
        if (isActive) {
          setIsLoading(false)
        }

        return
      }

      try {
        const currentUser = await getCurrentUser()

        if (isActive) {
          setUser(currentUser)
        }
      } catch {
        // An invalid or expired token cannot restore a session.
        logoutApi()
        queryClient.clear()

        if (isActive) {
          setUser(null)
        }
      } finally {
        if (isActive) {
          setIsLoading(false)
        }
      }
    }

    void restoreSession()

    return () => {
      isActive = false
    }
  }, [queryClient])

  // Authenticate using email and password.
  const login = useCallback(
    async (payload: LoginRequest): Promise<User> => {
      await loginApi(payload)

      try {
        const currentUser = await getCurrentUser()

        setUser(currentUser)

        return currentUser
      } catch (error) {
        logoutApi()
        setUser(null)
        queryClient.clear()

        throw error
      }
    },
    [queryClient],
  )

  // Register a new account.
  const register = useCallback(
    async (
      payload: RegistrationRequest,
    ): Promise<RegistrationResponse> => {
      return registerApi(payload)
    },
    [],
  )

  // Clear authentication and cached server data.
  const logout = useCallback(() => {
    logoutApi()
    setUser(null)
    queryClient.clear()
  }, [queryClient])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isAuthenticated: user !== null,
      login,
      loginWithGoogle,
      register,
      logout,
    }),
    [
      user,
      isLoading,
      login,
      loginWithGoogle,
      register,
      logout,
    ],
  )

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}
