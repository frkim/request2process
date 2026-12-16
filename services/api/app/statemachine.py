"""Request state machine (tech spec section 7). Illegal transitions are rejected."""
from __future__ import annotations

# Core transitions from diagram 5
CORE: dict[str, set[str]] = {
    "Received": {"Qualified", "Rejected"},
    "Qualified": {"Extracted"},
    "Extracted": {"Enriched", "AwaitingRequester"},
    "Enriched": {"Checked"},
    "Checked": {"ProposalReady", "AwaitingRequester"},
    "AwaitingRequester": {"Extracted", "Closed"},
    "ProposalReady": {"Executing", "AwaitingApproval"},
    "AwaitingApproval": {"Executing", "Escalated"},
    "Escalated": {"Executing", "Closed"},
    "Executing": {"Executed", "Failed"},
    "Failed": {"Escalated"},
    "Executed": {"Replied"},
    "Replied": {"Closed"},
    "Rejected": {"Closed"},
    "Closed": set(),
}

# Pack sub-paths (documented extensions; core states are never removed)
EXTENSIONS: dict[str, set[str]] = {
    "Received": {"Escalated"},          # FR-36 unsafe content: escalate instead of processing
    "Qualified": {"Escalated"},         # technical failure during extraction reads
    "Extracted": {"Escalated"},         # BR-01 unknown / unverified requester
    "Enriched": {"Escalated"},          # technical failure during checks
    "Checked": {"Escalated"},           # BR-10 not own order, technical failure
    "ProposalReady": {"Escalated", "Replied"},  # policy escalation level; inform pattern replies without write
    "AwaitingApproval": {"Closed"},     # cancelled by an operator before execution
    "Escalated": {"Qualified", "Extracted", "Enriched", "Checked"},  # retry resumes from the last checkpoint
}

ALLOWED: dict[str, set[str]] = {s: CORE.get(s, set()) | EXTENSIONS.get(s, set()) for s in CORE}


class IllegalTransition(Exception):
    def __init__(self, src: str, dst: str):
        super().__init__(f"Illegal transition {src} -> {dst}")
        self.src = src
        self.dst = dst


def can_transition(src: str, dst: str) -> bool:
    return dst in ALLOWED.get(src, set())


def check(src: str, dst: str) -> None:
    if not can_transition(src, dst):
        raise IllegalTransition(src, dst)
