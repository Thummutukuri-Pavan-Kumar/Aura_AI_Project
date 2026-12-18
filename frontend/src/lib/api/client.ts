import axios from 'axios'

import {
  clearAccessToken,
  getAccessToken,
} from '../../features/auth/token-storage'

import {
  notifySessionExpired,
} from '../../features/auth/session-events'

const baseURL = import.meta.env.VITE_API_BASE_URL

if (!baseURL) {
  throw new Error(
    'VITE_API_BASE_URL is not configured. Check frontend/.env.local.',
  )
}

export const apiClient = axios.create({
  baseURL,
  timeout: 20_000,
  headers: {
    Accept: 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  const accessToken = getAccessToken()

  if (accessToken) {
    config.headers.set(
      'Authorization',
      `Bearer ${accessToken}`,
    )
  }

  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (
      !axios.isAxiosError(error) ||
      error.response?.status !== 401
    ) {
      return Promise.reject(error)
    }

    const requestUrl = error.config?.url ?? ''
    const requestPath = requestUrl.split('?')[0]

    const isPublicAuthRequest = [
      '/auth/login',
      '/auth/register',
      '/auth/google',
    ].some((path) => requestPath.endsWith(path))

    if (!isPublicAuthRequest) {
      const requestAuthorization =
        error.config?.headers?.get('Authorization')

      const currentToken = getAccessToken()

      const requestUsedCurrentToken =
        typeof requestAuthorization === 'string' &&
        requestAuthorization === `Bearer ${currentToken}`

      if (currentToken && requestUsedCurrentToken) {
        clearAccessToken()
        notifySessionExpired()
      }
    }

    return Promise.reject(error)
  },
)