from __future__ import annotations

import itertools
import socket
import threading
import time
from typing import Any, Iterator

import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.capabilities import runtime
from app.main import app

_keys = itertools.count(1)


class Estate:
    """Thin helper around TestClient for capability calls."""

    def __init__(self, client: TestClient) -> None:
        self.client = client

    def call(self, capability: str, args: dict[str, Any] | None = None, *, key: str | None = None,
             write: bool = False, status: int = 200) -> dict[str, Any]:
        headers = {"X-Correlation-Id": "test-cid"}
        if write or key:
            headers["Idempotency-Key"] = key or f"test-key-{next(_keys)}"
        response = self.client.post(f"/capabilities/{capability}", json=args or {}, headers=headers)
        assert response.status_code == status, response.text
        return response.json()

    def ok(self, capability: str, args: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
        body = self.call(capability, args, **kwargs)
        assert body["ok"] is True, body
        return body["data"]

    def error(self, capability: str, args: dict[str, Any] | None = None, **kwargs: Any) -> str:
        body = self.call(capability, args, **kwargs)
        assert body["ok"] is False, body
        return body["error"]["code"]


@pytest.fixture()
def client() -> Iterator[TestClient]:
    runtime.reset()
    # No lifespan here: only the live server (below) runs the MCP session manager.
    yield TestClient(app)
    runtime.reset()


@pytest.fixture()
def estate(client: TestClient) -> Estate:
    return Estate(client)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def live_server() -> Iterator[str]:
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", lifespan="on"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not server.started:
        if time.time() > deadline:
            raise RuntimeError("uvicorn did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)
