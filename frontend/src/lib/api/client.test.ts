
import axios, {
  type AxiosAdapter,
  type AxiosResponse,
  type InternalAxiosRequestConfig,
} from 'axios'
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from 'vitest'

import { apiClient } from './client'
import {
  clearAccessToken,
  getAccessToken,
  setAccessToken,
} from '../../features/auth/token-storage'
import {
  AUTH_SESSION_EXPIRED_EVENT,
} from '../../features/auth/session-events'

function createResponse(
  config: InternalAxiosRequestConfig,
  status = 200,
): AxiosResponse {
  return {
    data: { success: true },
    status,
    statusText: status === 200 ? 'OK' : 'Unauthorized',
    headers: {},
    config,
  }
}

function createAdapter(
  status = 200,
  onRequest?: (config: InternalAxiosRequestConfig) => void,
): AxiosAdapter {
  return async (config) => {
    onRequest?.(config)

    const response = createResponse(config, status)

    if (status >= 400) {
      throw new axios.AxiosError(
        `Request failed with status code ${status}`,
        axios.AxiosError.ERR_BAD_REQUEST,
        config,
        undefined,
        response,
      )
    }

    return response
  }
}

describe('API client', () => {
  let expiredEventHandler: EventListener & ReturnType<typeof vi.fn>

  beforeEach(() => {
    clearAccessToken()

    expiredEventHandler = Object.assign(
        vi.fn<EventListener>(),
        {},
    ) as EventListener & ReturnType<typeof vi.fn>

    window.addEventListener(
      AUTH_SESSION_EXPIRED_EVENT,
      expiredEventHandler,
    )
  })

  afterEach(() => {
    window.removeEventListener(
      AUTH_SESSION_EXPIRED_EVENT,
      expiredEventHandler,
    )

    clearAccessToken()
  })

  it('attaches the current access token to requests', async () => {
    setAccessToken('valid-token')

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      200,
      (config) => {
        requestConfig = config
      },
    )

    await apiClient.get('/test/protected')

    expect(
      requestConfig?.headers.get('Authorization'),
    ).toBe('Bearer valid-token')
  })

  it('does not attach an Authorization header without a token', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      200,
      (config) => {
        requestConfig = config
      },
    )

    await apiClient.get('/test/public')

    expect(
      requestConfig?.headers.get('Authorization'),
    ).toBeUndefined()
  })

  it('clears the token and dispatches an event on protected endpoint 401', async () => {
    setAccessToken('expired-token')

    apiClient.defaults.adapter = createAdapter(401)

    await expect(
      apiClient.get('/test/protected'),
    ).rejects.toMatchObject({
      response: {
        status: 401,
      },
    })

    expect(getAccessToken()).toBeNull()
    expect(expiredEventHandler).toHaveBeenCalledTimes(1)
  })

  it.each([
    '/auth/login',
    '/auth/register',
    '/auth/google',
  ])(
    'does not expire the session for public auth endpoint %s',
    async (url) => {
      setAccessToken('existing-token')

      apiClient.defaults.adapter = createAdapter(401)

      await expect(
        apiClient.post(url, {}),
      ).rejects.toMatchObject({
        response: {
          status: 401,
        },
      })

      expect(getAccessToken()).toBe('existing-token')
      expect(expiredEventHandler).not.toHaveBeenCalled()
    },
  )

  it('does not clear the session for non-401 errors', async () => {
    setAccessToken('valid-token')

    apiClient.defaults.adapter = createAdapter(500)

    await expect(
      apiClient.get('/test/protected'),
    ).rejects.toMatchObject({
      response: {
        status: 500,
      },
    })

    expect(getAccessToken()).toBe('valid-token')
    expect(expiredEventHandler).not.toHaveBeenCalled()
  })

  it('preserves a newer token when an older request returns 401', async () => {
    setAccessToken('old-token')

    apiClient.defaults.adapter = createAdapter(
      401,
      () => {
        setAccessToken('new-token')
      },
    )

    await expect(
      apiClient.get('/test/protected'),
    ).rejects.toMatchObject({
      response: {
        status: 401,
      },
    })

    expect(getAccessToken()).toBe('new-token')
    expect(expiredEventHandler).not.toHaveBeenCalled()
  })

  it('does not dispatch expiration when a request without a token returns 401', async () => {
    clearAccessToken()

    apiClient.defaults.adapter = createAdapter(401)

    await expect(
      apiClient.get('/test/protected'),
    ).rejects.toMatchObject({
      response: {
        status: 401,
      },
    })

    expect(getAccessToken()).toBeNull()
    expect(expiredEventHandler).not.toHaveBeenCalled()
  })
})
