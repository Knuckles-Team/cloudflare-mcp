"""CONN-CLOUDFLARE-MCP-R003: zone tools."""

import pytest
from edge_fixture import ZONE, FakeCloudflare, call_sync, payload


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R003")
def test_zone_reads_are_typed_reads(monkeypatch):
    api = FakeCloudflare()

    async def scenario(client):
        tools = {t.name: t for t in await client.list_tools()}
        read = {}
        for name, args in (
            ("edge_list_zones", {}),
            ("edge_get_zone", {"zone_id": ZONE}),
            ("edge_get_zone_settings", {"zone_id": ZONE}),
        ):
            assert tools[name].annotations.readOnlyHint is True
            assert tools[name].inputSchema["type"] == "object"
            read[name] = payload(await client.call_tool(name, args))
        return read

    read = call_sync(monkeypatch, api, scenario)
    assert read["edge_list_zones"]["result"][0]["id"] == ZONE
    assert read["edge_get_zone"]["result"]["id"] == ZONE
    assert api.writes() == []
    assert [r["path"] for r in api.requests] == [
        "/zones",
        f"/zones/{ZONE}",
        f"/zones/{ZONE}/settings",
    ]
