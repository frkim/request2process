"""Pydantic v2 models of the control tower contract (section 5.1), serialised in camelCase."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr
from pydantic.alias_generators import to_camel

from .util import now_iso, utcnow, parse_iso, iso

State = Literal['Received', 'Qualified', 'Rejected', 'Extracted', 'Enriched', 'Checked', 'ProposalReady',
                'AwaitingRequester', 'AwaitingApproval', 'Escalated', 'Executing', 'Executed', 'Failed', 'Replied', 'Closed']
RequestType = Literal['sales-order', 'order-change', 'order-status-query', 'claim', 'supplier-confirmation',
                      'service-request', 'off-topic']
AutonomyLevel = Literal['autonomous', 'simple-approval', 'expert-approval', 'escalation']
ModelTier = Literal['rules', 'small', 'multimodal', 'standard', 'reasoning']

WAITING_STATES = {"AwaitingRequester", "AwaitingApproval", "Escalated", "Failed"}
TERMINAL_STATES = {"Closed", "Rejected"}


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, validate_assignment=False)

    def dump(self) -> dict:
        return self.model_dump(by_alias=True, mode="json")


class Requester(CamelModel):
    name: str = ""
    address: str = ""
    display_name: str = ""
    type: str = "unknown"
    party_id: Optional[str] = None
    verified: bool = False


class Attachment(CamelModel):
    name: str
    content_type: str = "application/pdf"
    size_bytes: int = 0
    pages: Optional[int] = None
    text: str = ""


class ThreadMessage(CamelModel):
    message_id: str
    direction: Literal['inbound', 'outbound']
    from_: str = Field(alias="from")
    to: str
    subject: str
    body: str
    at: str = Field(default_factory=now_iso)
    language: str = "fr"
    kind: Literal['request', 'reply', 'clarification', 'reminder', 'holding', 'escalation'] = "request"
    request_id: Optional[str] = None


class Message(CamelModel):
    from_: str = Field(alias="from")
    display_name: str = ""
    to: str = ""
    subject: str = ""
    body: str = ""
    received_at: str = Field(default_factory=now_iso)
    thread_id: str = ""
    attachments: list[Attachment] = Field(default_factory=list)


class ToolCall(CamelModel):
    capability: str
    route: Literal['mcp', 'a2a', 'rest'] = "rest"
    target: str = ""
    at: str = Field(default_factory=now_iso)
    duration_ms: int = 0
    ok: bool = True
    summary: str = ""


class Step(CamelModel):
    step_id: str
    name: str
    label: str
    agent_id: str
    status: Literal['pending', 'running', 'succeeded', 'failed', 'skipped', 'waiting'] = "pending"
    started_at: Optional[str] = None
    ended_at: Optional[str] = None
    duration_ms: Optional[int] = None
    outcome: Optional[str] = None
    confidence: Optional[float] = None
    cost_eur: float = 0.0
    model_tier: ModelTier = "rules"
    model: Optional[str] = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    attempts: int = 0
    error: Optional[str] = None


class RequestLine(CamelModel):
    line_no: int
    requested_ref: Optional[str] = None
    requested_description: str = ""
    resolved_sku: Optional[str] = None
    resolved_description: Optional[str] = None
    quantity: float = 0
    unit: str = "PCE"
    requested_price: Optional[float] = None
    contract_price: Optional[float] = None
    requested_date: Optional[str] = None
    promised_date: Optional[str] = None
    site: Optional[str] = None
    availability: Literal['available', 'partial', 'unavailable', 'unknown'] = "unknown"
    confidence: float = 0.0
    status: Literal['pending', 'ok', 'substituted', 'reallocated', 'split', 'backordered', 'needs-approval',
                    'rejected', 'confirmed'] = "pending"
    note: Optional[str] = None
    changed_by_step: Optional[str] = None
    _fields: dict = PrivateAttr(default_factory=dict)  # per-field confidence and extra parsing info


class Finding(CamelModel):
    finding_id: str
    type: Literal['price_variance', 'credit_limit', 'stock_shortfall', 'missing_data', 'reference_mismatch',
                  'discontinued_item', 'safety', 'unverified_requester', 'duplicate', 'technical', 'packaging_unit',
                  'evidence', 'order_status', 'supplier_delay']
    severity: Literal['low', 'medium', 'high', 'critical'] = "medium"
    raised_by: str
    line_no: Optional[int] = None
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    resolution: Optional[str] = None


class ProposalOption(CamelModel):
    option_id: str
    label: str
    kind: Literal['standard', 'transfer', 'split-delivery', 'substitution', 'credit-note', 'reply-only', 'po-update',
                  'slot-booking', 'change', 'escalation'] = "standard"
    cost_eur: float = 0.0
    lead_time_days: int = 0
    delivery_date: Optional[str] = None
    impact: str = ""
    selected: bool = False
    score: float = 0.0
    details: list[str] = Field(default_factory=list)
    _plan: dict = PrivateAttr(default_factory=dict)  # execution plan (internal)


class Proposal(CamelModel):
    proposal_id: str
    version: int = 1
    created_at: str = Field(default_factory=now_iso)
    summary: str = ""
    selected: ProposalOption
    alternatives: list[ProposalOption] = Field(default_factory=list)
    confidence: float = 0.9
    justification: str = ""
    cited_findings: list[str] = Field(default_factory=list)
    data_used: list[str] = Field(default_factory=list)
    total_value: Optional[float] = None
    autonomy_level: AutonomyLevel = "autonomous"
    routing_reasons: list[str] = Field(default_factory=list)
    edit_instruction: Optional[str] = None


class Decision(CamelModel):
    decision_id: str
    at: str = Field(default_factory=now_iso)
    actor_type: Literal['agent', 'human', 'system']
    actor_id: str
    action: Literal['auto-approve', 'approve', 'edit', 'reject', 'escalate', 'retry', 'cancel', 'reassign', 'comment', 'replay']
    reason: str
    edits: Optional[str] = None


class Transition(CamelModel):
    at: str = Field(default_factory=now_iso)
    from_: Optional[str] = Field(default=None, alias="from")
    to: str
    actor_id: str
    reason: str


class PartnerExchange(CamelModel):
    at: str = Field(default_factory=now_iso)
    partner: Literal['supplier', 'carrier']
    capability: str
    route: Literal['a2a', 'mcp']
    request: dict[str, Any] = Field(default_factory=dict)
    response: dict[str, Any] = Field(default_factory=dict)
    accepted_terms: Optional[str] = None
    within_policy: bool = True


class SorReference(CamelModel):
    system: str
    type: str
    id: str


class Outcome(CamelModel):
    sor_references: list[SorReference] = Field(default_factory=list)
    reply_message_id: Optional[str] = None
    processing_seconds: float = 0
    human_wait_seconds: float = 0
    touchless: bool = False


class ApprovalInfo(CamelModel):
    approver_group: str
    level: AutonomyLevel
    requested_at: str
    due_at: str
    sla_status: Literal['ok', 'at-risk', 'breached'] = "ok"
    reminder_sent: bool = False
    reassigned_to: Optional[str] = None
    card: dict[str, Any] = Field(default_factory=dict)


class Versions(CamelModel):
    profile_version: str = ""
    pack_version: str = ""
    policy_version: str = ""
    policy_hash: str = ""


class Comment(CamelModel):
    at: str = Field(default_factory=now_iso)
    user: str
    text: str


SUMMARY_FIELDS = [
    "requestId", "subject", "requester", "channel", "requestType", "processPattern", "workstream", "entity", "state",
    "autonomyLevel", "priority", "value", "currency", "language", "receivedAt", "updatedAt", "closedAt", "ageSeconds",
    "slaStatus", "slaDueAt", "owner", "scenarioId", "currentStep", "progress", "lineCount", "findingCount", "touchless",
    "sorReference", "profileId",
]


class Request(CamelModel):
    request_id: str
    subject: str = ""
    requester: Requester = Field(default_factory=Requester)
    channel: Literal['email', 'teams', 'portal', 'api', 'a2a'] = "email"
    request_type: RequestType = "sales-order"
    process_pattern: Literal['fulfil', 'inform', 'investigate', 'schedule', 'approve'] = "fulfil"
    workstream: Literal['order-to-cash', 'service', 'procure-to-pay'] = "order-to-cash"
    entity: str = "FR01"
    state: State = "Received"
    autonomy_level: Optional[AutonomyLevel] = None
    priority: Literal['low', 'normal', 'high', 'urgent'] = "normal"
    value: Optional[float] = None
    currency: Literal['EUR'] = "EUR"
    language: Literal['fr', 'en', 'es'] = "fr"
    received_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)
    closed_at: Optional[str] = None
    age_seconds: int = 0
    sla_status: Literal['ok', 'at-risk', 'breached'] = "ok"
    sla_due_at: Optional[str] = None
    owner: Optional[str] = None
    scenario_id: Optional[str] = None
    current_step: Optional[str] = None
    progress: float = 0.0
    line_count: int = 0
    finding_count: int = 0
    touchless: Optional[bool] = None
    sor_reference: Optional[str] = None
    profile_id: str = "key-account-hotl"

    message: Message
    thread: list[ThreadMessage] = Field(default_factory=list)
    lines: list[RequestLine] = Field(default_factory=list)
    steps: list[Step] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    proposal: Optional[Proposal] = None
    proposal_history: list[Proposal] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    transitions: list[Transition] = Field(default_factory=list)
    partner_exchanges: list[PartnerExchange] = Field(default_factory=list)
    outcome: Optional[Outcome] = None
    approval: Optional[ApprovalInfo] = None
    versions: Versions = Field(default_factory=Versions)
    correlation_id: str = ""
    cost_eur: float = 0.0
    processing_seconds: Optional[float] = None
    human_wait_seconds: float = 0.0
    comments: list[Comment] = Field(default_factory=list)

    # internal workflow state, never serialised
    _ctx: dict = PrivateAttr(default_factory=dict)
    _done: set = PrivateAttr(default_factory=set)
    _writes: dict = PrivateAttr(default_factory=dict)
    _flags: dict = PrivateAttr(default_factory=dict)
    _task: Any = PrivateAttr(default=None)
    _content_hash: str = PrivateAttr(default="")
    _wait_started: Optional[str] = PrivateAttr(default=None)
    _history: bool = PrivateAttr(default=False)

    def refresh(self) -> None:
        now = utcnow()
        received = parse_iso(self.received_at) or now
        end = parse_iso(self.closed_at) if self.closed_at else now
        self.age_seconds = max(0, int((end - received).total_seconds()))
        self.line_count = len(self.lines)
        self.finding_count = len(self.findings)
        self.cost_eur = round(sum(s.cost_eur for s in self.steps), 5)
        if self.approval and self.state == "AwaitingApproval":
            self.sla_due_at = self.approval.due_at
            self.sla_status = _sla(parse_iso(self.approval.requested_at) or received, parse_iso(self.approval.due_at), now)
            self.approval.sla_status = self.sla_status
        elif self.state not in TERMINAL_STATES and self.sla_due_at:
            self.sla_status = _sla(received, parse_iso(self.sla_due_at), now)

    def summary(self) -> dict:
        self.refresh()
        data = self.dump()
        return {k: data[k] for k in SUMMARY_FIELDS}

    def detail(self) -> dict:
        self.refresh()
        return self.dump()

    def step(self, name: str) -> Optional[Step]:
        for s in self.steps:
            if s.name == name:
                return s
        return None

    def touch(self) -> None:
        self.updated_at = now_iso()


def _sla(start, due, now) -> str:
    if due is None:
        return "ok"
    total = (due - start).total_seconds()
    if total <= 0:
        return "breached"
    elapsed = (now - start).total_seconds()
    if elapsed >= total:
        return "breached"
    if elapsed >= 0.75 * total:
        return "at-risk"
    return "ok"


class Failures(CamelModel):
    erp: bool = False
    wms: bool = False
    crm: bool = False
    supplier: bool = False
    carrier: bool = False


class Settings(CamelModel):
    a2a_enabled: bool = Field(default=True, alias="a2aEnabled")
    llm_enabled: bool = True
    demo_speed: float = 1.0
    live_traffic: bool = True
    live_traffic_interval_sec: float = 25.0
    active_profile: str = "key-account-hotl"
    autonomy_paused: dict[str, bool] = Field(default_factory=dict)
    estate_latency_ms: int = 0
    failures: Failures = Field(default_factory=Failures)


class Alert(CamelModel):
    alert_id: str
    type: Literal['sla-at-risk', 'sla-breached', 'request-blocked', 'step-failed', 'agent-degraded', 'safety-event']
    severity: Literal['info', 'warning', 'critical'] = "warning"
    request_id: Optional[str] = None
    agent_id: Optional[str] = None
    title: str
    detail: str = ""
    raised_at: str = Field(default_factory=now_iso)
    acknowledged: bool = False
    recipients: list[str] = Field(default_factory=list)


class AuditRecord(CamelModel):
    seq: int
    at: str
    request_id: Optional[str] = None
    actor_type: Literal['agent', 'human', 'system']
    actor_id: str
    action: str
    detail: str = ""
    reason: Optional[str] = None
    inputs: Optional[dict[str, Any]] = None
    prev_hash: str
    hash: str = ""


class CommandBody(CamelModel):
    command: str
    reason: Optional[str] = None
    instruction: Optional[str] = None
    assignee: Optional[str] = None


class IntakeAttachment(CamelModel):
    name: str
    content_type: str = "text/plain"
    text: str = ""
    pages: Optional[int] = None


class IntakeBody(CamelModel):
    channel: str = "email"
    from_: str = Field(alias="from")
    display_name: str = ""
    subject: str = ""
    body: str = ""
    attachments: list[IntakeAttachment] = Field(default_factory=list)
    thread_id: Optional[str] = None


__all__ = [n for n in dir() if not n.startswith("_")]
_ = iso
