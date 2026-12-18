
import { useQueries } from '@tanstack/react-query'

import { getTasks } from '../tasks/task-api'
import { useProjects } from '../projects/project-hooks'
import { useDocuments } from '../documents/document-hooks'
import { useConversations } from '../conversations/conversation-hooks'
import { queryKeys } from '../../lib/query/query-keys'

export function useWorkspaceDashboard(workspaceId: string) {
  const projectsQuery = useProjects(workspaceId, {
    limit: 100,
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

  const projects = projectsQuery.data?.items ?? []

  // Fetch task totals and completed-task totals for each project.
  // Using the API's total field avoids downloading every task.
  const taskQueries = useQueries({
    queries: projects.flatMap((project) => [
      {
        queryKey: queryKeys.tasks.list(
          workspaceId,
          project.id,
          { limit: 1, offset: 0 },
        ),
        queryFn: () =>
          getTasks(workspaceId, project.id, {
            limit: 1,
            offset: 0,
          }),
        enabled: Boolean(workspaceId),
      },
      {
        queryKey: queryKeys.tasks.list(
          workspaceId,
          project.id,
          { limit: 1, offset: 0, status: 'completed' },
        ),
        queryFn: () =>
          getTasks(workspaceId, project.id, {
            limit: 1,
            offset: 0,
            status: 'completed',
          }),
        enabled: Boolean(workspaceId),
      },
    ]),
  })

  let totalTasks = 0
  let completedTasks = 0

  taskQueries.forEach((query, index) => {
    const total = query.data?.total ?? 0

    if (index % 2 === 0) {
      totalTasks += total
    } else {
      completedTasks += total
    }
  })

  const isLoading =
    projectsQuery.isLoading ||
    documentsQuery.isLoading ||
    conversationsQuery.isLoading ||
    taskQueries.some((query) => query.isLoading)

  const isError =
    projectsQuery.isError ||
    documentsQuery.isError ||
    conversationsQuery.isError ||
    taskQueries.some((query) => query.isError)

  return {
    projectCount: projectsQuery.data?.total ?? 0,
    documentCount: documentsQuery.data?.total ?? 0,
    conversationCount: conversationsQuery.data?.total ?? 0,
    openTaskCount: totalTasks - completedTasks,
    completedTaskCount: completedTasks,
    totalTaskCount: totalTasks,
    isLoading,
    isError,
  }
}
