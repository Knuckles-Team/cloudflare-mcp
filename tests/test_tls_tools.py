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
    for mode in ("full", "strict"):
        assert outcomes[mode][0]["result"]["value"] == mode and outcomes[mode][1] == 1
    for mode in ("off", "flexible"):
        assert (
            outcomes[mode][0]["code"] == "INSECURE_TLS_MODE" and outcomes[mode][1] == 0
        )
    for mode in ("bogus", "Full"):
        assert (
            outcomes[mode][0]["code"] == "INVALID_ARGUMENT" and outcomes[mode][1] == 0
        )
    assert api.tls == "strict"


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R023")
def test_insecure_tls_mode_refused(monkeypatch):
    api = FakeCloudflare()

    async def scenario(client):
        current = payload(await call(client, "edge_get_tls_mode", {"zone_id": ZONE}))
        refusals = {}
        for mode in ("off", "flexible"):
            before = len(api.writes())
            out = payload(
                await call(client, "edge_set_tls_mode", {"zone_id": ZONE, "mode": mode})
            )
            refusals[mode] = (out, len(api.writes()) - before)
        untouched = api.tls
        secure = payload(
            await call(client, "edge_set_tls_mode", {"zone_id": ZONE, "mode": "strict"})
        )
        return current, refusals, untouched, secure

    current, refusals, untouched, secure = call_sync(monkeypatch, api, scenario)
    assert current["result"]["value"] == "full"
    for mode in ("off", "flexible"):
        out, writes = refusals[mode]
        assert out["refused"] is True
        assert out["code"] == "INSECURE_TLS_MODE"
        assert "full" in out["detail"] and "strict" in out["detail"]
        assert writes == 0
    assert untouched == "full"
    assert secure["result"]["value"] == "strict"
    assert api.tls == "strict"
