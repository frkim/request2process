import type { Command, Role, State } from '../api/types'
import { ROLE_COMMANDS } from '../api/client'

const STATE_RULES: Record<Command, (s: State) => boolean> = {
  approve: (s) => s === 'AwaitingApproval' || s === 'Escalated',
  edit: (s) => s === 'AwaitingApproval' || s === 'Escalated',
  reject: (s) => s === 'AwaitingApproval' || s === 'Escalated',
  retry: (s) => s === 'Failed' || s === 'Escalated',
  reassign: (s) => s === 'AwaitingApproval' || s === 'Escalated' || s === 'Failed',
  cancel: (s) => !['Executing', 'Executed', 'Replied', 'Closed', 'Rejected'].includes(s),
  comment: () => true,
  replay: (s) => s === 'Failed' || s === 'Escalated',
}

export const COMMAND_ORDER: Command[] = ['approve', 'edit', 'reject', 'retry', 'replay', 'reassign', 'cancel', 'comment']

/** Commands the UI offers for a role and state; the API remains the authority (403/409). */
export function availableCommands(role: Role, state: State): Command[] {
  return COMMAND_ORDER.filter((c) => ROLE_COMMANDS[role].includes(c) && STATE_RULES[c](state))
}
