// Types copied verbatim from docs/demo/contract.md section 5.1.
export type State = 'Received'|'Qualified'|'Rejected'|'Extracted'|'Enriched'|'Checked'|'ProposalReady'
  |'AwaitingRequester'|'AwaitingApproval'|'Escalated'|'Executing'|'Executed'|'Failed'|'Replied'|'Closed';
export type RequestType = 'sales-order'|'order-change'|'order-status-query'|'claim'|'supplier-confirmation'|'service-request'|'off-topic';
export type ProcessPattern = 'fulfil'|'inform'|'investigate'|'schedule'|'approve';
export type AutonomyLevel = 'autonomous'|'simple-approval'|'expert-approval'|'escalation';
export type Channel = 'email'|'teams'|'portal'|'api'|'a2a';
export type RequesterType = 'business-customer'|'supplier'|'employee'|'partner-agent'|'unknown';
export type SlaStatus = 'ok'|'at-risk'|'breached';
export type Role = 'viewer'|'operator'|'approver'|'owner'|'admin'|'auditor';
export type ModelTier = 'rules'|'small'|'multimodal'|'standard'|'reasoning';

export interface Requester { name: string; address: string; displayName: string; type: RequesterType; partyId: string|null; verified: boolean; }

export interface RequestSummary {
  requestId: string;                 // "REQ-2026-000123"
  subject: string;
  requester: Requester;
  channel: Channel; requestType: RequestType; processPattern: ProcessPattern;
  workstream: 'order-to-cash'|'service'|'procure-to-pay';
  entity: string;                    // FR01, ES01
  state: State; autonomyLevel: AutonomyLevel|null;
  priority: 'low'|'normal'|'high'|'urgent';
  value: number|null; currency: 'EUR';
  language: 'fr'|'en'|'es';
  receivedAt: string; updatedAt: string; closedAt: string|null;
  ageSeconds: number; slaStatus: SlaStatus; slaDueAt: string|null;
  owner: string|null;
  scenarioId: string|null;           // "S1".."S11", null for background traffic and history
  currentStep: string|null;          // label of the running/waiting step
  progress: number;                  // 0..1
  lineCount: number; findingCount: number;
  touchless: boolean|null;
  sorReference: string|null;         // e.g. "ERP order 4601"
  profileId: string;
}

export interface Attachment { name: string; contentType: string; sizeBytes: number; pages: number|null; text: string; }
export interface ThreadMessage { messageId: string; direction: 'inbound'|'outbound'; from: string; to: string; subject: string; body: string; at: string; language: string;
  kind: 'request'|'reply'|'clarification'|'reminder'|'holding'|'escalation'; requestId: string|null; }

export interface ToolCall { capability: string; route: 'mcp'|'a2a'|'rest'; target: string; at: string; durationMs: number; ok: boolean; summary: string; }
export interface Step {
  stepId: string; name: string; label: string; agentId: string;
  status: 'pending'|'running'|'succeeded'|'failed'|'skipped'|'waiting';
  startedAt: string|null; endedAt: string|null; durationMs: number|null;
  outcome: string|null; confidence: number|null; costEur: number;
  modelTier: ModelTier; model: string|null; toolCalls: ToolCall[]; attempts: number; error: string|null;
}
export interface RequestLine {
  lineNo: number; requestedRef: string|null; requestedDescription: string;
  resolvedSku: string|null; resolvedDescription: string|null;
  quantity: number; unit: string; requestedPrice: number|null; contractPrice: number|null;
  requestedDate: string|null; promisedDate: string|null; site: string|null;
  availability: 'available'|'partial'|'unavailable'|'unknown'; confidence: number;
  status: 'pending'|'ok'|'substituted'|'reallocated'|'split'|'backordered'|'needs-approval'|'rejected'|'confirmed';
  note: string|null; changedByStep: string|null;
}
export interface Finding {
  findingId: string;
  type: 'price_variance'|'credit_limit'|'stock_shortfall'|'missing_data'|'reference_mismatch'|'discontinued_item'|'safety'
    |'unverified_requester'|'duplicate'|'technical'|'packaging_unit'|'evidence'|'order_status'|'supplier_delay';
  severity: 'low'|'medium'|'high'|'critical'; raisedBy: string; lineNo: number|null; message: string;
  data: Record<string, unknown>; resolution: string|null;
}
export interface ProposalOption { optionId: string; label: string;
  kind: 'standard'|'transfer'|'split-delivery'|'substitution'|'credit-note'|'reply-only'|'po-update'|'slot-booking'|'change'|'escalation';
  costEur: number; leadTimeDays: number; deliveryDate: string|null; impact: string; selected: boolean; score: number; details: string[]; }
export interface Proposal { proposalId: string; version: number; createdAt: string; summary: string; selected: ProposalOption; alternatives: ProposalOption[];
  confidence: number; justification: string; citedFindings: string[]; dataUsed: string[]; totalValue: number|null;
  autonomyLevel: AutonomyLevel; routingReasons: string[]; editInstruction: string|null; }
export interface Decision { decisionId: string; at: string; actorType: 'agent'|'human'|'system'; actorId: string;
  action: 'auto-approve'|'approve'|'edit'|'reject'|'escalate'|'retry'|'cancel'|'reassign'|'comment'|'replay'; reason: string; edits: string|null; }
export interface Transition { at: string; from: State|null; to: State; actorId: string; reason: string; }
export interface PartnerExchange { at: string; partner: 'supplier'|'carrier'; capability: string; route: 'a2a'|'mcp';
  request: Record<string, unknown>; response: Record<string, unknown>; acceptedTerms: string|null; withinPolicy: boolean; }
export interface Outcome { sorReferences: {system: string; type: string; id: string}[]; replyMessageId: string|null;
  processingSeconds: number; humanWaitSeconds: number; touchless: boolean; }
export interface ApprovalInfo { approverGroup: string; level: AutonomyLevel; requestedAt: string; dueAt: string; slaStatus: SlaStatus;
  reminderSent: boolean; reassignedTo: string|null; card: Record<string, unknown>; /* Adaptive Card JSON as sent to Teams */ }

export interface RequestDetail extends RequestSummary {
  message: { from: string; displayName: string; to: string; subject: string; body: string; receivedAt: string; threadId: string; attachments: Attachment[] };
  thread: ThreadMessage[];
  lines: RequestLine[]; steps: Step[]; findings: Finding[];
  proposal: Proposal|null; proposalHistory: Proposal[];
  decisions: Decision[]; transitions: Transition[]; partnerExchanges: PartnerExchange[];
  outcome: Outcome|null; approval: ApprovalInfo|null;
  versions: { profileVersion: string; packVersion: string; policyVersion: string; policyHash: string };
  correlationId: string; costEur: number; processingSeconds: number|null; humanWaitSeconds: number;
  comments: { at: string; user: string; text: string }[];
}

export interface Kpis {
  touchlessRate: number; medianProcessingSeconds: number; blockedRequests: number; blockedValue: number;
  escalationRate: number; requestsToday: number; inFlight: number; awaitingApproval: number;
  autonomousAnswerRate: number; costPerRequestEur: number; hoursSaved: number; valueProtectedEur: number;
  byState: Partial<Record<State, number>>; byType: Partial<Record<RequestType, number>>; byChannel: Partial<Record<Channel, number>>;
  throughput: { t: string; received: number; completed: number }[];   // last 24 buckets of 15 minutes
}

export interface AgentInfo { id: string; name: string; role: string; modelTier: ModelTier; model: string|null;
  hostedAgent: string|null;   // Foundry hosted agent serving the model calls; null = runs in the API
  autonomy: 'read_only'|'propose_only'|'write'; tools: string[]; manifestVersion: string;
  calls: number; errors: number; errorRate: number; avgLatencyMs: number; p95LatencyMs: number; escalations: number;
  costEur: number; health: 'healthy'|'degraded'|'down'; lastActiveAt: string|null; }

export interface Alert { alertId: string; type: 'sla-at-risk'|'sla-breached'|'request-blocked'|'step-failed'|'agent-degraded'|'safety-event';
  severity: 'info'|'warning'|'critical'; requestId: string|null; agentId: string|null; title: string; detail: string;
  raisedAt: string; acknowledged: boolean; recipients: string[]; }

export interface AuditRecord { seq: number; at: string; requestId: string|null; actorType: 'agent'|'human'|'system'; actorId: string;
  action: string; detail: string; reason: string|null; inputs: Record<string, unknown>|null; prevHash: string; hash: string; }

export interface Settings { a2aEnabled: boolean; llmEnabled: boolean; demoSpeed: number; liveTraffic: boolean; liveTrafficIntervalSec: number;
  activeProfile: string; autonomyPaused: Partial<Record<RequestType, boolean>>; estateLatencyMs: number;
  failures: { erp: boolean; wms: boolean; crm: boolean; supplier: boolean; carrier: boolean }; }

export interface Profile { id: string; version: string; label: string; description: string; autonomyCeiling: 'assist'|'human-in-the-loop'|'human-on-the-loop'|'autonomous';
  compliance: string; requesterTone: string; thresholds: { autonomousMaxValue: number; simpleApprovalMaxValue: number; maxPriceVariancePctSimple: number; minExtractionConfidence: number }; }

export interface Scenario { id: string; title: string; useCase: string; description: string; priority: 'MVP'|'V1'|'V2';
  expected: string; variants: string[]; lastRequestId: string|null; }

export interface Health { status: 'ok'|'degraded'; version: string; foundry: { enabled: boolean; connected: boolean; endpoint: string|null; project: string|null; models: Record<string,string> };
  contentSafety: { enabled: boolean; connected: boolean }; estate: 'up'|'down'; partners: 'up'|'down'; startedAt: string; }

// ---------------------------------------------------------------------------
// Response envelopes derived from contract section 5.2 and 5.3 (not in 5.1).
// ---------------------------------------------------------------------------

export type Command = 'approve'|'edit'|'reject'|'retry'|'reassign'|'cancel'|'comment'|'replay';
export interface CommandBody { command: Command; reason: string; instruction?: string; assignee?: string; }

export interface RequestFilters {
  state?: string; requestType?: string; channel?: string; requesterType?: string; processPattern?: string;
  autonomyLevel?: string; entity?: string; workstream?: string; slaStatus?: string; q?: string; limit?: number;
}

export interface AppConfig {
  profiles: Profile[];
  activeProfile: string;
  pack: { id: string; version: string; requestTypes: string[]; requiredCapabilities: string[]; optionalCapabilities: string[]; languages: string[] };
  policy: { version: string; hash: string; document: Record<string, unknown> };
  compliance: { id: string; version: string; ceilings: unknown; requirements: unknown };
  bindings: Record<string, string>;
}

export interface EstateSystem { system: string; label?: string; collections: string[]; }
export interface EstateColumn { key: string; label: string; }
export interface EstateRecord { _id: string; _updatedAt?: string; _createdByAgent?: boolean; [key: string]: unknown; }
export interface EstateCollection { columns: EstateColumn[]; items: EstateRecord[]; }
export interface EstateChange { system: string; collection: string; id: string; action: 'created'|'updated'; at: string; }

export interface AssistantAnswer { answer: string; references: { requestId: string; label: string }[]; grounded: boolean; model: string|null; }

export interface IntakeTestBody {
  channel: Channel; from: string; displayName: string; subject: string; body: string;
  attachments: { name: string; contentType: string; text: string }[]; threadId?: string;
}
export interface IntakeTestResult { requestId: string; duplicate: boolean; linkedTo: string|null; }

export interface ToastEvent { level: 'info'|'success'|'warning'|'error'; title: string; detail: string; requestId?: string; }
export interface StepEvent { requestId: string; step: Step; }
export interface HelloEvent { serverTime: string; settings: Settings; }
