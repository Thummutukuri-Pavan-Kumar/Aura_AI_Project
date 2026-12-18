import axios from 'axios'

import { clearAccessToken, getAccessToken } from '../../features/auth/token-storage'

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
    config.headers.set('Authorization', `Bearer ${accessToken}`)
  }

  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      const requestUrl = error.config?.url ?? ''

      const isPublicAuthRequest =
        requestUrl.endsWith('/auth/login') ||
        requestUrl.endsWith('/auth/register')

      if (!isPublicAuthRequest) {
        clearAccessToken()
      }
    }

    return Promise.reject(error)
  },
)