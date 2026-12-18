
import { z } from 'zod'

export const taskStatusSchema = z.enum([
  'todo',
  'in_progress',
  'blocked',
  'completed',
])

export const taskPrioritySchema = z.enum([
  'low',
  'medium',
  'high',
  'urgent',
])

function isValidDate(value: string): boolean {
  if (value === '') {
    return true
  }

  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return false
  }

  const [year, month, day] = value.split('-').map(Number)

  const date = new Date(0)
  date.setUTCHours(0, 0, 0, 0)
  date.setUTCFullYear(year, month - 1, day)

  return (
    date.getUTCFullYear() === year &&
    date.getUTCMonth() === month - 1 &&
    date.getUTCDate() === day
  )
}

export const taskFormSchema = z.object({
  title: z
    .string()
    .trim()
    .min(1, 'Task title is required.')
    .max(200, 'Task title cannot exceed 200 characters.'),

  description: z
    .string()
    .max(10000, 'Description cannot exceed 10,000 characters.'),

  status: taskStatusSchema,

  priority: taskPrioritySchema,

  assigned_to: z.string(),

  due_date: z
    .string()
    .refine(
      isValidDate,
      'Please provide a valid due date.',
    ),
})

export type TaskFormValues = z.infer<typeof taskFormSchema>

export const defaultTaskFormValues: TaskFormValues = {
  title: '',
  description: '',
  status: 'todo',
  priority: 'medium',
  assigned_to: '',
  due_date: '',
}