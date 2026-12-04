"""CONN-CLOUDFLARE-MCP-R017: tunnel configuration tools."""

import pytest
from edge_fixture import ACCOUNT, ZONE, FakeCloudflare, call, call_sync, payload

BASE = {"account_id": ACCOUNT, "tunnel_id": "t1"}
CATCH_ALL = {"service": "http_status:404"}


def _rules(*rules):
    return {**BASE, "ingress": list(rules)}


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R017")
def test_ingress_replace_validates_catch_all_and_scope_before_upstream(monkeypatch):
    api = FakeCloudflare()
    web = {"hostname": "app.example.test", "service": "http://localhost:8080"}

    async def scenario(client):
        reads = [
            await call(client, name, args)
            for name, args in (
                ("edge_list_tunnels", {"account_id": ACCOUNT}),
                ("edge_get_tunnel", BASE),
                ("edge_get_tunnel_ingress", BASE),
                ("edge_list_tunnel_connections", BASE),
            )
        ]
        writes_before = len(api.writes())
        refusals = {
            "no catch-all": payload(
                await call(client, "edge_replace_tunnel_ingress", _rules(web))
            ),
            "repeat": payload(
                await call(
                    client, "edge_replace_tunnel_ingress", _rules(web, web, CATCH_ALL)
                )
            ),
            "empty": payload(
                await call(client, "edge_replace_tunnel_ingress", _rules())
            ),
            "foreign zone": payload(
                await call(
                    client,
                    "edge_replace_tunnel_ingress",
                    _rules({**web, "zone_id": "zone-other"}, CATCH_ALL),
                )
            ),
        }
        assert len(api.writes()) == writes_before
        ok = payload(
            await call(
                client,
                "edge_replace_tunnel_ingress",
                _rules({**web, "zone_id": ZONE}, CATCH_ALL),
            )
        )
        return reads, refusals, ok

    reads, refusals, ok = call_sync(monkeypatch, api, scenario)
    assert all(not r.is_error for r in reads)
    assert {k: v["code"] for k, v in refusals.items()} == {
        "no catch-all": "INGRESS_INVALID",
        "repeat": "INGRESS_INVALID",
        "empty": "INGRESS_INVALID",
        "foreign zone": "SCOPE_NOT_ALLOWED",
    }
    put = api.writes()[-1]
    assert put["method"] == "PUT" and put["path"].endswith("/t1/configurations")
    assert put["body"]["config"]["ingress"][-1] == CATCH_ALL
    assert "zone_id" not in put["body"]["config"]["ingress"][0]
    assert "result" in ok
