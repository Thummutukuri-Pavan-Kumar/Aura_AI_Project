
export const queryKeys = {
  workspaces: {
    all: ['workspaces'] as const,
    lists: () => [...queryKeys.workspaces.all, 'list'] as const,
    list: (params?: object) =>
      [...queryKeys.workspaces.lists(), params] as const,
    detail: (workspaceId: string) =>
      [...queryKeys.workspaces.all, 'detail', workspaceId] as const,
    members: (workspaceId: string) =>
      [...queryKeys.workspaces.all, workspaceId, 'members'] as const,
  },

  projects: {
    all: ['projects'] as const,
    list: (workspaceId: string, params?: object) =>
      [...queryKeys.projects.all, workspaceId, 'list', params] as const,
    detail: (workspaceId: string, projectId: string) =>
      [...queryKeys.projects.all, workspaceId, 'detail', projectId] as const,
  },

  tasks: {
    all: ['tasks'] as const,

    workspaceList: (workspaceId: string, params?: object) =>
      [...queryKeys.tasks.all, workspaceId, 'workspace-list', params] as const,

    list: (workspaceId: string, projectId: string, params?: object) =>
      [...queryKeys.tasks.all, workspaceId, projectId, 'list', params] as const,

    detail: (workspaceId: string, projectId: string, taskId: string) =>
      [...queryKeys.tasks.all, workspaceId, projectId, 'detail', taskId] as const,
  },

  documents: {
    all: ['documents'] as const,
    list: (workspaceId: string, params?: object) =>
      [...queryKeys.documents.all, workspaceId, 'list', params] as const,
    detail: (workspaceId: string, documentId: string) =>
      [...queryKeys.documents.all, workspaceId, 'detail', documentId] as const,
  },

  conversations: {
    all: ['conversations'] as const,
    list: (workspaceId: string, params?: object) =>
      [...queryKeys.conversations.all, workspaceId, 'list', params] as const,
    detail: (workspaceId: string, conversationId: string) =>
      [...queryKeys.conversations.all, workspaceId, 'detail', conversationId] as const,
    messages: (workspaceId: string, conversationId: string, params?: object) =>
      [...queryKeys.conversations.all, workspaceId, conversationId, 'messages', params] as const,
  },
  activity: {
    all: ['activity'] as const,
    list: (workspaceId: string, params?: object) =>
      [...queryKeys.activity.all, workspaceId, 'list', params] as const,
  },
} as const
