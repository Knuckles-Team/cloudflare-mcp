"""CONN-CLOUDFLARE-MCP-R007: Email Routing."""

import pytest
from edge_fixture import ACCOUNT, ZONE, FakeCloudflare, call, call_sync, payload


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R007")
def test_routing_enable_rules_destinations(monkeypatch):
    api = FakeCloudflare()
    rule = {
        "matchers": [{"type": "literal", "field": "to", "value": "a@example.test"}],
        "actions": [{"type": "forward", "value": ["me@example.org"]}],
    }

    async def scenario(client):
        calls = [
            ("edge_enable_email_routing", {"zone_id": ZONE}),
            ("edge_get_email_routing", {"zone_id": ZONE}),
            ("edge_create_email_routing_rule", {"zone_id": ZONE, **rule}),
            ("edge_list_email_routing_rules", {"zone_id": ZONE}),
            (
                "edge_update_email_routing_rule",
                {"zone_id": ZONE, "rule_id": "r1", **rule},
            ),
            ("edge_delete_email_routing_rule", {"zone_id": ZONE, "rule_id": "r1"}),
            (
                "edge_create_email_routing_destination",
                {"account_id": ACCOUNT, "email": "me@example.org"},
            ),
            ("edge_list_email_routing_destinations", {"account_id": ACCOUNT}),
            (
                "edge_delete_email_routing_destination",
                {"account_id": ACCOUNT, "address_id": "d1"},
            ),
            ("edge_disable_email_routing", {"zone_id": ZONE}),
        ]
        return [payload(await call(client, n, a)) for n, a in calls]

    out = call_sync(monkeypatch, api, scenario)
    assert out[1]["result"]["enabled"] is True
    assert api.routing is False
    assert [
        (r["method"], r["path"].split("/email/routing")[1]) for r in api.requests
    ] == [
        ("POST", "/dns"),
        ("GET", ""),
        ("POST", "/rules"),
        ("GET", "/rules"),
        ("PUT", "/rules/r1"),
        ("DELETE", "/rules/r1"),
        ("POST", "/addresses"),
        ("GET", "/addresses"),
        ("DELETE", "/addresses/d1"),
        ("DELETE", "/dns"),
    ]
