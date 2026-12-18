
import type {
  AxiosAdapter,
  AxiosResponse,
  InternalAxiosRequestConfig,
} from 'axios'
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
} from 'vitest'

import { apiClient } from '../../lib/api/client'
import {
  deleteDocument,
  getDocument,
  getDocuments,
  uploadDocument,
} from './document-api'
import type {
  Document,
  DocumentDeleteResponse,
  DocumentListResponse,
  DocumentUploadResponse,
} from './types'

const originalAdapter = apiClient.defaults.adapter

const workspaceId = 'workspace-123'
const documentId = 'document-456'

const mockDocument: Document = {
  id: documentId,
  workspace_id: workspaceId,
  uploaded_by: 'user-789',
  original_filename: 'aura-knowledge.pdf',
  content_type: 'application/pdf',
  file_size_bytes: 4680,
  sha256: 'a'.repeat(64),
  status: 'completed',
  page_count: 2,
  chunk_count: 1,
  error_message: null,
  created_at: '2026-12-18T10:00:00Z',
  updated_at: '2026-12-18T10:05:00Z',
}

const mockUploadResponse: DocumentUploadResponse = {
  id: documentId,
  workspace_id: workspaceId,
  original_filename: 'aura-knowledge.pdf',
  content_type: 'application/pdf',
  file_size_bytes: 4680,
  sha256: 'a'.repeat(64),
  status: 'queued',
  chunk_count: 0,
  created_at: '2026-12-18T10:00:00Z',
}

function createAdapter(
  data: unknown,
  onRequest?: (config: InternalAxiosRequestConfig) => void,
): AxiosAdapter {
  return async (config) => {
    onRequest?.(config)

    const response: AxiosResponse = {
      data,
      status: 200,
      statusText: 'OK',
      headers: {},
      config,
    }

    return response
  }
}

describe('Document API', () => {
  beforeEach(() => {
    apiClient.defaults.adapter = createAdapter({})
  })

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter
  })

  it('fetches documents with pagination parameters', async () => {
    const responseData: DocumentListResponse = {
      items: [mockDocument],
      total: 1,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getDocuments(workspaceId, {
      page: 2,
      page_size: 25,
    })

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/documents`,
    )
    expect(requestConfig?.params).toEqual({
      page: 2,
      page_size: 25,
    })
  })

  it('fetches documents without optional pagination parameters', async () => {
    const responseData: DocumentListResponse = {
      items: [mockDocument],
      total: 1,
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getDocuments(workspaceId)

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/documents`,
    )
    expect(requestConfig?.params).toBeUndefined()
  })

  it('uploads a PDF using multipart FormData with the file field', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      mockUploadResponse,
      (config) => {
        requestConfig = config
      },
    )

    const file = new File(
      ['AURA AI document test content'],
      'aura-knowledge.pdf',
      { type: 'application/pdf' },
    )

    const result = await uploadDocument(workspaceId, file)

    expect(result).toEqual(mockUploadResponse)
    expect(requestConfig?.method).toBe('post')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/documents`,
    )
    expect(requestConfig?.data).toBeInstanceOf(FormData)

    const formData = requestConfig?.data as FormData

    expect(formData.get('file')).toBe(file)
    expect(formData.getAll('file')).toHaveLength(1)
  })

  it('fetches a document by workspace and document ID', async () => {
    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      mockDocument,
      (config) => {
        requestConfig = config
      },
    )

    const result = await getDocument(workspaceId, documentId)

    expect(result).toEqual(mockDocument)
    expect(requestConfig?.method).toBe('get')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/documents/${documentId}`,
    )
  })

  it('deletes a document and returns the deletion response', async () => {
    const responseData: DocumentDeleteResponse = {
      id: documentId,
      message: 'Document deleted successfully.',
    }

    let requestConfig: InternalAxiosRequestConfig | undefined

    apiClient.defaults.adapter = createAdapter(
      responseData,
      (config) => {
        requestConfig = config
      },
    )

    const result = await deleteDocument(workspaceId, documentId)

    expect(result).toEqual(responseData)
    expect(requestConfig?.method).toBe('delete')
    expect(requestConfig?.url).toBe(
      `/workspaces/${workspaceId}/documents/${documentId}`,
    )
  })

  it('propagates API errors when document retrieval fails', async () => {
    apiClient.defaults.adapter = async () => {
      throw new Error('Document retrieval failed')
    }

    await expect(
      getDocument(workspaceId, documentId),
    ).rejects.toThrow('Document retrieval failed')
  })

  it('propagates API errors when document upload fails', async () => {
    apiClient.defaults.adapter = async () => {
      throw new Error('Document upload failed')
    }

    const file = new File(
      ['AURA AI document test content'],
      'aura-knowledge.pdf',
      { type: 'application/pdf' },
    )

    await expect(
      uploadDocument(workspaceId, file),
    ).rejects.toThrow('Document upload failed')
  })
})
