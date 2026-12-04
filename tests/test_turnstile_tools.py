"""CONN-CLOUDFLARE-MCP-R020: Turnstile widget tools."""

import pytest
from edge_fixture import ACCOUNT, AuditLog, FakeCloudflare, call, call_sync, payload

WIDGET = {
    "sitekey": "sk-1",
    "name": "login",
    "domains": ["example.test"],
    "mode": "managed",
    "secret": "old-secret",
}
BASE = {"account_id": ACCOUNT}


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R020")
def test_secret_key_appears_only_in_the_rotate_result_and_never_in_audit(monkeypatch):
    api = FakeCloudflare()
    path = f"/accounts/{ACCOUNT}/challenges/widgets"
    api.extra[("GET", path)] = [WIDGET]
    api.extra[("GET", path + "/sk-1")] = WIDGET
    api.extra[("POST", path)] = lambda body: {**WIDGET, **body}
    api.extra[("PUT", path + "/sk-1")] = lambda body: {**WIDGET, **body}
    api.extra[("POST", path + "/sk-1/rotate_secret")] = {
        **WIDGET,
        "secret": "rotated-secret-value",
    }
    new = {**BASE, "name": "login", "domains": ["example.test"], "mode": "managed"}

    audit = AuditLog()

    async def scenario(client):
        before = len(api.writes())
        empty = [
            payload(
                await call(
                    client, "edge_create_turnstile_widget", {**new, "domains": []}
                )
            ),
            payload(
                await call(
                    client,
                    "edge_update_turnstile_widget",
                    {**new, "sitekey": "sk-1", "domains": []},
                )
            ),
        ]
        assert len(api.writes()) == before
        with audit:
            out = {
                "list": await call(client, "edge_list_turnstile_widgets", BASE),
                "get": await call(
                    client, "edge_get_turnstile_widget", {**BASE, "sitekey": "sk-1"}
                ),
                "create": await call(client, "edge_create_turnstile_widget", new),
                "update": await call(
                    client, "edge_update_turnstile_widget", {**new, "sitekey": "sk-1"}
                ),
                "rotate": await call(
                    client, "edge_rotate_turnstile_secret", {**BASE, "sitekey": "sk-1"}
                ),
                "delete": await call(
                    client, "edge_delete_turnstile_widget", {**BASE, "sitekey": "sk-1"}
                ),
            }
        return empty, out

    empty, out = call_sync(monkeypatch, api, scenario)
    assert [e["code"] for e in empty] == ["DOMAINS_EMPTY", "DOMAINS_EMPTY"]
    for name in ("list", "get", "create", "update", "delete"):
        assert "secret" not in str(payload(out[name])) and "old-secret" not in str(
            out[name].content
        )
    assert payload(out["get"])["result"]["sitekey"] == "sk-1"
    rotated = payload(out["rotate"])
    assert rotated["secret"] == "rotated-secret-value"
    assert "secret" not in rotated["result"]
    text = "\n".join(audit.lines)
    assert "edge_rotate_turnstile_secret" in text
    assert "rotated-secret-value" not in text and "old-secret" not in text
