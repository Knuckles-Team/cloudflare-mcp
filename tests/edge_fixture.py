"""A fixture provider: an MCP server whose ``execute`` tool answers like the provider API.

``FakeCloudflare`` keeps a small in-memory account (zones, DNS records, TLS mode,
Email Routing, rulesets) and records every API request it receives. The connector
under test is pointed at the fixture over streamable HTTP, exactly as in production.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import re
import socket
from typing import Any, Self

from fastmcp import Client, FastMCP
from scion_sdk.testing.approval import issue_approval

ZONE = "zone-1"
ACCOUNT = "acct-1"
REQUEST = re.compile(r"cloudflare\.request\((\{.*\})\)\s*$", re.DOTALL)


def envelope(result: Any, success: bool = True) -> dict[str, Any]:
    return {
        "success": success,
        "errors": [] if success else [{"code": 1000, "message": "failed"}],
        "result": result,
    }


class FakeCloudflare:
    """The provider API behind ``execute``: state plus a log of requests."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.records: dict[str, dict[str, Any]] = {}
        self.tls = "full"
        self.routing = False
        self.mail_records = [
            {
                "type": "TXT",
                "name": "example.test",
                "content": "v=spf1 include:_spf.mx.example.test ~all",
                "ttl": 1,
            },
            {
                "type": "TXT",
                "name": "cf2024-1._domainkey.example.test",
                "content": "v=DKIM1; p=KEY",
                "ttl": 1,
            },
            {
                "type": "TXT",
                "name": "_dmarc.example.test",
                "content": "v=DMARC1; p=none",
                "ttl": 1,
            },
        ]
        self.extra: dict[tuple[str, str], Any] = {}
        self._next = 0

    def writes(self) -> list[dict[str, Any]]:
        return [r for r in self.requests if r["method"] != "GET"]

    def _id(self) -> str:
        self._next += 1
        return f"id-{self._next}"

    def handle(self, request: dict[str, Any]) -> dict[str, Any]:
        self.requests.append(request)
        method, path = request["method"], request["path"]
        body = request.get("body") or {}
        key = (method, path)
        if key in self.extra:
            value = self.extra[key]
            return envelope(value(body) if callable(value) else value)
        dns = f"/zones/{ZONE}/dns_records"
        if path == dns and method == "GET":
            kind = (request.get("query") or {}).get("type")
            return envelope(
                [r for r in self.records.values() if not kind or r["type"] == kind]
            )
        if path == dns and method == "POST":
            record = {"id": self._id(), **body}
            self.records[record["id"]] = record
            return envelope(record)
        if path.startswith(dns + "/"):
            rid = path.rsplit("/", 1)[1]
            if method == "GET":
                return envelope(self.records[rid])
            if method == "PUT":
                self.records[rid] = {"id": rid, **body}
                return envelope(self.records[rid])
            if method == "DELETE":
                self.records.pop(rid, None)
                return envelope({"id": rid})
        ssl = f"/zones/{ZONE}/settings/ssl"
        if path == ssl:
            if method == "PATCH":
                self.tls = body["value"]
            return envelope({"id": "ssl", "value": self.tls})
        routing = f"/zones/{ZONE}/email/routing"
        if path == routing + "/dns" and method == "POST":
            self.routing = True
            return envelope({"enabled": True})
        if path == routing + "/dns" and method == "DELETE":
            self.routing = False
            return envelope({"enabled": False})
        if path == routing + "/dns" and method == "GET":
            return envelope({"record": self.mail_records})
        if path == routing:
            return envelope({"enabled": self.routing})
        if path == "/zones":
            return envelope([{"id": ZONE, "name": "example.test"}])
        if path == f"/zones/{ZONE}":
            return envelope({"id": ZONE, "name": "example.test"})
        return envelope({"path": path, "method": method})


def fixture_upstream(api: FakeCloudflare) -> FastMCP:
    upstream = FastMCP("fixture-provider")

    @upstream.tool
    def execute(
        code: str, account_id: str | None = None, truncate: bool = True
    ) -> dict:
        """Call the provider API."""
        found = REQUEST.search(code)
        assert found, code
        return api.handle(json.loads(found.group(1)))

    @upstream.tool
    def search(code: str, truncate: bool = True) -> dict:
        """Find endpoints."""
        return {"endpoints": []}

    @upstream.tool
    def docs() -> dict:
        """Read documentation."""
        return {"results": []}

    @upstream.tool
    def whoami() -> dict:
        """Identify the connection."""
        return {"id": ACCOUNT, "name": "fixture"}

    return upstream


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextlib.asynccontextmanager
async def served(
    monkeypatch, api: FakeCloudflare, *, scopes: str = f"{ZONE},{ACCOUNT}"
):
    """The connector served over MCP in front of the fixture provider."""
    import importlib

    monkeypatch.setenv("CLOUDFLARE_TOKEN", "unit-test-token")
    monkeypatch.setenv("CLOUDFLARE_ALLOWED_SCOPES", scopes)
    port = _free_port()
    task = asyncio.create_task(
        fixture_upstream(api).run_http_async(
            host="127.0.0.1", port=port, show_banner=False
        )
    )
    await asyncio.sleep(1.2)
    monkeypatch.setenv("CLOUDFLARE_UPSTREAM_URL", f"http://127.0.0.1:{port}/mcp")
    for name in (
        "cloudflare_mcp.upstreams",
        "cloudflare_mcp.governance",
        "cloudflare_mcp",
    ):
        importlib.reload(importlib.import_module(name))
    from scion_sdk.connector import build_server

    _, server = build_server("cloudflare_mcp", command_args=[])
    try:
        async with Client(server) as client:
            yield client
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task


def call_sync(monkeypatch, api, scenario, **kwargs):
    async def run():
        async with served(monkeypatch, api, **kwargs) as client:
            return await scenario(client)

    logging.getLogger("fastmcp").setLevel(logging.ERROR)
    return asyncio.run(run())


def approved(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """The request metadata that carries the SDK test approval for exactly this call."""
    return {"arbora/approval_ref": issue_approval(tool, arguments)}


def confirmed(arguments: dict[str, Any]) -> dict[str, Any]:
    """Arguments with the explicit write confirmation of a client that cannot be asked."""
    return {**arguments, "confirm": True}


async def call(client: Any, name: str, arguments: dict[str, Any] | None = None) -> Any:
    """Call a tool; a write carries the explicit confirmation."""
    from cloudflare_mcp.governance import is_write

    arguments = dict(arguments or {})
    if is_write(name):
        arguments["confirm"] = True
        return await client.call_tool(name, arguments, meta=approved(name, arguments))
    return await client.call_tool(name, arguments)


def payload(result: Any) -> Any:
    return result.structured_content


class AuditLog(logging.Handler):
    """Collects the connector's audit records as parsed JSON documents."""

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())

    @property
    def records(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.lines]

    def __enter__(self) -> Self:
        audit = logging.getLogger("cloudflare_mcp.audit")
        self._level = audit.level
        audit.setLevel(logging.INFO)
        audit.addHandler(self)
        return self

    def __exit__(self, *exc: object) -> None:
        audit = logging.getLogger("cloudflare_mcp.audit")
        audit.removeHandler(self)
        audit.setLevel(self._level)
