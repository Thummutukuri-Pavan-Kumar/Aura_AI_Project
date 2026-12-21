
import { useProjects } from '../projects/project-hooks'
import { useDocuments } from '../documents/document-hooks'
import { useConversations } from '../conversations/conversation-hooks'
import { useWorkspaceTasks } from '../tasks/task-hooks'

export function useWorkspaceDashboard(workspaceId: string) {
  const projectsQuery = useProjects(workspaceId, {
    limit: 1,
    offset: 0,
    include_archived: false,
  })

  const documentsQuery = useDocuments(workspaceId, {
    page: 1,
    page_size: 1,
  })

  const conversationsQuery = useConversations(workspaceId, {
    limit: 1,
    offset: 0,
    include_archived: false,
  })

  const allTasksQuery = useWorkspaceTasks(workspaceId, {
    limit: 1,
    offset: 0,
  })

  const completedTasksQuery = useWorkspaceTasks(workspaceId, {
    limit: 1,
    offset: 0,
    status: 'completed',
  })

  const totalTaskCount = allTasksQuery.data?.total ?? 0
  const completedTaskCount =
    completedTasksQuery.data?.total ?? 0

  const isLoading =
    projectsQuery.isLoading ||
    documentsQuery.isLoading ||
    conversationsQuery.isLoading ||
    allTasksQuery.isLoading ||
    completedTasksQuery.isLoading

  const isError =
    projectsQuery.isError ||
    documentsQuery.isError ||
    conversationsQuery.isError ||
    allTasksQuery.isError ||
    completedTasksQuery.isError

  return {
    projectCount: projectsQuery.data?.total ?? 0,
    documentCount: documentsQuery.data?.total ?? 0,
    conversationCount: conversationsQuery.data?.total ?? 0,
    openTaskCount: Math.max(
      0,
      totalTaskCount - completedTaskCount,
    ),
    completedTaskCount,
    totalTaskCount,
    isLoading,
    isError,
  }
}
