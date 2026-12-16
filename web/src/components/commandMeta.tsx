import type { ReactNode } from 'react'
import { Ban, Check, MessageSquare, PencilLine, RefreshCcw, Repeat2, UserPlus, X } from 'lucide-react'
import type { Command } from '../api/types'

export const COMMAND_ICON: Record<Command, ReactNode> = {
  approve: <Check className="size-4" />,
  edit: <PencilLine className="size-4" />,
  reject: <X className="size-4" />,
  retry: <RefreshCcw className="size-4" />,
  reassign: <UserPlus className="size-4" />,
  cancel: <Ban className="size-4" />,
  comment: <MessageSquare className="size-4" />,
  replay: <Repeat2 className="size-4" />,
}

export const COMMAND_VARIANT: Record<Command, 'primary' | 'secondary' | 'danger' | 'success' | 'warning'> = {
  approve: 'success', edit: 'primary', reject: 'danger', retry: 'warning', reassign: 'secondary', cancel: 'secondary', comment: 'secondary', replay: 'warning',
}

