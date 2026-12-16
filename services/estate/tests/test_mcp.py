from __future__ import annotations

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.capabilities import CAPABILITIES


async def test_mcp_lists_tools_and_calls_party_resolve(live_server):
    async with streamablehttp_client(f"{live_server}/mcp") as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            assert names == {name.replace(".", "_") for name in CAPABILITIES}
            assert all(tool.description for tool in tools.tools)
            result = await session.call_tool("party_resolve", {"address": "commandes@elec-martin.example"})
            assert result.isError is False
            body = result.structuredContent
            assert body["ok"] is True and body["data"]["partyId"] == "C-10021"
            check = await session.call_tool("inventory_check", {
                "lines": [{"sku": "VLT-DJ16-1P", "quantity": 1000}], "preferredSite": "LYS"})
            assert check.structuredContent["data"]["lines"][0]["shortfall"] == 1000


async def test_mcp_trailing_slash_path(live_server):
    async with streamablehttp_client(f"{live_server}/mcp/") as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            assert (await session.list_tools()).tools


def test_mcp_endpoint_is_exact_path(live_server):
    response = httpx.post(f"{live_server}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
                          headers={"Accept": "application/json, text/event-stream"})
    assert response.status_code != 404
