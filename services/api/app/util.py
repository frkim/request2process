"""Small shared helpers: time, ids, text normalisation."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
import uuid
from datetime import date, datetime, timedelta, timezone

UTC = timezone.utc


def utcnow() -> datetime:
    return datetime.now(UTC)


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def now_iso() -> str:
    return iso(utcnow())  # type: ignore[return-value]


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        v = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(v)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt
    except ValueError:
        return None


def add_business_days(start: date, days: int) -> date:
    current = start
    added = 0
    while added < days:
        current += timedelta(days=1)
        if current.weekday() < 5:
            added += 1
    return current


def business_day(days: int) -> str:
    return add_business_days(utcnow().date(), days).isoformat()


def fmt_date(value: str | None, language: str) -> str:
    if not value:
        return "-"
    try:
        d = date.fromisoformat(value[:10])
    except ValueError:
        return value
    if language == "en":
        return d.strftime("%d %b %Y")
    return d.strftime("%d/%m/%Y")


def fmt_money(value: float | None, language: str = "fr") -> str:
    if value is None:
        return "-"
    s = f"{value:,.2f}"
    if language in ("fr", "es"):
        sep = " " if language == "fr" else "."
        s = s.replace(",", "X").replace(".", ",").replace("X", sep)
        return f"{s} €"
    return f"€{s}"


def fmt_qty(value: float, language: str = "fr") -> str:
    v = int(value) if float(value).is_integer() else value
    s = f"{v:,}"
    if language == "fr":
        return s.replace(",", " ")
    if language == "es":
        return s.replace(",", ".")
    return s


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(text or "").lower()).strip()


def short_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:10]}"


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def jsonable(obj):
    return json.loads(json.dumps(obj, default=str))
