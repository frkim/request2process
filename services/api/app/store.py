"""In-memory state: requests, alerts, mailbox, settings, agent metrics."""
from __future__ import annotations

import collections
import statistics
from typing import Optional

from . import config
from .agents.registry import AGENTS, AGENT_BY_ID, agent_model, hosted_agent
from .models import Alert, Request, Settings, ThreadMessage, TERMINAL_STATES
from .util import now_iso, parse_iso, utcnow


class AgentMetrics:
    def __init__(self) -> None:
        self.calls = 0
        self.errors = 0
        self.latencies: collections.deque = collections.deque(maxlen=500)
        self.recent: collections.deque = collections.deque(maxlen=40)  # (ok)
        self.escalations = 0
        self.cost = 0.0
        self.last_active: Optional[str] = None
        self.health = "healthy"

    def record(self, duration_ms: float, ok: bool, cost: float = 0.0, at: Optional[str] = None, escalated: bool = False) -> None:
        self.calls += 1
        if not ok:
            self.errors += 1
        if escalated:
            self.escalations += 1
        self.latencies.append(max(0.0, float(duration_ms)))
        self.recent.append(ok)
        self.cost += cost
        if at is None or self.last_active is None or (parse_iso(at) or utcnow()) > (parse_iso(self.last_active) or utcnow()):
            self.last_active = at or now_iso()

    def recent_error_rate(self) -> float:
        if not self.recent:
            return 0.0
        return sum(1 for ok in self.recent if not ok) / len(self.recent)

    def compute_health(self) -> str:
        rate = self.recent_error_rate()
        if len(self.recent) >= 3 and rate >= 0.5:
            return "down"
        if len(self.recent) >= 3 and rate >= 0.2:
            return "degraded"
        return "healthy"

    def info(self, agent_id: str) -> dict:
        a = AGENT_BY_ID[agent_id]
        lat = list(self.latencies)
        p95 = 0.0
        if lat:
            s = sorted(lat)
            p95 = s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]
        return {
            "id": a["id"], "name": a["name"], "role": a["role"], "modelTier": a["modelTier"],
            "model": agent_model(agent_id), "hostedAgent": hosted_agent(agent_id), "autonomy": a["autonomy"], "tools": a["tools"],
            "manifestVersion": a["manifestVersion"], "calls": self.calls, "errors": self.errors,
            "errorRate": round(self.errors / self.calls, 4) if self.calls else 0.0,
            "avgLatencyMs": round(statistics.fmean(lat), 1) if lat else 0.0, "p95LatencyMs": round(p95, 1),
            "escalations": self.escalations, "costEur": round(self.cost, 4), "health": self.compute_health(),
            "lastActiveAt": self.last_active,
        }


class Store:
    def __init__(self) -> None:
        self.started_at = now_iso()
        self.reset()

    def reset(self) -> None:
        self.requests: dict[str, Request] = {}
        self.seq = 0
        self.alerts: list[Alert] = []
        self.mailbox: list[ThreadMessage] = []
        self.settings = Settings(live_traffic=config.LIVE_TRAFFIC_DEFAULT)
        self.metrics: dict[str, AgentMetrics] = {a["id"]: AgentMetrics() for a in AGENTS}
        self.scenario_last: dict[str, str] = {}
        self.threads: dict[str, str] = {}
        self.hashes: dict[tuple[str, str], str] = {}
        self.alert_keys: set[str] = set()
        self.s6_clear_task = None

    def next_request_id(self, year: Optional[int] = None) -> str:
        self.seq += 1
        return f"REQ-{year or utcnow().year}-{self.seq:06d}"

    def add_request(self, req: Request) -> None:
        self.requests[req.request_id] = req
        self.prune()

    def prune(self) -> None:
        if len(self.requests) <= config.MAX_REQUESTS:
            return
        closed = sorted((r for r in self.requests.values() if r.state in TERMINAL_STATES),
                        key=lambda r: r.received_at)
        for r in closed[: len(self.requests) - config.MAX_REQUESTS]:
            self.requests.pop(r.request_id, None)

    def ordered(self) -> list[Request]:
        return sorted(self.requests.values(), key=lambda r: r.received_at, reverse=True)

    def add_mail(self, msg: ThreadMessage) -> None:
        self.mailbox.append(msg)
        if len(self.mailbox) > 1500:
            self.mailbox = self.mailbox[-1200:]


store = Store()
