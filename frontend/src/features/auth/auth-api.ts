import { apiClient } from '../../lib/api/client'
import {
  clearAccessToken,
  setAccessToken,
} from './token-storage'

import type {
  AccessTokenResponse,
  LoginRequest,
  RegistrationRequest,
  RegistrationResponse,
  User,
  GoogleLoginRequest,
} from './types'

export async function register(
  payload: RegistrationRequest,
): Promise<RegistrationResponse> {
  const response = await apiClient.post<RegistrationResponse>(
    '/auth/register',
    payload,
  )

  return response.data
}

export async function login(
  payload: LoginRequest,
): Promise<AccessTokenResponse> {
  const response = await apiClient.post<AccessTokenResponse>(
    '/auth/login',
    payload,
  )

  setAccessToken(response.data.access_token)

  return response.data
}
export async function loginWithGoogle(
  payload: GoogleLoginRequest,
): Promise<AccessTokenResponse> {
  const response = await apiClient.post<AccessTokenResponse>(
    '/auth/google',
    payload,
  )

  setAccessToken(response.data.access_token)

  return response.data
}

export async function getCurrentUser(): Promise<User> {
  const response = await apiClient.get<User>('/auth/me')

  return response.data
}

export function logout(): void {
  clearAccessToken()
}