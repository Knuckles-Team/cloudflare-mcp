"""CONN-CLOUDFLARE-MCP-R008: mail authentication records."""

import pytest
from edge_fixture import ZONE, FakeCloudflare, call, call_sync, payload


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R008")
def test_dkim_spf_dmarc_publish_and_verify(monkeypatch):
    api = FakeCloudflare()

    async def scenario(client):
        args = {"zone_id": ZONE}
        records = payload(await call(client, "edge_get_mail_auth_records", args))
        first = payload(await call(client, "edge_verify_mail_auth_records", args))
        # a record that exists with another value reads as a mismatch and is not overwritten
        api.records["x"] = {
            "id": "x",
            "type": "TXT",
            "name": "_dmarc.example.test",
            "content": "v=DMARC1; p=reject",
        }
        second = payload(await call(client, "edge_verify_mail_auth_records", args))
        published = payload(await call(client, "edge_publish_mail_auth_records", args))
        third = payload(await call(client, "edge_verify_mail_auth_records", args))
        return records, first, second, published, third

    records, first, second, published, third = call_sync(monkeypatch, api, scenario)
    assert set(records["result"]) == {"spf", "dkim", "dmarc"}
    assert first["result"] == {"spf": "missing", "dkim": "missing", "dmarc": "missing"}
    assert second["result"]["dmarc"] == "mismatch"
    assert sorted(published["result"]["published"]) == ["dkim", "spf"]
    assert third["result"] == {"spf": "pass", "dkim": "pass", "dmarc": "mismatch"}
    assert len([w for w in api.writes() if w["method"] == "POST"]) == 2
