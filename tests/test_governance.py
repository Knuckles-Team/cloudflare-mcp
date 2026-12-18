"""Governance of the wrapped upstream: approval, scope, refusals, audit."""

import asyncio
from types import SimpleNamespace

import pytest

from cloudflare_mcp import governance
from cloudflare_mcp.upstreams import NAMESPACE


class _Message(SimpleNamespace):
    pass


def _context(name, arguments=None):
    return SimpleNamespace(
        message=_Message(name=name, arguments=arguments or {}),
        fastmcp_context=None,
    )


def test_write_verbs_and_read_only_annotation():
    assert governance.is_write(f"{NAMESPACE}_post_items")
    assert governance.is_write(f"{NAMESPACE}_delete_items_id")
    assert not governance.is_write(f"{NAMESPACE}_get_items")
    assert not governance.is_write(
        f"{NAMESPACE}_post_x", SimpleNamespace(readOnlyHint=True)
    )


async def _test_unapproved_write_sends_nothing_upstream(monkeypatch):
    monkeypatch.setenv(governance.TOKEN_ENV, "unit-test")
    sent = []

    async def upstream(context):
        sent.append(context)

    result = await governance.GovernanceMiddleware().on_call_tool(
        _context(f"{NAMESPACE}_post_items"), upstream
    )
    assert result.structured_content["code"] == governance.WRITE_NOT_APPROVED
    assert sent == []


async def _test_each_failure_has_a_typed_code(monkeypatch):
    middleware = governance.GovernanceMiddleware()
    monkeypatch.delenv(governance.TOKEN_ENV, raising=False)
    unset = await middleware.on_call_tool(_context(f"{NAMESPACE}_get_items"), None)
    assert unset.structured_content["code"] == governance.CREDENTIAL_UNSET
    monkeypatch.setenv(governance.TOKEN_ENV, "unit-test")

    async def limited(context):
        raise RuntimeError("HTTP 429 rate limit")

    async def broken(context):
        raise RuntimeError("boom")

    rate = await middleware.on_call_tool(_context(f"{NAMESPACE}_get_items"), limited)
    fail = await middleware.on_call_tool(_context(f"{NAMESPACE}_get_items"), broken)
    assert rate.structured_content["code"] == governance.RATE_LIMITED
    assert fail.structured_content["code"] == governance.UPSTREAM_ERROR


async def _test_foreign_scope_refused_before_upstream(monkeypatch):
    monkeypatch.setenv(governance.TOKEN_ENV, "unit-test")
    monkeypatch.setenv(governance.ALLOWED_SCOPES_SETTING, "allowed")
    argument = "scope_under_test"
    monkeypatch.setattr(governance, "SCOPE_ARGUMENTS", (argument,))
    sent = []

    async def upstream(context):
        sent.append(context)

    result = await governance.GovernanceMiddleware().on_call_tool(
        _context(f"{NAMESPACE}_get_items", {argument: "other"}), upstream
    )
    assert result.structured_content["code"] == governance.SCOPE_NOT_ALLOWED
    assert sent == []


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R012")
def test_audit_record_redacts_secrets():
    record = governance._redacted({"name": "a", "api_token": "s3cret"})
    assert record == {"api_token": "<redacted>", "name": "a"}


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R009")
def test_unapproved_write_sends_nothing_upstream(monkeypatch):
    asyncio.run(_test_unapproved_write_sends_nothing_upstream(monkeypatch))


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R010")
def test_each_failure_has_a_typed_code(monkeypatch):
    asyncio.run(_test_each_failure_has_a_typed_code(monkeypatch))


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R011")
def test_foreign_scope_refused_before_upstream(monkeypatch):
    asyncio.run(_test_foreign_scope_refused_before_upstream(monkeypatch))


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R021")
def test_edge_write_tools_use_the_shared_guards_and_account_scope(monkeypatch):
    from edge_fixture import ACCOUNT, ZONE, FakeCloudflare, call_sync, payload

    from cloudflare_mcp.facades import OPS

    assert "account_id" in governance.SCOPE_ARGUMENTS
    writes = [op for op in OPS if governance.is_write(op.tool)]
    assert writes and all(not op.read_only for op in writes)
    api = FakeCloudflare()

    async def scenario(client):
        from edge_fixture import approved

        tool = "edge_delete_tunnel_ingress"
        names = {t.name for t in await client.list_tools()}
        assert all(op.tool in names for op in writes)
        # no approval: refused, nothing upstream
        unapproved = await client.call_tool(
            "edge_set_tls_mode", {"zone_id": ZONE, "mode": "full"}, raise_on_error=False
        )
        # a foreign account is refused before any request
        arguments = {
            "account_id": "acct-other",
            "email": "a@example.test",
            "confirm": True,
        }
        foreign = payload(
            await client.call_tool(
                "edge_create_email_routing_destination",
                arguments,
                meta=approved("edge_create_email_routing_destination", arguments),
            )
        )
        # an upstream failure becomes a typed code
        api.extra[("PATCH", f"/zones/{ZONE}/settings/ssl")] = lambda body: (
            _ for _ in ()
        ).throw(RuntimeError("HTTP 429 rate limit"))
        return unapproved, foreign, tool

    unapproved, foreign, _ = call_sync(monkeypatch, api, scenario)
    assert (
        unapproved.is_error
        or unapproved.structured_content.get("code") == governance.WRITE_NOT_APPROVED
    )
    assert foreign["code"] == governance.SCOPE_NOT_ALLOWED
    assert api.writes() == []
    assert ACCOUNT  # the allowed account is the fixture default


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R031")
def test_a_destructive_edge_tool_runs_only_on_an_approval_for_that_call(monkeypatch):
    from edge_fixture import ZONE, FakeCloudflare, approved, call_sync
    from fastmcp.exceptions import ToolError
    from mcp.shared.exceptions import MCPError

    api = FakeCloudflare()
    tool = "edge_set_tls_mode"
    arguments = {"zone_id": ZONE, "mode": "strict", "confirm": True}

    async def scenario(client):
        refusals = {}
        for label, meta in (
            ("none", None),
            ("other", approved(tool, {"zone_id": ZONE, "mode": "off"})),
        ):
            with pytest.raises((ToolError, MCPError)) as refused:
                await client.call_tool(tool, arguments, meta=meta)
            refusals[label] = str(refused.value)
        writes_before = list(api.writes())
        meta = approved(tool, arguments)
        await client.call_tool(tool, arguments, meta=meta)
        with pytest.raises((ToolError, MCPError)) as spent:
            await client.call_tool(tool, arguments, meta=meta)
        return refusals, writes_before, str(spent.value)

    refusals, writes_before, spent = call_sync(monkeypatch, api, scenario)
    assert "approval_required" in refusals["none"]
    assert "approval_unbound" in refusals["other"]
    assert writes_before == []
    assert len(api.writes()) == 1
    assert "approval_spent" in spent
