export interface User {
  id: string
  email: string
  is_active: boolean
  created_at: string
}

export interface Workspace {
  id: string
  name: string
  created_at: string
}

export interface RegistrationRequest {
  email: string
  password: string
}

export interface RegistrationResponse {
  user: User
  workspace: Workspace
}

export interface LoginRequest {
  email: string
  password: string
}
export interface GoogleLoginRequest {
  credential: string
}

export interface AccessTokenResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
}