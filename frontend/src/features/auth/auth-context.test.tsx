import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from 'vitest'

import { AuthProvider } from './auth-context'
import { useAuth } from './auth-context-state'
import { AUTH_SESSION_EXPIRED_EVENT } from './session-events'
import {
  getAccessToken,
  setAccessToken,
} from './token-storage'

import type { User } from './types'

import {
  getCurrentUser,
  login as loginApi,
  loginWithGoogle as loginWithGoogleApi,
  logout as logoutApi,
} from './auth-api'

vi.mock('./auth-api', async (importOriginal) => {
  const actual =
    await importOriginal<typeof import('./auth-api')>()

  return {
    ...actual,
    getCurrentUser: vi.fn(),
    login: vi.fn(),
    loginWithGoogle: vi.fn(),
    logout: vi.fn(actual.logout),
    register: vi.fn(),
  }
})

const mockUser: User = {
  id: 'user-123',
  email: 'test@example.com',
  is_active: true,
  created_at: '2026-12-18T10:00:00Z',
}

const mockAccessTokenResponse = {
  access_token: 'new-access-token',
  token_type: 'bearer' as const,
  expires_in: 900,
}

function createDeferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void

  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise
    reject = rejectPromise
  })

  return { promise, resolve, reject }
}

function AuthProbe() {
  const {
    user,
    isLoading,
    isAuthenticated,
    login,
    loginWithGoogle,
    logout,
  } = useAuth()

  return (
    <div>
      <p data-testid="loading">
        {String(isLoading)}
      </p>

      <p data-testid="authenticated">
        {String(isAuthenticated)}
      </p>

      <p data-testid="user-email">
        {user?.email ?? 'No user'}
      </p>

      <button
        type="button"
        onClick={() => {
          void login({
            email: 'test@example.com',
            password: 'correct-password',
          }).catch(() => undefined)
        }}
      >
        Login
      </button>

      <button
        type="button"
        onClick={() => {
          void loginWithGoogle('google-credential')
            .catch(() => undefined)
        }}
      >
        Google Login
      </button>

      <button
        type="button"
        onClick={logout}
      >
        Logout
      </button>
    </div>
  )
}

function renderAuthProvider() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  })

  render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <AuthProbe />
      </AuthProvider>
    </QueryClientProvider>,
  )

  return queryClient
}

describe('AuthProvider', () => {
  beforeEach(() => {
    cleanup()
    sessionStorage.clear()
    vi.resetAllMocks()
})

  afterEach(() => {
    cleanup()
})

  it('restores an existing authenticated session', async () => {
    setAccessToken('existing-token')

    vi.mocked(getCurrentUser).mockResolvedValue(mockUser)

    renderAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('loading'))
        .toHaveTextContent('false')

      expect(screen.getByTestId('authenticated'))
        .toHaveTextContent('true')

      expect(screen.getByTestId('user-email'))
        .toHaveTextContent(mockUser.email)
    })

    expect(getCurrentUser).toHaveBeenCalledTimes(1)
    expect(getAccessToken()).toBe('existing-token')
  })

  it('clears an invalid session during restoration', async () => {
    setAccessToken('expired-token')

    vi.mocked(getCurrentUser).mockRejectedValue(
      new Error('Unauthorized'),
    )

    const queryClient = renderAuthProvider()

    queryClient.setQueryData(
      ['private-data'],
      { secret: 'workspace-data' },
    )

    await waitFor(() => {
      expect(screen.getByTestId('loading'))
        .toHaveTextContent('false')

      expect(screen.getByTestId('authenticated'))
        .toHaveTextContent('false')

      expect(getAccessToken()).toBeNull()
    })

    expect(queryClient.getQueryData(['private-data']))
      .toBeUndefined()
  })

  it('does not clear a newer login when an older restoration request fails', async () => {
    setAccessToken('old-token')

    const oldRequest = createDeferred<User>()

    vi.mocked(getCurrentUser)
      .mockReturnValueOnce(oldRequest.promise)
      .mockResolvedValueOnce(mockUser)

    vi.mocked(loginApi).mockImplementation(async () => {
      setAccessToken('new-token')
      return mockAccessTokenResponse
    })

    renderAuthProvider()

    await act(async () => {
      fireEvent.click(screen.getByRole('button', {
        name: 'Login',
      }))
    })

    await waitFor(() => {
      expect(screen.getByTestId('user-email'))
        .toHaveTextContent(mockUser.email)

      expect(getAccessToken()).toBe('new-token')
    })

    await act(async () => {
      oldRequest.reject(new Error('Old session expired'))
      await oldRequest.promise.catch(() => undefined)
    })

    expect(getAccessToken()).toBe('new-token')

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('true')

    expect(screen.getByTestId('user-email'))
      .toHaveTextContent(mockUser.email)
  })

  it('authenticates successfully using email and password', async () => {
    vi.mocked(loginApi).mockImplementation(async () => {
      setAccessToken('login-token')
      return mockAccessTokenResponse
    })

    vi.mocked(getCurrentUser).mockResolvedValue(mockUser)

    renderAuthProvider()

    await act(async () => {
      fireEvent.click(screen.getByRole('button', {
        name: 'Login',
      }))
    })

    await waitFor(() => {
      expect(screen.getByTestId('authenticated'))
        .toHaveTextContent('true')

      expect(screen.getByTestId('user-email'))
        .toHaveTextContent(mockUser.email)

      expect(getAccessToken()).toBe('login-token')
    })

    expect(loginApi).toHaveBeenCalledWith({
      email: 'test@example.com',
      password: 'correct-password',
    })
  })

  it('preserves the existing session when login fails', async () => {
    setAccessToken('existing-token')

    vi.mocked(loginApi).mockRejectedValue(
      new Error('Invalid credentials'),
    )

    vi.mocked(getCurrentUser).mockResolvedValue(mockUser)

    renderAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('authenticated'))
        .toHaveTextContent('true')
    })

    await act(async () => {
      fireEvent.click(screen.getByRole('button', {
        name: 'Login',
      }))
    })

    await waitFor(() => {
      expect(getAccessToken()).toBe('existing-token')

      expect(screen.getByTestId('authenticated'))
        .toHaveTextContent('true')
    })
  })

  it('authenticates successfully using Google', async () => {
    vi.mocked(loginWithGoogleApi).mockImplementation(async () => {
      setAccessToken('google-token')
      return mockAccessTokenResponse
    })

    vi.mocked(getCurrentUser).mockResolvedValue(mockUser)

    renderAuthProvider()

    await act(async () => {
      fireEvent.click(screen.getByRole('button', {
        name: 'Google Login',
      }))
    })

    await waitFor(() => {
      expect(screen.getByTestId('authenticated'))
        .toHaveTextContent('true')

      expect(screen.getByTestId('user-email'))
        .toHaveTextContent(mockUser.email)

      expect(getAccessToken()).toBe('google-token')
    })

    expect(loginWithGoogleApi).toHaveBeenCalledWith({
      credential: 'google-credential',
    })
  })

  it('clears authentication and query cache on logout', async () => {
    setAccessToken('existing-token')

    vi.mocked(getCurrentUser).mockResolvedValue(mockUser)

    const queryClient = renderAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('authenticated'))
        .toHaveTextContent('true')
    })

    queryClient.setQueryData(
      ['workspace-data'],
      { name: 'Private workspace' },
    )

    await act(async () => {
      fireEvent.click(screen.getByRole('button', {
        name: 'Logout',
      }))
    })

    expect(getAccessToken()).toBeNull()

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')

    expect(queryClient.getQueryData(['workspace-data']))
      .toBeUndefined()

    expect(logoutApi).toHaveBeenCalledTimes(1)
  })

  it('clears authentication when the session-expired event occurs', async () => {
    setAccessToken('expired-token')

    vi.mocked(getCurrentUser).mockResolvedValue(mockUser)

    const queryClient = renderAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('authenticated'))
        .toHaveTextContent('true')
    })

    queryClient.setQueryData(
      ['protected-data'],
      { value: 'private' },
    )

    await act(async () => {
      window.dispatchEvent(
        new Event(AUTH_SESSION_EXPIRED_EVENT),
      )
    })

    expect(getAccessToken()).toBeNull()

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')

    expect(queryClient.getQueryData(['protected-data']))
      .toBeUndefined()

    expect(logoutApi).toHaveBeenCalledTimes(1)
  })
})
