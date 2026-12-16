"""KPI computation (FR-20, FR-44) from the in-memory requests."""
from __future__ import annotations

import statistics
from collections import Counter
from datetime import timedelta

from .store import store
from .util import iso, parse_iso, utcnow

BLOCKED_STATES = {"AwaitingApproval", "Escalated", "Failed"}


def compute() -> dict:
    reqs = list(store.requests.values())
    now = utcnow()
    closed = [r for r in reqs if r.state == "Closed" and r.request_type != "off-topic"
              and not any(t.to == "Rejected" for t in r.transitions)]
    touchless = [r for r in closed if r.touchless]
    proc = [r.processing_seconds for r in closed if r.processing_seconds is not None]
    blocked = [r for r in reqs if r.state in BLOCKED_STATES]
    escalated = [r for r in reqs if any(t.to == "Escalated" for t in r.transitions)]
    today = now.date()
    status = [r for r in reqs if r.request_type == "order-status-query" and r.state == "Closed"]
    status_auto = [r for r in status if r.touchless]
    costs = [r.cost_eur if r.cost_eur else sum(s.cost_eur for s in r.steps) for r in reqs]
    hours_saved = sum(0.5 if r.touchless else 0.3 for r in closed)
    value_protected = 0.0
    for r in reqs:
        for f in r.findings:
            if f.type == "price_variance":
                value_protected += abs(float(f.data.get("varianceAmount") or 0))
            elif f.type == "credit_limit":
                value_protected += float(f.data.get("excess") or f.data.get("orderValue") or 0)
        if any(f.type == "safety" for f in r.findings):
            value_protected += 5000.0
    buckets = []
    start = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0) - timedelta(minutes=15 * 23)
    for i in range(24):
        b0 = start + timedelta(minutes=15 * i)
        b1 = b0 + timedelta(minutes=15)
        rec = sum(1 for r in reqs if b0 <= (parse_iso(r.received_at) or now) < b1)
        comp = sum(1 for r in reqs if r.closed_at and b0 <= (parse_iso(r.closed_at) or now) < b1)
        buckets.append({"t": iso(b0), "received": rec, "completed": comp})
    return {
        "touchlessRate": round(len(touchless) / len(closed), 4) if closed else 0.0,
        "medianProcessingSeconds": round(statistics.median(proc), 1) if proc else 0.0,
        "blockedRequests": len(blocked),
        "blockedValue": round(sum(r.value or 0 for r in blocked), 2),
        "escalationRate": round(len(escalated) / len(reqs), 4) if reqs else 0.0,
        "requestsToday": sum(1 for r in reqs if (parse_iso(r.received_at) or now).date() == today),
        "inFlight": sum(1 for r in reqs if r.state not in ("Closed", "Rejected")),
        "awaitingApproval": sum(1 for r in reqs if r.state == "AwaitingApproval"),
        "autonomousAnswerRate": round(len(status_auto) / len(status), 4) if status else 0.0,
        "costPerRequestEur": round(sum(costs) / len(costs), 4) if costs else 0.0,
        "hoursSaved": round(hours_saved, 1),
        "valueProtectedEur": round(value_protected, 2),
        "byState": dict(Counter(r.state for r in reqs)),
        "byType": dict(Counter(r.request_type for r in reqs)),
        "byChannel": dict(Counter(r.channel for r in reqs)),
        "throughput": buckets,
    }
