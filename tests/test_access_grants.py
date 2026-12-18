"""CONN-CLOUDFLARE-MCP-R018.1 to R018.7: the typed Access tools."""

import json

import pytest
from edge_fixture import ACCOUNT, FakeCloudflare, call, call_sync, payload

from cloudflare_mcp.access import MARKER_PREFIX, MARKER_TAG, app_name, is_marked

WILDCARD_APP = {
    "id": "app-wild",
    "name": "wild",
    "domain": "*.example.test",
    "session_duration": "24h",
}
SPECIFIC_APP = {
    "id": "app-specific",
    "name": "wiki",
    "domain": "wiki.example.test",
    "session_duration": "1h",
}
OTHER_APP = {
    "id": "app-other",
    "name": "other",
    "domain": "other.example.test",
    "session_duration": "24h",
}
WILD_POLICY = {
    "id": "p-wild",
    "name": "wild team",
    "decision": "allow",
    "include": [{"email_domain": {"domain": "example.test"}}],
}
SPECIFIC_POLICY = {
    "id": "p-1",
    "name": "wiki team",
    "decision": "allow",
    "include": [{"email": {"email": "person-one@example.test"}}],
}


def _hostname_api() -> FakeCloudflare:
    api = FakeCloudflare()
    api.extra[("GET", f"/accounts/{ACCOUNT}/access/apps")] = [
        WILDCARD_APP,
        SPECIFIC_APP,
        OTHER_APP,
    ]
    api.extra[("GET", f"/accounts/{ACCOUNT}/access/apps/app-wild/policies")] = [
        WILD_POLICY
    ]
    api.extra[("GET", f"/accounts/{ACCOUNT}/access/apps/app-specific/policies")] = [
        SPECIFIC_POLICY
    ]
    return api


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.1")
def test_a_specific_application_outranks_the_wildcard_for_a_hostname(monkeypatch):
    api = _hostname_api()

    async def scenario(client):
        found = payload(
            await call(
                client,
                "edge_access_find_for_hostname",
                {"account_id": ACCOUNT, "hostname": "wiki.example.test"},
            )
        )
        missing = payload(
            await call(
                client,
                "edge_access_find_for_hostname",
                {"account_id": ACCOUNT, "hostname": "none.uncovered.test"},
            )
        )
        bad = payload(
            await call(
                client,
                "edge_access_find_for_hostname",
                {"account_id": ACCOUNT, "hostname": "not a hostname"},
            )
        )
        return found, missing, bad

    found, missing, bad = call_sync(monkeypatch, api, scenario)
    apps = found["result"]["applications"]
    assert [app["id"] for app in apps] == ["app-specific", "app-wild"]
    assert apps[0]["effective"] is True
    assert apps[1]["effective"] is False
    assert apps[0]["session_duration"] == "1h"
    assert apps[0]["policies"][0]["include_types"] == {"email": 1}
    assert apps[1]["policies"][0]["include_types"] == {"email_domain": 1}
    assert missing["code"] == "ACCESS_NO_APPLICATION"
    assert bad["code"] == "INVALID_HOSTNAME"
    assert api.writes() == []


TEAM_POLICY = {
    "id": "p-1",
    "name": "team",
    "decision": "allow",
    "include": [
        {"email": {"email": "person-one@example.test"}},
        {"email_domain": {"domain": "example.test"}},
        {"group": {"id": "g-1"}},
        {"everyone": {}},
    ],
    "exclude": [{"email": {"email": "person-two@example.test"}}],
    "require": [{"common_name": {"common_names": ["ci.example.test"]}}],
}
GATE_POLICY = {
    "id": "p-2",
    "name": "gate",
    "decision": "deny",
    "include": [{"email": {"email": "person-three@example.test"}}],
}
RULES_APP = {"id": "app-1", "name": "wiki", "domain": "wiki.example.test"}
MIRROR_APP = {"id": "app-3", "name": "mirror", "domain": "mirror.example.test"}
TWIN_POLICY = {
    "id": "p-3",
    "name": "team",
    "decision": "allow",
    "include": [{"email": {"email": "person-four@example.test"}}],
}


def _rules_api() -> FakeCloudflare:
    api = FakeCloudflare()
    api.extra[("GET", f"/accounts/{ACCOUNT}/access/apps")] = [RULES_APP]
    api.extra[("GET", f"/accounts/{ACCOUNT}/access/apps/app-1/policies")] = [
        TEAM_POLICY
    ]
    return api


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.2")
def test_policy_rules_are_typed_and_an_unknown_name_is_refused(monkeypatch):
    api = _rules_api()

    async def scenario(client):
        by_name = payload(
            await call(
                client,
                "edge_access_get_policy_rules",
                {"account_id": ACCOUNT, "policy_name": "team"},
            )
        )
        by_id = payload(
            await call(
                client,
                "edge_access_get_policy_rules",
                {"account_id": ACCOUNT, "policy_id": "p-1"},
            )
        )
        ghost = payload(
            await call(
                client,
                "edge_access_get_policy_rules",
                {"account_id": ACCOUNT, "policy_name": "ghost"},
            )
        )
        api.extra[("GET", f"/accounts/{ACCOUNT}/access/apps")] = [RULES_APP, MIRROR_APP]
        api.extra[("GET", f"/accounts/{ACCOUNT}/access/apps/app-3/policies")] = [
            TWIN_POLICY
        ]
        both = payload(
            await call(
                client,
                "edge_access_get_policy_rules",
                {"account_id": ACCOUNT, "policy_name": "team"},
            )
        )
        return by_name, by_id, ghost, both

    by_name, by_id, ghost, both = call_sync(monkeypatch, api, scenario)
    rules = by_name["result"]
    assert rules["policy_id"] == "p-1"
    assert rules["decision"] == "allow"
    assert [rule["type"] for rule in rules["include"]] == [
        "email",
        "email_domain",
        "group",
        "everyone",
    ]
    assert rules["include"][0]["email"] == {"email": "person-one@example.test"}
    assert rules["exclude"][0]["type"] == "email"
    assert [rule["type"] for rule in rules["require"]] == ["other"]
    assert by_id["result"] == rules
    assert ghost["code"] == "ACCESS_POLICY_NOT_FOUND"
    assert both["code"] == "ACCESS_POLICY_AMBIGUOUS"
    assert api.writes() == []


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.1")
def test_access_read_tools_are_declared_read_only(monkeypatch):
    from cloudflare_mcp.access import ACCESS_TOOLS

    async def scenario(client):
        return {tool.name: tool.annotations for tool in await client.list_tools()}

    tools = call_sync(monkeypatch, FakeCloudflare(), scenario)
    reads = [n for n in ACCESS_TOOLS if not n.endswith(("_grant", "_revoke"))]
    assert len(reads) == 2
    for name in reads:
        assert tools[name].readOnlyHint is True
        assert tools[name].destructiveHint is False


APPS = f"/accounts/{ACCOUNT}/access/apps"
ONE = "person-one@example.test"
TWO = "person-two@example.test"
HOSTS = ["wiki.example.test", "files.example.test"]


def _ok(value):
    return {"success": True, "errors": [], "result": value}


class AccessCloudflare(FakeCloudflare):
    """A provider with a stateful Access: applications, their policies and sessions."""

    def __init__(self) -> None:
        super().__init__()
        self.apps: dict[str, dict] = {}
        self.policies: dict[str, dict[str, dict]] = {}
        self.sessions_ended: list[str] = []

    def seed(self, app, policies):
        self.apps[app["id"]] = app
        self.policies[app["id"]] = {p["id"]: p for p in policies}

    def snapshot(self):
        return {
            "apps": {k: dict(v) for k, v in self.apps.items()},
            "policies": {
                k: {pid: dict(p) for pid, p in v.items()}
                for k, v in self.policies.items()
            },
        }

    def handle(self, request):
        method, path = request["method"], request["path"]
        body = request.get("body") or {}
        parts = (
            path.removeprefix(APPS).strip("/").split("/")
            if path.startswith(APPS)
            else None
        )
        if path == f"/accounts/{ACCOUNT}/access/organizations/revoke_user":
            self.requests.append(request)
            self.sessions_ended.append(body["email"])
            return {"success": True, "errors": [], "result": {}}
        if parts is None:
            return super().handle(request)
        self.requests.append(request)
        ok = _ok
        if parts == [""] and method == "GET":
            return ok(list(self.apps.values()))
        if parts == [""] and method == "POST":
            app_id = self._id()
            policies = body.pop("policies", [])
            self.seed(
                {"id": app_id, **body}, [{"id": self._id(), **p} for p in policies]
            )
            return ok(self.apps[app_id])
        app_id = parts[0]
        if len(parts) == 1 and method == "GET":
            return ok(self.apps[app_id])
        if len(parts) == 1 and method == "DELETE":
            self.apps.pop(app_id)
            self.policies.pop(app_id)
            return ok({"id": app_id})
        if parts[1:] == ["policies"] and method == "GET":
            return ok(list(self.policies[app_id].values()))
        if len(parts) == 3 and method == "PUT":
            self.policies[app_id][parts[2]] = {"id": parts[2], **body}
            return ok(self.policies[app_id][parts[2]])
        raise AssertionError(f"unexpected request {method} {path}")

    def touched(self, app_id):
        return [r for r in self.writes() if f"{APPS}/{app_id}" in r["path"]]


def _emails(*addresses):
    return [{"email": {"email": a}} for a in addresses]


def _preexisting() -> AccessCloudflare:
    api = AccessCloudflare()
    api.seed(
        {"id": "app-wild", "name": "wild", "domain": "*.example.test"},
        [
            {
                "id": "pol-wild",
                "name": "team",
                "decision": "allow",
                "include": [{"email_domain": {"domain": "example.test"}}],
            }
        ],
    )
    api.seed(
        {"id": "app-catch", "name": "catch-all", "domain": "*"},
        [
            {
                "id": "pol-catch",
                "name": "all",
                "decision": "allow",
                "include": _emails(ONE),
            }
        ],
    )
    api.seed(
        {
            "id": "app-manual",
            "name": f"{MARKER_PREFIX}by-hand",
            "domain": "manual.example.test",
        },
        [
            {
                "id": "pol-manual",
                "name": "mine",
                "decision": "allow",
                "include": _emails(ONE),
            }
        ],
    )
    return api


def _marked(app_id, emails, hosts=("a.example.test",)):
    return (
        {
            "id": app_id,
            "name": f"{MARKER_PREFIX}{app_id}",
            "domain": hosts[0],
            "self_hosted_domains": list(hosts),
            "tags": [MARKER_TAG],
        },
        [
            {
                "id": f"pol-{app_id}",
                "name": "allow",
                "decision": "allow",
                "include": _emails(*emails),
            }
        ],
    )


def _grant(**changes):
    arguments = {
        "account_id": ACCOUNT,
        "emails": [ONE],
        "hostnames": HOSTS,
        "requested_hostnames": HOSTS,
    }
    return {**arguments, **changes}


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.3")
def test_grant_creates_one_marked_application_with_explicit_emails_and_reads_back(
    monkeypatch,
):
    api = _preexisting()

    async def scenario(client):
        return payload(
            await call(client, "edge_access_grant", _grant(emails=[ONE.upper(), TWO]))
        )

    result = call_sync(monkeypatch, api, scenario)["result"]
    assert result["changed"] is True
    writes = api.writes()
    assert [(w["method"], w["path"]) for w in writes] == [("POST", APPS)]
    created = api.apps[result["app_id"]]
    assert created["name"] == app_name([ONE, TWO], HOSTS)
    assert created["tags"] == [MARKER_TAG] and is_marked(created)
    assert sorted(created["self_hosted_domains"]) == sorted(HOSTS)
    (policy,) = api.policies[created["id"]].values()
    assert policy["decision"] == "allow"
    assert policy["include"] == _emails(ONE, TWO)
    assert any(
        r["method"] == "GET" and r["path"] == f"{APPS}/{created['id']}"
        for r in api.requests
    )


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.3")
def test_grant_refuses_broad_includes_and_unrequested_hostnames_before_any_write(
    monkeypatch,
):
    api = _preexisting()
    cases = {
        "domain": (_grant(emails=["@example.test"]), "ACCESS_INCLUDE_NOT_EXPLICIT"),
        "bare domain": (_grant(emails=["example.test"]), "ACCESS_INCLUDE_NOT_EXPLICIT"),
        "everyone": (_grant(emails=["everyone"]), "ACCESS_INCLUDE_NOT_EXPLICIT"),
        "wildcard": (_grant(emails=["*@example.test"]), "ACCESS_INCLUDE_NOT_EXPLICIT"),
        "star": (_grant(emails=["*"]), "ACCESS_INCLUDE_NOT_EXPLICIT"),
        "one bad in two": (
            _grant(emails=[ONE, "example.test"]),
            "ACCESS_INCLUDE_NOT_EXPLICIT",
        ),
        "wildcard host": (
            _grant(
                hostnames=["*.example.test"], requested_hostnames=["*.example.test"]
            ),
            "INVALID_HOSTNAME",
        ),
        "not requested": (
            _grant(hostnames=[*HOSTS, "other.example.test"]),
            "ACCESS_HOSTNAME_NOT_REQUESTED",
        ),
        "no emails": (_grant(emails=[]), "INVALID_ARGUMENT"),
        "no hosts": (_grant(hostnames=[]), "INVALID_ARGUMENT"),
    }

    async def scenario(client):
        return {
            name: payload(await call(client, "edge_access_grant", arguments))
            for name, (arguments, _) in cases.items()
        }

    before = api.snapshot()
    refused = call_sync(monkeypatch, api, scenario)
    for name, (_, code) in cases.items():
        assert refused[name]["refused"] is True and refused[name]["code"] == code, name
    assert api.writes() == []
    assert api.snapshot() == before


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.3")
def test_grant_is_idempotent_for_the_same_emails_and_hostnames(monkeypatch):
    api = _preexisting()

    async def scenario(client):
        first = payload(
            await call(client, "edge_access_grant", _grant(emails=[ONE, TWO]))
        )
        again = payload(
            await call(
                client,
                "edge_access_grant",
                _grant(emails=[TWO.upper(), ONE], hostnames=list(reversed(HOSTS))),
            )
        )
        return first, again

    first, again = call_sync(monkeypatch, api, scenario)
    assert first["result"]["changed"] is True
    assert again["result"] == {**first["result"], "changed": False}
    assert len(api.writes()) == 1


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.3")
def test_grant_refuses_a_same_named_application_without_the_marker(monkeypatch):
    api = AccessCloudflare()
    name = app_name([ONE], HOSTS)
    api.seed(
        {"id": "app-x", "name": name, "domain": HOSTS[0], "tags": ["other"]},
        [{"id": "p", "name": "p", "decision": "allow", "include": _emails(ONE)}],
    )

    async def scenario(client):
        return payload(await call(client, "edge_access_grant", _grant()))

    refused = call_sync(monkeypatch, api, scenario)
    assert refused["code"] == "ACCESS_APP_NOT_OWNED"
    assert api.writes() == []


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.3")
def test_grant_without_approval_writes_nothing(monkeypatch):
    api = _preexisting()

    async def scenario(client):
        return await client.call_tool(
            "edge_access_grant", _grant(), raise_on_error=False
        )

    result = call_sync(monkeypatch, api, scenario)
    assert (
        result.is_error or result.structured_content.get("code") == "WRITE_NOT_APPROVED"
    )
    assert api.writes() == []


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.6")
def test_the_marker_needs_both_the_name_prefix_and_the_tag():
    assert is_marked({"name": f"{MARKER_PREFIX}x", "tags": [MARKER_TAG]})
    assert is_marked({"name": f"{MARKER_PREFIX}x", "tags": [{"name": MARKER_TAG}]})
    assert not is_marked({"name": f"{MARKER_PREFIX}x", "tags": []})
    assert not is_marked({"name": f"{MARKER_PREFIX}x"})
    assert not is_marked({"name": "other", "tags": [MARKER_TAG]})
    assert app_name([ONE], HOSTS).startswith(MARKER_PREFIX)


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.4")
def test_revoke_removes_only_that_email_from_marked_applications_and_deletes_empty_ones(
    monkeypatch,
):
    api = _preexisting()
    api.seed(*_marked("app-a", [ONE, TWO]))
    api.seed(*_marked("app-b", [ONE]))
    api.seed(*_marked("app-c", [TWO]))

    async def scenario(client):
        revoked = payload(
            await call(
                client,
                "edge_access_revoke",
                {"account_id": ACCOUNT, "email": ONE.upper(), "end_sessions": True},
            )
        )
        again = payload(
            await call(
                client, "edge_access_revoke", {"account_id": ACCOUNT, "email": ONE}
            )
        )
        return revoked, again

    unmarked = {
        k: api.snapshot()["apps"][k] for k in ("app-wild", "app-catch", "app-manual")
    }
    revoked, again = call_sync(monkeypatch, api, scenario)
    result = revoked["result"]
    assert result["changed"] is True
    assert result["updated"] == ["app-a"] and result["deleted"] == ["app-b"]
    assert result["sessions_ended"] is True and api.sessions_ended == [ONE]
    assert api.policies["app-a"]["pol-app-a"]["include"] == _emails(TWO)
    assert "app-b" not in api.apps
    assert api.policies["app-c"]["pol-app-c"]["include"] == _emails(TWO)
    assert api.touched("app-c") == []
    for app_id, app in unmarked.items():
        assert api.apps[app_id] == app and api.touched(app_id) == []
    assert api.policies["app-manual"]["pol-manual"]["include"] == _emails(ONE)
    assert again["result"]["changed"] is False
    assert [r["method"] for r in api.writes()] == ["PUT", "DELETE", "POST"]


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.4")
def test_revoke_of_a_named_unmarked_application_is_refused_and_the_tool_is_destructive(
    monkeypatch,
):
    api = _preexisting()

    async def scenario(client):
        tools = {t.name: t for t in await client.list_tools()}
        refused = payload(
            await call(
                client,
                "edge_access_revoke",
                {"account_id": ACCOUNT, "email": ONE, "app_id": "app-manual"},
            )
        )
        bad = payload(
            await call(
                client,
                "edge_access_revoke",
                {"account_id": ACCOUNT, "email": "example.test"},
            )
        )
        unapproved = await client.call_tool(
            "edge_access_revoke",
            {"account_id": ACCOUNT, "email": ONE},
            raise_on_error=False,
        )
        return tools, refused, bad, unapproved

    tools, refused, bad, unapproved = call_sync(monkeypatch, api, scenario)
    assert refused["code"] == "ACCESS_APP_NOT_OWNED"
    assert bad["code"] == "INVALID_EMAIL"
    assert (
        unapproved.is_error
        or unapproved.structured_content.get("code") == "WRITE_NOT_APPROVED"
    )
    assert api.writes() == []
    assert tools["edge_access_revoke"].annotations.destructiveHint is True
    assert tools["edge_access_revoke"].annotations.readOnlyHint is False
    assert tools["edge_access_grant"].annotations.readOnlyHint is False
    assert tools["edge_access_grant"].annotations.destructiveHint is False


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.7")
def test_grant_and_revoke_never_write_to_a_preexisting_wildcard_application(
    monkeypatch,
):
    api = _preexisting()
    before = api.snapshot()

    async def scenario(client):
        granted = payload(
            await call(
                client,
                "edge_access_grant",
                _grant(
                    emails=[TWO],
                    hostnames=["wiki.example.test"],
                    requested_hostnames=["wiki.example.test"],
                ),
            )
        )
        revoked = payload(
            await call(
                client, "edge_access_revoke", {"account_id": ACCOUNT, "email": ONE}
            )
        )
        gone = payload(
            await call(
                client, "edge_access_revoke", {"account_id": ACCOUNT, "email": TWO}
            )
        )
        return granted, revoked, gone

    granted, revoked, gone = call_sync(monkeypatch, api, scenario)
    assert granted["result"]["changed"] is True
    assert revoked["result"]["changed"] is False
    assert gone["result"]["deleted"] == [granted["result"]["app_id"]]
    for app_id in ("app-wild", "app-catch", "app-manual"):
        assert api.touched(app_id) == []
    assert api.snapshot() == before
    first = api.writes()[0]
    assert (first["method"], first["path"]) == ("POST", APPS)


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R018.3")
def test_the_audit_record_holds_each_email_as_a_hash(monkeypatch):
    from edge_fixture import AuditLog

    api = AccessCloudflare()

    async def scenario(client):
        return payload(await call(client, "edge_access_grant", _grant(emails=[ONE])))

    with AuditLog() as audit:
        granted = call_sync(monkeypatch, api, scenario)
    (record,) = [r for r in audit.records if r["tool"] == "edge_access_grant"]
    assert ONE not in json.dumps(record)
    assert record["arguments"]["emails"][0].startswith("sha256:")
    assert record["applications"] == [granted["result"]["app_id"]]
