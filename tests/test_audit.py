"""CONN-CLOUDFLARE-MCP-R012.1: the audit holds the old and new value of a DNS write."""

import pytest
from edge_fixture import ZONE, AuditLog, FakeCloudflare, call, call_sync


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R012.1")
def test_write_audit_record_has_old_and_new_value(monkeypatch):
    api = FakeCloudflare()
    api.records["r1"] = {
        "id": "r1",
        "type": "A",
        "name": "www.example.test",
        "content": "192.0.2.1",
        "proxied": False,
    }
    audit = AuditLog()

    async def scenario(client):
        with audit:
            await call(
                client,
                "edge_update_dns_record",
                {
                    "zone_id": ZONE,
                    "record_id": "r1",
                    "type": "A",
                    "name": "www.example.test",
                    "content": "192.0.2.2",
                    "proxied": True,
                },
            )
            await call(
                client, "edge_delete_dns_record", {"zone_id": ZONE, "record_id": "r1"}
            )

    call_sync(monkeypatch, api, scenario)
    update, delete = audit.records
    assert (
        update["zone"] == ZONE
        and update["record_name"] == "www.example.test"
        and update["type"] == "A"
    )
    assert update["old_value"] == "192.0.2.1"
    assert update["new_value"] == "192.0.2.2"
    assert delete["old_value"] == "192.0.2.2" and delete["new_value"] is None
    assert "unit-test-token" not in "\n".join(audit.lines)
