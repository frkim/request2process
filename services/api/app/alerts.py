"""Alerts engine (functional spec 10.3) and background monitors: SLA, blocked requests, clarification timeouts, agent health."""
from __future__ import annotations

import asyncio
import logging
from typing import Optional

from . import config
from .audit import audit
from .bus import bus, emit_request, toast
from .models import Alert, WAITING_STATES, TERMINAL_STATES
from .store import store
from .util import parse_iso, short_id, utcnow

log = logging.getLogger("r2p.alerts")

RECIPIENTS = {
    "sla-at-risk": ["owner", "supervisor@contoso-demo.example"],
    "sla-breached": ["supervisor@contoso-demo.example", "supervisors-fr01@contoso-demo.example"],
    "request-blocked": ["operators-fr01@contoso-demo.example", "supervisor@contoso-demo.example"],
    "step-failed": ["operators-fr01@contoso-demo.example", "admin@contoso-demo.example"],
    "agent-degraded": ["admin@contoso-demo.example", "agent-coe@contoso-demo.example"],
    "safety-event": ["admin@contoso-demo.example", "security@contoso-demo.example"],
}


def raise_alert(atype: str, severity: str, title: str, detail: str = "", *, request_id: Optional[str] = None,
                agent_id: Optional[str] = None, key: Optional[str] = None, at: Optional[str] = None,
                recipients: Optional[list[str]] = None, publish: bool = True) -> Optional[Alert]:
    key = key or f"{atype}:{request_id}:{agent_id}"
    if key in store.alert_keys:
        return None
    store.alert_keys.add(key)
    rec = recipients or [r for r in RECIPIENTS.get(atype, []) if r != "owner"]
    if "owner" in RECIPIENTS.get(atype, []) and request_id and request_id in store.requests:
        owner = store.requests[request_id].owner
        if owner:
            rec = [owner] + rec
    alert = Alert(alert_id=f"AL-{short_id()[:8]}", type=atype, severity=severity, request_id=request_id,
                  agent_id=agent_id, title=title, detail=detail, recipients=rec)
    if at:
        alert.raised_at = at
    store.alerts.append(alert)
    if len(store.alerts) > 500:
        store.alerts = store.alerts[-400:]
    if publish:
        audit.append(actor_type="system", actor_id="alerts-engine", action=f"alert.{atype}", detail=title,
                     request_id=request_id, inputs={"severity": severity, "recipients": rec})
        bus.publish("alert.raised", alert.dump())
    return alert


def _speed() -> float:
    return max(0.1, store.settings.demo_speed)


async def check_once() -> None:
    from . import workflow
    from .policy import BACKUP_GROUP
    now = utcnow()
    for req in list(store.requests.values()):
        if req._history and req.state not in ("AwaitingApproval",):
            continue
        # approval SLA (FR-37)
        if req.state == "AwaitingApproval" and req.approval:
            start = parse_iso(req.approval.requested_at) or now
            due = parse_iso(req.approval.due_at) or now
            total = max(1.0, (due - start).total_seconds())
            frac = (now - start).total_seconds() / total
            if frac >= 0.75 and not req.approval.reminder_sent:
                req.approval.reminder_sent = True
                raise_alert("sla-at-risk", "warning", f"Approval SLA at risk — {req.request_id}",
                            f"{int(frac * 100)}% of the approval SLA elapsed; reminder sent to {req.approval.approver_group}",
                            request_id=req.request_id)
                audit.append(actor_type="agent", actor_id="business-assistant", action="approval.reminder",
                             request_id=req.request_id, detail=f"Reminder card re-sent to {req.approval.approver_group}")
                emit_request(req)
            if frac >= 1.0 and not req.approval.reassigned_to:
                req.approval.reassigned_to = BACKUP_GROUP
                req.owner = BACKUP_GROUP
                raise_alert("sla-breached", "critical", f"Approval SLA breached — {req.request_id}",
                            f"Not decided before {req.approval.due_at}; reassigned to backup group {BACKUP_GROUP}",
                            request_id=req.request_id)
                audit.append(actor_type="agent", actor_id="business-assistant", action="approval.reassigned",
                             request_id=req.request_id, detail=f"Reassigned to {BACKUP_GROUP} (SLA breached)")
                emit_request(req)
            continue
        if req._history:
            continue
        # clarification timeout (FR-38)
        if req.state == "AwaitingRequester":
            since = parse_iso(req._wait_started) or now
            waited = (now - since).total_seconds()
            if waited >= config.CLARIFICATION_REMINDER_SEC / _speed() and not req._flags.get("clarifReminder"):
                req._flags["clarifReminder"] = True
                await workflow.clarification_reminder(req)
            if waited >= config.CLARIFICATION_CLOSE_SEC / _speed() and not req._flags.get("clarifClosed"):
                req._flags["clarifClosed"] = True
                await workflow.clarification_timeout(req)
            continue
        # blocked: no progress outside waiting states
        if req.state not in WAITING_STATES and req.state not in TERMINAL_STATES:
            upd = parse_iso(req.updated_at) or now
            if (now - upd).total_seconds() >= config.BLOCKED_AFTER_SEC / _speed():
                raise_alert("request-blocked", "warning", f"Request blocked — {req.request_id}",
                            f"No progress since {req.updated_at} in state {req.state} ({req.current_step or '-'})",
                            request_id=req.request_id, key=f"blocked:{req.request_id}:{req.updated_at}")
    # agent health
    for agent_id, m in store.metrics.items():
        health = m.compute_health()
        if health != "healthy" and m.health == "healthy":
            raise_alert("agent-degraded", "warning" if health == "degraded" else "critical",
                        f"Agent {agent_id} {health}", f"Recent error rate {m.recent_error_rate():.0%} over the last "
                        f"{len(m.recent)} call(s)", agent_id=agent_id, key=f"agent:{agent_id}:{utcnow().strftime('%H')}")
            toast("warning", f"Agent {agent_id} {health}", f"error rate {m.recent_error_rate():.0%}")
        m.health = health


async def monitor_loop() -> None:
    while True:
        try:
            await check_once()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("alert monitor failed")
        await asyncio.sleep(3.0)
