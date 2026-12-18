
import { apiClient } from '../../lib/api/client'

import type {
  Document,
  DocumentDeleteResponse,
  DocumentListParams,
  DocumentListResponse,
  DocumentUploadResponse,
} from './types'

export async function getDocuments(
  workspaceId: string,
  params?: DocumentListParams,
): Promise<DocumentListResponse> {
  const response = await apiClient.get<DocumentListResponse>(
    `/workspaces/${workspaceId}/documents`,
    { params },
  )
  return response.data
}

export async function uploadDocument(
  workspaceId: string,
  file: File,
): Promise<DocumentUploadResponse> {
  const formData = new FormData()
  formData.append('file', file)

  const response = await apiClient.post<DocumentUploadResponse>(
    `/workspaces/${workspaceId}/documents`,
    formData,
  )

  return response.data
}

export async function getDocument(
  workspaceId: string,
  documentId: string,
): Promise<Document> {
  const response = await apiClient.get<Document>(
    `/workspaces/${workspaceId}/documents/${documentId}`,
  )
  return response.data
}

export async function deleteDocument(
  workspaceId: string,
  documentId: string,
): Promise<DocumentDeleteResponse> {
  const response = await apiClient.delete<DocumentDeleteResponse>(
    `/workspaces/${workspaceId}/documents/${documentId}`,
  )
  return response.data
}
