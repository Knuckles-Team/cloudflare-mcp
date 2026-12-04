"""CONN-CLOUDFLARE-MCP-R014: the hot path over the served connector."""

import pytest
from edge_fixture import ZONE, FakeCloudflare, call, call_sync, payload


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R014")
def test_record_tls_and_mail_auth_journey(monkeypatch):
    api = FakeCloudflare()

    async def scenario(client):
        record = payload(
            await call(
                client,
                "edge_create_dns_record",
                {
                    "zone_id": ZONE,
                    "type": "A",
                    "name": "app.example.test",
                    "content": "192.0.2.5",
                    "proxied": True,
                },
            )
        )
        tls = payload(
            await call(client, "edge_set_tls_mode", {"zone_id": ZONE, "mode": "strict"})
        )
        routing = payload(
            await call(client, "edge_enable_email_routing", {"zone_id": ZONE})
        )
        published = payload(
            await call(client, "edge_publish_mail_auth_records", {"zone_id": ZONE})
        )
        verified = payload(
            await call(client, "edge_verify_mail_auth_records", {"zone_id": ZONE})
        )
        return record, tls, routing, published, verified

    record, tls, routing, published, verified = call_sync(monkeypatch, api, scenario)
    assert record["result"]["proxied"] is True
    assert tls["result"]["value"] == "strict" and api.tls == "strict"
    assert routing["result"]["enabled"] is True and api.routing is True
    assert sorted(published["result"]["published"]) == ["dkim", "dmarc", "spf"]
    assert verified["result"] == {"spf": "pass", "dkim": "pass", "dmarc": "pass"}
