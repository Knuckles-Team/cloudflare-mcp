"""CONN-CLOUDFLARE-MCP-R006: TLS mode."""

import pytest
from edge_fixture import ZONE, FakeCloudflare, call, call_sync, payload


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R006")
def test_tls_mode_closed_set(monkeypatch):
    api = FakeCloudflare()

    async def scenario(client):
        current = payload(await call(client, "edge_get_tls_mode", {"zone_id": ZONE}))
        outcomes = {}
        for mode in ("off", "flexible", "full", "strict", "bogus", "Full"):
            before = len(api.writes())
            out = payload(
                await call(client, "edge_set_tls_mode", {"zone_id": ZONE, "mode": mode})
            )
            outcomes[mode] = (out, len(api.writes()) - before)
        return current, outcomes

    current, outcomes = call_sync(monkeypatch, api, scenario)
    assert current["result"]["value"] == "full"
    for mode in ("off", "flexible", "full", "strict"):
        assert outcomes[mode][0]["result"]["value"] == mode and outcomes[mode][1] == 1
    for mode in ("bogus", "Full"):
        assert (
            outcomes[mode][0]["code"] == "INVALID_ARGUMENT" and outcomes[mode][1] == 0
        )
    assert api.tls == "strict"
