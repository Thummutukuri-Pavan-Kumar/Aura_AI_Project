export const AUTH_SESSION_EXPIRED_EVENT =
  'aura:auth-session-expired'

export function notifySessionExpired(): void {
  window.dispatchEvent(
    new Event(AUTH_SESSION_EXPIRED_EVENT),
  )
}