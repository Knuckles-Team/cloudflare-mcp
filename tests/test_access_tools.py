"""CONN-CLOUDFLARE-MCP-R018: Access application and policy tools."""

import pytest
from edge_fixture import ACCOUNT, FakeCloudflare, call, call_sync, payload

ALLOW_TEAM = {
    "name": "team",
    "decision": "allow",
    "include": [{"email_domain": {"domain": "example.test"}}],
}
OPEN = {"name": "open", "decision": "allow", "include": [{"everyone": {}}]}
APP = {"account_id": ACCOUNT, "name": "wiki", "domain": "wiki.example.test"}


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018")
def test_application_without_policy_and_open_policy_are_refused(monkeypatch):
    api = FakeCloudflare()
    api.extra[("GET", f"/accounts/{ACCOUNT}/access/service_tokens")] = [
        {
            "id": "s1",
            "name": "ci",
            "client_id": "cid",
            "client_secret": "must-not-appear",
        }
    ]

    async def scenario(client):
        before = len(api.writes())
        refused = {
            "none": payload(
                await call(
                    client, "edge_create_access_application", {**APP, "policies": []}
                )
            ),
            "open": payload(
                await call(
                    client,
                    "edge_create_access_application",
                    {**APP, "policies": [OPEN]},
                )
            ),
            "update none": payload(
                await call(
                    client,
                    "edge_update_access_application",
                    {**APP, "app_id": "a1", "policies": []},
                )
            ),
            "open policy": payload(
                await call(
                    client,
                    "edge_create_access_policy",
                    {"account_id": ACCOUNT, "app_id": "a1", **OPEN},
                )
            ),
        }
        assert len(api.writes()) == before
        allowed = payload(
            await call(
                client,
                "edge_create_access_application",
                {**APP, "policies": [ALLOW_TEAM]},
            )
        )
        others = [
            await call(client, name, args)
            for name, args in (
                ("edge_list_access_applications", {"account_id": ACCOUNT}),
                (
                    "edge_get_access_application",
                    {"account_id": ACCOUNT, "app_id": "a1"},
                ),
                (
                    "edge_update_access_application",
                    {**APP, "app_id": "a1", "policies": [ALLOW_TEAM]},
                ),
                (
                    "edge_delete_access_application",
                    {"account_id": ACCOUNT, "app_id": "a1"},
                ),
                ("edge_list_access_policies", {"account_id": ACCOUNT, "app_id": "a1"}),
                (
                    "edge_get_access_policy",
                    {"account_id": ACCOUNT, "app_id": "a1", "policy_id": "p1"},
                ),
                (
                    "edge_create_access_policy",
                    {"account_id": ACCOUNT, "app_id": "a1", **ALLOW_TEAM},
                ),
                (
                    "edge_update_access_policy",
                    {
                        "account_id": ACCOUNT,
                        "app_id": "a1",
                        "policy_id": "p1",
                        **ALLOW_TEAM,
                    },
                ),
                (
                    "edge_delete_access_policy",
                    {"account_id": ACCOUNT, "app_id": "a1", "policy_id": "p1"},
                ),
            )
        ]
        tokens = payload(
            await call(
                client, "edge_list_access_service_tokens", {"account_id": ACCOUNT}
            )
        )
        return refused, allowed, others, tokens

    refused, allowed, others, tokens = call_sync(monkeypatch, api, scenario)
    assert refused["none"]["code"] == "APPLICATION_WITHOUT_POLICY"
    assert refused["update none"]["code"] == "APPLICATION_WITHOUT_POLICY"
    assert refused["open"]["code"] == "POLICY_OPEN_TO_EVERYONE"
    assert refused["open policy"]["code"] == "POLICY_OPEN_TO_EVERYONE"
    assert "result" in allowed and all(not r.is_error for r in others)
    assert tokens["result"][0]["client_id"] == "cid"
    assert "must-not-appear" not in str(tokens)
