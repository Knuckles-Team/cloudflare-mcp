"""CONN-CLOUDFLARE-MCP-R019: WAF and rate-limit rule tools."""

import pytest
from edge_fixture import ZONE, AuditLog, FakeCloudflare, call, call_sync, payload

RULESET = "rs1"
OLD = {
    "id": "r1",
    "expression": "ip.src eq 192.0.2.1",
    "action": "block",
    "description": "old",
}
RULE = {
    "zone_id": ZONE,
    "ruleset_id": RULESET,
    "expression": "ip.src eq 192.0.2.9",
    "rule_action": "block",
    "description": "new",
}


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R019")
def test_rule_writes_validate_expression_and_audit_old_and_new(monkeypatch):
    api = FakeCloudflare()
    api.extra[("GET", f"/zones/{ZONE}/rulesets/{RULESET}")] = {
        "id": RULESET,
        "rules": [OLD],
    }
    api.extra[("PATCH", f"/zones/{ZONE}/rulesets/{RULESET}/rules/r1")] = lambda body: {
        "id": RULESET,
        "rules": [{"id": "r1", **body}],
    }

    audit = AuditLog()

    async def scenario(client):
        listed = [
            await call(client, name, {"zone_id": ZONE})
            for name in (
                "edge_list_rulesets",
                "edge_list_firewall_rules",
                "edge_list_rate_limit_rules",
            )
        ]
        before = len(api.writes())
        refused = {
            "long": payload(
                await call(
                    client,
                    "edge_create_firewall_rule",
                    {**RULE, "expression": "x" * 5000},
                )
            ),
            "no action": payload(
                await call(
                    client, "edge_create_firewall_rule", {**RULE, "rule_action": ""}
                )
            ),
            "no description": payload(
                await call(
                    client, "edge_create_rate_limit_rule", {**RULE, "description": ""}
                )
            ),
        }
        assert len(api.writes()) == before
        created = [
            await call(client, "edge_create_firewall_rule", RULE),
            await call(
                client,
                "edge_create_rate_limit_rule",
                {**RULE, "ratelimit": {"period": 60, "requests_per_period": 10}},
            ),
        ]
        got = payload(
            await call(
                client,
                "edge_get_firewall_rule",
                {"zone_id": ZONE, "ruleset_id": RULESET, "rule_id": "r1"},
            )
        )
        with audit:
            await call(client, "edge_update_firewall_rule", {**RULE, "rule_id": "r1"})
            await call(
                client,
                "edge_delete_rate_limit_rule",
                {"zone_id": ZONE, "ruleset_id": RULESET, "rule_id": "r1"},
            )
        return listed, refused, created, got

    listed, refused, created, got = call_sync(monkeypatch, api, scenario)
    assert all(not r.is_error for r in listed + created)
    assert {v["code"] for v in refused.values()} == {
        "EXPRESSION_TOO_LONG",
        "INVALID_ARGUMENT",
    }
    assert got["result"]["expression"] == OLD["expression"]
    records = audit.records
    update = next(r for r in records if r["tool"] == "edge_update_firewall_rule")
    assert (
        update["old_rule"]["description"] == "old"
        and update["new_rule"]["description"] == "new"
    )
    delete = next(r for r in records if r["tool"] == "edge_delete_rate_limit_rule")
    assert delete["old_rule"]["id"] == "r1"
