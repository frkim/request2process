"""Shared route helpers: demo identity, problem details."""
from __future__ import annotations

from fastapi import Header
from fastapi.responses import JSONResponse

ROLES = {"viewer", "operator", "approver", "owner", "admin", "auditor"}


class Identity:
    def __init__(self, user: str, role: str):
        self.user = user
        self.role = role


def identity(x_demo_user: str | None = Header(default=None), x_demo_role: str | None = Header(default=None)) -> Identity:
    role = (x_demo_role or "admin").strip().lower()
    if role not in ROLES:
        role = "viewer"
    return Identity((x_demo_user or "supervisor@contoso-demo.example").strip(), role)


def problem(status: int, title: str, detail: str) -> JSONResponse:
    return JSONResponse({"type": "about:blank", "title": title, "status": status, "detail": detail}, status_code=status,
                        media_type="application/problem+json")


class ApiError(Exception):
    def __init__(self, status: int, title: str, detail: str):
        super().__init__(detail)
        self.status = status
        self.title = title
        self.detail = detail
