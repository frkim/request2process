import pytest
from fastapi.testclient import TestClient

from app.main import app, store


@pytest.fixture()
def client():
    store.reset()
    with TestClient(app) as c:
        yield c
    store.reset()


@pytest.fixture()
def a2a(client):
    counter = {"n": 0}

    def call(system: str, data: dict, method: str = "message/send", expect_status: int = 200):
        counter["n"] += 1
        body = {"jsonrpc": "2.0", "id": str(counter["n"]), "method": method,
                "params": {"message": {"role": "user", "messageId": f"m-{counter['n']}",
                                       "parts": [{"kind": "data", "data": data}]}}}
        resp = client.post(f"/{system}/a2a", json=body)
        assert resp.status_code == expect_status, resp.text
        return resp.json()

    return call


@pytest.fixture()
def mcp(client):
    def call(capability: str, args: dict, expect_status: int = 200):
        resp = client.post(f"/capabilities/{capability}", json=args)
        assert resp.status_code == expect_status, resp.text
        return resp.json()

    return call
