export {}

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: {
            client_id: string
            callback: (response: {
              credential: string
            }) => void
          }) => void

          renderButton: (
            parent: HTMLElement,
            options: {
              type: 'standard'
              theme: 'outline'
              size: 'large'
              text: 'continue_with'
              shape: 'rectangular'
              width: number
              logo_alignment: 'left'
            },
          ) => void
        }
      }
    }
  }
}