"""MCP server (official `mcp` SDK, FastMCP, streamable HTTP, stateless) exposing every capability as a tool."""

from __future__ import annotations

import contextlib
import uuid
from typing import Any, AsyncIterator

from mcp.server.fastmcp import FastMCP
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field
from starlette.types import Receive, Scope, Send

from .capabilities import execute

MCP_PATH = "/mcp"

mcp = FastMCP(
    "r2p-estate",
    instructions=(
        "Simulated third-party estate of Request2Process (SAP-style ERP, CRM, WMS, ITSM). "
        "Each tool returns the estate envelope {ok, data | error, system, latencyMs}. "
        "Write tools are idempotent on requestId."
    ),
    stateless_http=True,
    streamable_http_path=MCP_PATH,
    # Internal demo service reached through Container Apps host names: no DNS rebinding check.
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


class SkuQuantity(BaseModel):
    sku: str = Field(description="Material number, e.g. VLT-DJ16-1P")
    quantity: int = Field(description="Requested quantity in base units")


class OrderLine(BaseModel):
    sku: str
    quantity: int
    unitPrice: float | None = Field(default=None, description="Agreed unit price; defaults to the contract price")
    site: str | None = Field(default=None, description="Shipping site LYS, PNO or MRS; defaults to the preferred site")
    promisedDate: str | None = Field(default=None, description="ISO date; defaults to D+1 business day")


def _clean(values: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in values.items():
        if value is None:
            continue
        if isinstance(value, BaseModel):
            value = value.model_dump(exclude_none=True)
        elif isinstance(value, list):
            value = [v.model_dump(exclude_none=True) if isinstance(v, BaseModel) else v for v in value]
        out[key] = value
    return out


async def _call(capability: str, args: dict[str, Any], write: bool = False) -> dict[str, Any]:
    key = (args.get("requestId") or f"mcp-{uuid.uuid4()}") if write else None
    _, body = await execute(capability, _clean(args), idempotency_key=key, correlation_id=f"mcp-{uuid.uuid4()}")
    return body


@mcp.tool()
async def party_resolve(address: str) -> dict[str, Any]:
    """Resolve a sender e-mail address to a verified party of the CRM master (exact, case-insensitive)."""
    return await _call("party.resolve", {"address": address})


@mcp.tool()
async def contract_get(partyId: str) -> dict[str, Any]:
    """Get the sales contract of a party: price list, payment terms, incoterm, substitution and partial-delivery rules, preferred site, SLA, tier."""
    return await _call("contract.get", {"partyId": partyId})


@mcp.tool()
async def history_get(partyId: str) -> dict[str, Any]:
    """Get the CRM history of a party: recent orders, open cases, lifetime value and last contact."""
    return await _call("history.get", {"partyId": partyId})


@mcp.tool()
async def product_search(reference: str | None = None, ean: str | None = None, query: str | None = None) -> dict[str, Any]:
    """Search the ERP material master by reference, EAN-13 or free-text description (best 5 matches)."""
    return await _call("product.search", {"reference": reference, "ean": ean, "query": query})


@mcp.tool()
async def product_find_substitutes(sku: str) -> dict[str, Any]:
    """List declared-compatible substitutes of a material with compatibility score and list price delta."""
    return await _call("product.find_substitutes", {"sku": sku})


@mcp.tool()
async def inventory_check(lines: list[SkuQuantity], preferredSite: str | None = None) -> dict[str, Any]:
    """Check free stock (on hand minus allocated) per site for order lines, with shortfall at the preferred site."""
    return await _call("inventory.check", {"lines": lines, "preferredSite": preferredSite})


@mcp.tool()
async def sourcing_options(sku: str, quantity: int, targetSite: str) -> dict[str, Any]:
    """List inter-warehouse transfer options (source site, free quantity, cost, lead time) towards a target site."""
    return await _call("sourcing.options", {"sku": sku, "quantity": quantity, "targetSite": targetSite})


@mcp.tool()
async def price_get(partyId: str, skus: list[str]) -> dict[str, Any]:
    """Get contract and list prices of materials for a party (EUR)."""
    return await _call("price.get", {"partyId": partyId, "skus": skus})


@mcp.tool()
async def credit_get(partyId: str) -> dict[str, Any]:
    """Get the credit situation of a customer: limit, exposure, available amount and block status."""
    return await _call("credit.get", {"partyId": partyId})


@mcp.tool()
async def order_search(partyId: str | None = None, orderId: str | None = None) -> dict[str, Any]:
    """Search sales orders by order number and/or customer, with lines, status, delivery date and shipments."""
    return await _call("order.search", {"partyId": partyId, "orderId": orderId})


@mcp.tool()
async def order_create(partyId: str, lines: list[OrderLine], clientReference: str | None = None,
                       deliveryMode: str = "single", requestId: str | None = None) -> dict[str, Any]:
    """Create a sales order (allocates stock, updates CRM history). Idempotent on requestId. Compensation: order_cancel."""
    return await _call("order.create", {"partyId": partyId, "lines": lines, "clientReference": clientReference,
                                        "deliveryMode": deliveryMode, "requestId": requestId}, write=True)


@mcp.tool()
async def order_cancel(orderId: str, reason: str, requestId: str | None = None) -> dict[str, Any]:
    """Cancel a sales order that has not shipped yet and release its stock allocation."""
    return await _call("order.cancel", {"orderId": orderId, "reason": reason, "requestId": requestId}, write=True)


@mcp.tool()
async def order_update(orderId: str, changes: dict[str, Any], requestId: str | None = None) -> dict[str, Any]:
    """Change a sales order (lines, deliveryDate, site, deliveryMode, clientReference). Refused once shipped."""
    return await _call("order.update", {"orderId": orderId, "changes": changes, "requestId": requestId}, write=True)


@mcp.tool()
async def transfer_create(sku: str, quantity: int, fromSite: str, toSite: str, clientReference: str | None = None,
                          requestId: str | None = None) -> dict[str, Any]:
    """Book an inter-warehouse stock transfer; the quantity leaves the source site and is in transit to the target."""
    return await _call("transfer.create", {"sku": sku, "quantity": quantity, "fromSite": fromSite, "toSite": toSite,
                                           "clientReference": clientReference, "requestId": requestId}, write=True)


@mcp.tool()
async def invoice_get(invoiceId: str | None = None, orderId: str | None = None) -> dict[str, Any]:
    """Get invoices by invoice number or by sales order."""
    return await _call("invoice.get", {"invoiceId": invoiceId, "orderId": orderId})


@mcp.tool()
async def credit_note_propose(invoiceId: str, amount: float, reason: str, requestId: str | None = None) -> dict[str, Any]:
    """Create a draft credit note against an invoice (to be approved and posted by a human)."""
    return await _call("credit_note.propose", {"invoiceId": invoiceId, "amount": amount, "reason": reason,
                                               "requestId": requestId}, write=True)


@mcp.tool()
async def purchase_order_update(poId: str, newDate: str, newQuantity: int | None = None,
                                requestId: str | None = None) -> dict[str, Any]:
    """Update the confirmed date (and optionally quantity) of a purchase order and return impacted customer orders."""
    return await _call("purchase_order.update", {"poId": poId, "newDate": newDate, "newQuantity": newQuantity,
                                                 "requestId": requestId}, write=True)


@mcp.tool()
async def purchase_order_impact(poId: str, newDate: str) -> dict[str, Any]:
    """Preview (read only) the confirmed customer orders that a new purchase order date would delay."""
    return await _call("purchase_order.impact", {"poId": poId, "newDate": newDate})


@mcp.tool()
async def ticket_create(title: str, description: str, category: str = "service-request",
                        requestId: str | None = None, partyId: str | None = None) -> dict[str, Any]:
    """Create an ITSM ticket (service or internal request)."""
    return await _call("ticket.create", {"title": title, "description": description, "category": category,
                                         "requestId": requestId, "partyId": partyId}, write=True)


@mcp.tool()
async def schedule_slots(partyId: str, serviceType: str | None = None) -> dict[str, Any]:
    """List free technician slots in the next 10 business days for a service type."""
    return await _call("schedule.slots", {"partyId": partyId, "serviceType": serviceType})


@mcp.tool()
async def slot_book(slotId: str, partyId: str, requestId: str | None = None) -> dict[str, Any]:
    """Book a technician slot for a party."""
    return await _call("slot.book", {"slotId": slotId, "partyId": partyId, "requestId": requestId}, write=True)


class MCPEndpoint:
    """ASGI endpoint delegating to the session manager of the current application lifespan.

    A fresh StreamableHTTPSessionManager is created per lifespan because `run()` can only be
    called once per manager instance (tests start the application several times).
    """

    def __init__(self) -> None:
        self.manager: StreamableHTTPSessionManager | None = None

    @contextlib.asynccontextmanager
    async def lifespan(self) -> AsyncIterator[None]:
        manager = StreamableHTTPSessionManager(
            app=mcp._mcp_server,
            json_response=mcp.settings.json_response,
            stateless=mcp.settings.stateless_http,
            security_settings=mcp.settings.transport_security,
        )
        async with manager.run():
            self.manager = manager
            try:
                yield
            finally:
                self.manager = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.manager is None:
            await send({"type": "http.response.start", "status": 503,
                        "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body",
                        "body": b'{"ok":false,"error":{"code":"unavailable","message":"MCP not started"}}'})
            return
        await self.manager.handle_request(scope, receive, send)


mcp_endpoint = MCPEndpoint()
