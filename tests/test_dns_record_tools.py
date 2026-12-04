"""CONN-CLOUDFLARE-MCP-R004 and R005: DNS record tools and the proxy flag."""

import pytest
from edge_fixture import ZONE, FakeCloudflare, call, call_sync, payload

DNS_TOOLS = {
    "edge_list_dns_records",
    "edge_get_dns_record",
    "edge_create_dns_record",
    "edge_update_dns_record",
    "edge_delete_dns_record",
}


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R004")
def test_one_tool_per_record_operation(monkeypatch):
    api = FakeCloudflare()

    async def scenario(client):
        tools = {t.name: t for t in await client.list_tools()}
        assert DNS_TOOLS <= set(tools)
        kinds = tools["edge_create_dns_record"].inputSchema["properties"]["type"][
            "enum"
        ]
        assert kinds == ["A", "AAAA", "CNAME", "TXT", "MX"]
        created = payload(
            await call(
                client,
                "edge_create_dns_record",
                {
                    "zone_id": ZONE,
                    "type": "A",
                    "name": "www.example.test",
                    "content": "192.0.2.1",
                },
            )
        )["result"]
        rid = created["id"]
        got = payload(
            await call(
                client, "edge_get_dns_record", {"zone_id": ZONE, "record_id": rid}
            )
        )
        listed = payload(
            await call(client, "edge_list_dns_records", {"zone_id": ZONE, "type": "A"})
        )
        await call(
            client,
            "edge_update_dns_record",
            {
                "zone_id": ZONE,
                "record_id": rid,
                "type": "A",
                "name": "www.example.test",
                "content": "192.0.2.2",
            },
        )
        await call(
            client, "edge_delete_dns_record", {"zone_id": ZONE, "record_id": rid}
        )
        return tools, got, listed

    tools, got, listed = call_sync(monkeypatch, api, scenario)
    assert got["result"]["content"] == "192.0.2.1" and len(listed["result"]) == 1
    assert [r["method"] for r in api.requests if "dns_records" in r["path"]][:2] == [
        "POST",
        "GET",
    ]
    assert [r["method"] for r in api.writes()] == ["POST", "PUT", "DELETE"]
    assert api.records == {}
    for name in DNS_TOOLS:
        reads = name.startswith(("edge_list", "edge_get"))
        assert bool(tools[name].annotations.readOnlyHint) is reads


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R005")
def test_proxied_flag_and_unproxiable_refusal(monkeypatch):
    api = FakeCloudflare()

    async def scenario(client):
        tools = {t.name: t for t in await client.list_tools()}
        for name in ("edge_create_dns_record", "edge_update_dns_record"):
            assert tools[name].inputSchema["properties"]["proxied"]["type"] == "boolean"
        ok = payload(
            await call(
                client,
                "edge_create_dns_record",
                {
                    "zone_id": ZONE,
                    "type": "A",
                    "name": "a.example.test",
                    "content": "192.0.2.1",
                    "proxied": True,
                },
            )
        )
        before = len(api.requests)
        refused = payload(
            await call(
                client,
                "edge_create_dns_record",
                {
                    "zone_id": ZONE,
                    "type": "TXT",
                    "name": "t.example.test",
                    "content": "x",
                    "proxied": True,
                },
            )
        )
        return ok, refused, before

    ok, refused, before = call_sync(monkeypatch, api, scenario)
    assert ok["result"]["proxied"] is True
    assert refused["code"] == "RECORD_TYPE_NOT_PROXIABLE"
    assert len(api.requests) == before
