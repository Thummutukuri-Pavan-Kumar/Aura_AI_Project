
import {
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  deleteDocument,
  getDocument,
  getDocuments,
  uploadDocument,
} from './document-api'

import type { DocumentListParams } from './types'

import { queryKeys } from '../../lib/query/query-keys'

export function useDocuments(
  workspaceId: string,
  params?: DocumentListParams,
) {
  return useQuery({
    queryKey: queryKeys.documents.list(workspaceId, params),
    queryFn: () => getDocuments(workspaceId, params),
    enabled: Boolean(workspaceId),

    refetchInterval: (query) => {
      const documents = query.state.data?.items ?? []

      const hasPendingDocuments = documents.some(
        (document) =>
          document.status === 'queued' ||
          document.status === 'processing',
      )

      return hasPendingDocuments ? 3000 : false
    },
  })
}

export function useDocument(workspaceId: string, documentId: string) {
  return useQuery({
    queryKey: queryKeys.documents.detail(workspaceId, documentId),
    queryFn: () => getDocument(workspaceId, documentId),
    enabled: Boolean(workspaceId && documentId),
  })
}

export function useUploadDocument(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (file: File) => uploadDocument(workspaceId, file),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['documents', workspaceId],
      })
    },
  })
}

export function useDeleteDocument(workspaceId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (documentId: string) =>
      deleteDocument(workspaceId, documentId),
    onSuccess: (_result, documentId) => {
      queryClient.removeQueries({
        queryKey: queryKeys.documents.detail(workspaceId, documentId),
      })

      queryClient.invalidateQueries({
        queryKey: ['documents', workspaceId],
      })
    },
  })
}
