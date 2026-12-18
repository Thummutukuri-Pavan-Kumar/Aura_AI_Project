
import { createContext, useContext } from 'react'

import type {
  LoginRequest,
  RegistrationRequest,
  RegistrationResponse,
  User,
} from './types'

export interface AuthContextValue {
  user: User | null
  isLoading: boolean
  isAuthenticated: boolean
  login: (payload: LoginRequest) => Promise<User>
  loginWithGoogle: (credential: string) => Promise<User>
  register: (
    payload: RegistrationRequest,
  ) => Promise<RegistrationResponse>
  logout: () => void
}

export const AuthContext = createContext<
  AuthContextValue | undefined
>(undefined)

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)

  if (!context) {
    throw new Error(
      'useAuth must be used inside an AuthProvider.',
    )
  }

  return context
}
