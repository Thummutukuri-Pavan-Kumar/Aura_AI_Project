
import { useRef, useState } from 'react'
import type { ChangeEvent, DragEvent } from 'react'

import {
  AlertCircle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock3,
  FileText,
  LoaderCircle,
  RefreshCw,
  Trash2,
  UploadCloud,
} from 'lucide-react'
import { toast } from 'sonner'

import { useActiveWorkspace } from '../features/workspaces/workspace-context-state'
import {
  useDeleteDocument,
  useDocuments,
  useUploadDocument,
} from '../features/documents/document-hooks'
import type {
  Document,
  DocumentStatus,
} from '../features/documents/types'

const PAGE_SIZE = 12
const MAX_FILE_SIZE = 20 * 1024 * 1024

const STATUS_CONFIG: Record<
  DocumentStatus,
  { label: string; className: string }
> = {
  uploaded: {
    label: 'Uploaded',
    className: 'document-status-uploaded',
  },
  queued: {
    label: 'Queued',
    className: 'document-status-queued',
  },
  processing: {
    label: 'Processing',
    className: 'document-status-processing',
  },
  completed: {
    label: 'Ready',
    className: 'document-status-completed',
  },
  failed: {
    label: 'Failed',
    className: 'document-status-failed',
  },
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function formatDate(value: string): string {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return 'Unknown date'
  }

  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  }).format(date)
}

function getErrorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Something went wrong. Please try again.'
}

function validatePdf(file: File): string | null {
  const isPdfExtension = file.name.toLowerCase().endsWith('.pdf')
  const hasValidMimeType =
    !file.type || file.type === 'application/pdf'

  if (!isPdfExtension || !hasValidMimeType) {
    return 'Only PDF files are supported.'
  }

  if (file.size === 0) {
    return 'The selected file is empty.'
  }

  if (file.size > MAX_FILE_SIZE) {
    return 'The maximum file size is 20 MB.'
  }

  return null
}

function getStatusIcon(status: DocumentStatus) {
  switch (status) {
    case 'completed':
      return <CheckCircle2 size={14} />

    case 'failed':
      return <AlertCircle size={14} />

    case 'processing':
    case 'queued':
      return <LoaderCircle size={14} className="document-spin" />

    default:
      return <Clock3 size={14} />
  }
}

interface DocumentRowProps {
  document: Document
  deleting: boolean
  onDelete: (document: Document) => void
}

function DocumentRow({
  document,
  deleting,
  onDelete,
}: DocumentRowProps) {
  const status = STATUS_CONFIG[document.status]

  return (
    <article className="document-card">
      <div className="document-card-icon">
        <FileText size={23} />
        <span>PDF</span>
      </div>

      <div className="document-card-main">
        <div className="document-card-heading">
          <h3 title={document.original_filename}>
            {document.original_filename}
          </h3>

          <span className={`document-status ${status.className}`}>
            {getStatusIcon(document.status)}
            {status.label}
          </span>
        </div>

        <div className="document-card-meta">
          <span>{formatFileSize(document.file_size_bytes)}</span>
          <span className="document-meta-dot" />
          <span>{formatDate(document.created_at)}</span>

          {document.page_count !== null && (
            <>
              <span className="document-meta-dot" />
              <span>
                {document.page_count}{' '}
                {document.page_count === 1 ? 'page' : 'pages'}
              </span>
            </>
          )}

          {document.chunk_count > 0 && (
            <>
              <span className="document-meta-dot" />
              <span>{document.chunk_count} chunks</span>
            </>
          )}
        </div>

        {document.status === 'failed' && document.error_message && (
          <p className="document-error-message">
            {document.error_message}
          </p>
        )}
      </div>

      <button
        type="button"
        className="document-delete-button"
        onClick={() => onDelete(document)}
        disabled={deleting}
        aria-label={`Delete ${document.original_filename}`}
        title="Delete document"
      >
        {deleting ? (
          <LoaderCircle size={17} className="document-spin" />
        ) : (
          <Trash2 size={17} />
        )}
      </button>
    </article>
  )
}

export default function DocumentsPage() {
  const { activeWorkspaceId, isLoading: workspaceLoading } =
    useActiveWorkspace()

const [pagination, setPagination] = useState({
  workspaceId: activeWorkspaceId,
  page: 1,
})

const page =
  pagination.workspaceId === activeWorkspaceId
    ? pagination.page
    : 1

function setPage(
  nextPage: number | ((currentPage: number) => number),
) {
  setPagination((current) => {
    const currentPage =
      current.workspaceId === activeWorkspaceId
        ? current.page
        : 1

    return {
      workspaceId: activeWorkspaceId,
      page:
        typeof nextPage === 'function'
          ? nextPage(currentPage)
          : nextPage,
    }
  })
}
  const [isDragging, setIsDragging] = useState(false)

  const fileInputRef = useRef<HTMLInputElement>(null)

  const documentsQuery = useDocuments(
    activeWorkspaceId ?? '',
    {
      page,
      page_size: PAGE_SIZE,
    },
  )

  const uploadMutation = useUploadDocument(activeWorkspaceId ?? '')
  const deleteMutation = useDeleteDocument(activeWorkspaceId ?? '')

  const documents = documentsQuery.data?.items ?? []
  const totalDocuments = documentsQuery.data?.total ?? 0
  const totalPages = Math.max(
    1,
    Math.ceil(totalDocuments / PAGE_SIZE),
  )


  function uploadFile(file: File) {
    if (!activeWorkspaceId) {
      toast.error('Please select a workspace before uploading.')
      return
    }

    const validationError = validatePdf(file)

    if (validationError) {
      toast.error(validationError)
      return
    }

    uploadMutation.mutate(file, {
      onSuccess: () => {
        toast.success('Document uploaded successfully.')
      },
      onError: (error) => {
        toast.error(getErrorMessage(error))
      },
    })
  }

  function handleFileSelection(
    event: ChangeEvent<HTMLInputElement>,
  ) {
    const file = event.target.files?.[0]

    if (file) {
      uploadFile(file)
    }

    // Allows selecting the same file again after an upload failure.
    event.target.value = ''
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setIsDragging(false)

    if (uploadMutation.isPending) {
      return
    }

    const file = event.dataTransfer.files?.[0]

    if (!file) {
      return
    }

    uploadFile(file)
  }

  function handleDragOver(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setIsDragging(true)
  }

  function handleDragLeave(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setIsDragging(false)
  }

  function handleDelete(document: Document) {
    const confirmed = window.confirm(
      `Delete "${document.original_filename}"? This action cannot be undone.`,
    )

    if (!confirmed) {
      return
    }

    deleteMutation.mutate(document.id, {
      onSuccess: () => {
        toast.success('Document deleted successfully.')

        // Avoid leaving the user on an empty final page.
        if (documents.length === 1 && page > 1) {
          setPage((currentPage) => currentPage - 1)
        }
      },
      onError: (error) => {
        toast.error(getErrorMessage(error))
      },
    })
  }

  if (workspaceLoading) {
    return (
      <main className="documents-page">
        <div className="documents-state">
          <LoaderCircle size={24} className="document-spin" />
          <p>Loading workspace...</p>
        </div>
      </main>
    )
  }

  if (!activeWorkspaceId) {
    return (
      <main className="documents-page">
        <div className="documents-state">
          <FileText size={30} />
          <h2>No workspace selected</h2>
          <p>Select a workspace to manage its documents.</p>
        </div>
      </main>
    )
  }

  return (
    <main className="documents-page">
      <header className="documents-heading">
        <div>
          <div className="documents-eyebrow">
            KNOWLEDGE MANAGEMENT
          </div>

          <h1>Documents</h1>

          <p>
            Upload, organize and manage the knowledge your AI
            assistant can use.
          </p>
        </div>

        <button
          type="button"
          className="documents-refresh-button"
          onClick={() => void documentsQuery.refetch()}
          disabled={documentsQuery.isFetching}
        >
          <RefreshCw
            size={16}
            className={
              documentsQuery.isFetching ? 'document-spin' : ''
            }
          />
          Refresh
        </button>
      </header>

      <section
        className={`document-upload-zone ${
          isDragging ? 'document-upload-zone-active' : ''
        } ${uploadMutation.isPending ? 'document-upload-zone-disabled' : ''}`}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          className="document-file-input"
          onChange={handleFileSelection}
          disabled={uploadMutation.isPending}
        />

        <div className="document-upload-icon">
          {uploadMutation.isPending ? (
            <LoaderCircle size={27} className="document-spin" />
          ) : (
            <UploadCloud size={27} />
          )}
        </div>

        <div className="document-upload-content">
          <h2>
            {uploadMutation.isPending
              ? 'Uploading your document...'
              : 'Add documents to your knowledge base'}
          </h2>

          <p>
            Drag and drop a PDF here, or{' '}
            <button
              type="button"
              className="document-browse-button"
              onClick={() => fileInputRef.current?.click()}
              disabled={uploadMutation.isPending}
            >
              browse files
            </button>
          </p>

          <span>PDF files only Â· Maximum file size 20 MB</span>
        </div>
      </section>

      <section className="documents-library">
        <div className="documents-library-heading">
          <div>
            <h2>Document library</h2>
            <p>
              {totalDocuments}{' '}
              {totalDocuments === 1 ? 'document' : 'documents'} in
              this workspace
            </p>
          </div>

          {totalDocuments > 0 && (
            <span className="documents-count">
              {totalDocuments} total
            </span>
          )}
        </div>

        {documentsQuery.isLoading ? (
          <div className="documents-state">
            <LoaderCircle size={25} className="document-spin" />
            <p>Loading your documents...</p>
          </div>
        ) : documentsQuery.isError ? (
          <div className="documents-state documents-state-error">
            <AlertCircle size={28} />
            <h3>Unable to load documents</h3>
            <p>{getErrorMessage(documentsQuery.error)}</p>
            <button
              type="button"
              className="documents-retry-button"
              onClick={() => void documentsQuery.refetch()}
            >
              Try again
            </button>
          </div>
        ) : documents.length === 0 ? (
          <div className="documents-state documents-empty-state">
            <div className="documents-empty-icon">
              <FileText size={30} />
            </div>
            <h3>Your knowledge library is empty</h3>
            <p>
              Upload your first PDF to start building a searchable
              workspace knowledge base.
            </p>
            <button
              type="button"
              className="documents-empty-button"
              onClick={() => fileInputRef.current?.click()}
              disabled={uploadMutation.isPending}
            >
              <UploadCloud size={16} />
              Upload your first document
            </button>
          </div>
        ) : (
          <>
            <div className="documents-list">
              {documents.map((document) => (
                <DocumentRow
                  key={document.id}
                  document={document}
                  deleting={
                    deleteMutation.isPending &&
                    deleteMutation.variables === document.id
                  }
                  onDelete={handleDelete}
                />
              ))}
            </div>

            <div className="documents-pagination">
              <span>
                Showing {(page - 1) * PAGE_SIZE + 1}â€“
                {Math.min(page * PAGE_SIZE, totalDocuments)} of{' '}
                {totalDocuments}
              </span>

              <div className="documents-pagination-controls">
                <button
                  type="button"
                  onClick={() =>
                    setPage((currentPage) =>
                      Math.max(1, currentPage - 1),
                    )
                  }
                  disabled={page <= 1}
                  aria-label="Previous page"
                >
                  <ChevronLeft size={17} />
                </button>

                <span>
                  Page {page} of {totalPages}
                </span>

                <button
                  type="button"
                  onClick={() =>
                    setPage((currentPage) =>
                      Math.min(totalPages, currentPage + 1),
                    )
                  }
                  disabled={page >= totalPages}
                  aria-label="Next page"
                >
                  <ChevronRight size={17} />
                </button>
              </div>
            </div>
          </>
        )}
      </section>
    </main>
  )
}

