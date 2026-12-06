"""Typed tools over the provider ``execute`` tool.

The provider publishes four tools; ``execute`` runs JavaScript against its API.
Every operation here is one typed tool: its arguments are checked, then one
``cloudflare.request`` call is sent through the provider ``execute`` tool. The
governance middleware wraps these tools like any other: write approval, the scope
allow list, typed refusals and audit all apply by tool name and argument name.

An operation is data (:class:`Op`): method, path, typed arguments, an optional
check that refuses before any upstream request, and an optional result filter.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar

from fastmcp.server.dependencies import get_context
from fastmcp.tools import Tool, ToolResult
from mcp.types import ToolAnnotations
from pydantic import Field
from scion_sdk.mcp.secret_redaction import secret_bearing_meta

from .upstreams import NAMESPACE

__all__ = [
    "EXPRESSION_LIMIT",
    "FACADE_TOOLS",
    "OPS",
    "PREFIX",
    "FacadeTool",
    "Op",
    "Refusal",
    "register_facades",
]

#: The provider namespace owns the ``cloudflare_`` prefix, so typed operations use their own.
PREFIX = "edge"
EXECUTE = f"{NAMESPACE}_execute"
EXPRESSION_LIMIT = 4096
PROXIABLE = ("A", "AAAA", "CNAME")
RECORD_TYPES = ("A", "AAAA", "CNAME", "TXT", "MX")
TLS_MODES = ("off", "flexible", "full", "strict")
#: The weak edge configurations of TLS_MODES; the set tool refuses them.
INSECURE_TLS_MODES = ("off", "flexible")
FIREWALL_PHASE = "http_request_firewall_custom"
RATE_LIMIT_PHASE = "http_ratelimit"

RECORD_TYPE_NOT_PROXIABLE = "RECORD_TYPE_NOT_PROXIABLE"
INVALID_ARGUMENT = "INVALID_ARGUMENT"
INSECURE_TLS_MODE = "INSECURE_TLS_MODE"
INGRESS_INVALID = "INGRESS_INVALID"
APPLICATION_WITHOUT_POLICY = "APPLICATION_WITHOUT_POLICY"
POLICY_OPEN_TO_EVERYONE = "POLICY_OPEN_TO_EVERYONE"
EXPRESSION_TOO_LONG = "EXPRESSION_TOO_LONG"
RULE_INCOMPLETE = "RULE_INCOMPLETE"
DOMAINS_EMPTY = "DOMAINS_EMPTY"
SCOPE_NOT_ALLOWED = "SCOPE_NOT_ALLOWED"


class Refusal(Exception):
    """A typed refusal raised before any upstream request."""

    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


def _s(description: str, **extra: Any) -> dict[str, Any]:
    return {"type": "string", "description": description, **extra}


def _o(description: str) -> dict[str, Any]:
    return {"type": "object", "description": description}


def _b(description: str) -> dict[str, Any]:
    return {"type": "boolean", "description": description}


def _i(description: str) -> dict[str, Any]:
    return {"type": "integer", "description": description}


def _a(description: str, item: str = "object") -> dict[str, Any]:
    return {"type": "array", "items": {"type": item}, "description": description}


ZONE = _s("Zone identifier.")
ACCOUNT = _s("Account identifier.")
RECORD = _s("DNS record identifier.")
TUNNEL = _s("Tunnel identifier.")
APP = _s("Access application identifier.")
POLICY = _s("Access policy identifier.")
RULESET = _s("Ruleset identifier.")
RULE = _s("Rule identifier.")
SITEKEY = _s("Turnstile widget site key.")
CONFIRM = _b("Confirm this write explicitly, for a client that cannot be asked.")

Plan = tuple[str, str, dict[str, Any], Any]


@dataclass(frozen=True)
class Op:
    """One typed operation: arguments, request plan, checks and result filter."""

    name: str
    description: str
    properties: dict[str, dict[str, Any]]
    required: tuple[str, ...]
    plan: Callable[[dict[str, Any]], Plan]
    check: Callable[[dict[str, Any]], None] | None = None
    clean: Callable[[Any], Any] | None = None
    #: name of the read operation whose result is the value before this write
    before: str | None = None
    #: audit fields from (arguments, old value, result)
    audit: Callable[[dict[str, Any], Any, Any], dict[str, Any]] | None = None
    sensitive: bool = False
    group: str = ""

    @property
    def tool(self) -> str:
        return f"{PREFIX}_{self.name}"

    @property
    def read_only(self) -> bool:
        return self.name.startswith(("list_", "get_"))


def _path(template: str, arguments: dict[str, Any]) -> str:
    return template.format(**{k: str(v) for k, v in arguments.items()})


def _get(template: str, *query: str) -> Callable[[dict[str, Any]], Plan]:
    def plan(a: dict[str, Any]) -> Plan:
        q = {k: a[k] for k in query if a.get(k) is not None}
        return "GET", _path(template, a), q, None

    return plan


def _send(
    method: str,
    template: str,
    *body: str,
    whole: str | None = None,
    rename: dict[str, str] | None = None,
) -> Callable[[dict[str, Any]], Plan]:
    names = rename or {}

    def plan(a: dict[str, Any]) -> Plan:
        payload = (
            a[whole]
            if whole
            else {names.get(k, k): a[k] for k in body if a.get(k) is not None}
        )
        return method, _path(template, a), {}, payload

    return plan


# ---------------------------------------------------------------- checks


def _need(a: dict[str, Any], *names: str) -> None:
    for name in names:
        if a.get(name) in (None, "", [], {}):
            raise Refusal(INVALID_ARGUMENT, f"{name} is required")


def _check_record(a: dict[str, Any]) -> None:
    if a.get("type") not in RECORD_TYPES:
        raise Refusal(
            INVALID_ARGUMENT, f"type must be one of {', '.join(RECORD_TYPES)}"
        )
    if a.get("proxied") and a.get("type") not in PROXIABLE:
        raise Refusal(
            RECORD_TYPE_NOT_PROXIABLE, f"a {a.get('type')} record cannot be proxied"
        )


def _check_tls(a: dict[str, Any]) -> None:
    mode = a.get("mode")
    if mode not in TLS_MODES:
        raise Refusal(INVALID_ARGUMENT, f"mode must be one of {', '.join(TLS_MODES)}")
    if mode in INSECURE_TLS_MODES:
        raise Refusal(
            INSECURE_TLS_MODE,
            f"{mode} is an insecure edge TLS mode; set full or strict instead",
        )


def _allowed_zones() -> frozenset[str]:
    from scion_sdk.config import setting

    raw = setting("CLOUDFLARE_ALLOWED_SCOPES", "")
    return frozenset(p.strip() for p in raw.split(",") if p.strip())


def _check_ingress(a: dict[str, Any]) -> None:
    rules = a.get("ingress") or []
    if not rules:
        raise Refusal(INGRESS_INVALID, "ingress needs at least the catch-all rule")
    last = rules[-1]
    if last.get("hostname") or not last.get("service"):
        raise Refusal(INGRESS_INVALID, "the last ingress rule must be a catch-all")
    seen: set[str] = set()
    allowed = _allowed_zones()
    for rule in rules:
        host = rule.get("hostname")
        if host:
            if host in seen:
                raise Refusal(INGRESS_INVALID, f"hostname {host} repeats")
            seen.add(host)
        zone = rule.get("zone_id")
        if zone is not None and str(zone) not in allowed:
            raise Refusal(
                SCOPE_NOT_ALLOWED, "an ingress rule names a zone outside the allow list"
            )


def _open_policy(policy: dict[str, Any]) -> bool:
    include = policy.get("include") or []
    narrowing = policy.get("require") or []
    everyone = any(isinstance(i, dict) and "everyone" in i for i in include)
    return everyone and not narrowing


def _check_policy(a: dict[str, Any]) -> None:
    if _open_policy(a):
        raise Refusal(
            POLICY_OPEN_TO_EVERYONE, "a policy that includes everyone needs a condition"
        )


def _check_application(a: dict[str, Any]) -> None:
    policies = a.get("policies") or []
    if not policies:
        raise Refusal(APPLICATION_WITHOUT_POLICY, "an application needs a policy")
    for policy in policies:
        if isinstance(policy, dict) and _open_policy(policy):
            raise Refusal(
                POLICY_OPEN_TO_EVERYONE,
                "a policy that includes everyone needs a condition",
            )


def _check_rule(a: dict[str, Any]) -> None:
    for name in ("expression", "rule_action", "description"):
        if not a.get(name):
            raise Refusal(RULE_INCOMPLETE, f"a rule needs {name}")
    if len(str(a["expression"])) > EXPRESSION_LIMIT:
        raise Refusal(
            EXPRESSION_TOO_LONG, f"expression is longer than {EXPRESSION_LIMIT}"
        )


def _check_domains(a: dict[str, Any]) -> None:
    if not a.get("domains"):
        raise Refusal(DOMAINS_EMPTY, "a widget needs at least one domain")


# ---------------------------------------------------------------- results


def _drop(*keys: str) -> Callable[[Any], Any]:
    def clean(value: Any) -> Any:
        if isinstance(value, list):
            return [clean(v) for v in value]
        if isinstance(value, dict):
            return {k: v for k, v in value.items() if k not in keys}
        return value

    return clean


def _rule_of(ruleset: Any, rule_id: str) -> Any:
    rules = (ruleset or {}).get("rules") or []
    return next((r for r in rules if r.get("id") == rule_id), None)


# ---------------------------------------------------------------- audit


def _dns_audit(a: dict[str, Any], old: Any, result: Any) -> dict[str, Any]:
    old = old if isinstance(old, dict) else {}
    new = result if isinstance(result, dict) else {}
    return {
        "zone": a.get("zone_id"),
        "record_name": new.get("name") or old.get("name") or a.get("name"),
        "type": new.get("type") or old.get("type") or a.get("type"),
        "old_value": old.get("content"),
        "new_value": new.get("content"),
    }


def _rule_audit(a: dict[str, Any], old: Any, result: Any) -> dict[str, Any]:
    new = None
    if isinstance(result, dict):
        new = _rule_of(result, a.get("rule_id") or "") or (
            (result.get("rules") or [None])[-1] if not a.get("rule_id") else None
        )
    return {"zone": a.get("zone_id"), "old_rule": old, "new_rule": new}


# ---------------------------------------------------------------- operations


def _ops() -> tuple[Op, ...]:
    ops: list[Op] = []

    def add(
        group: str,
        name: str,
        description: str,
        props: dict,
        required: tuple,
        plan,
        **kw: Any,
    ) -> None:
        ops.append(Op(name, description, props, required, plan, group=group, **kw))

    # zones (R003)
    add(
        "zones",
        "list_zones",
        "List the zones of the account.",
        {"name": _s("Filter by zone name."), "page": _i("Page number.")},
        (),
        _get("/zones", "name", "page"),
    )
    add(
        "zones",
        "get_zone",
        "Read one zone.",
        {"zone_id": ZONE},
        ("zone_id",),
        _get("/zones/{zone_id}"),
    )
    add(
        "zones",
        "get_zone_settings",
        "Read the settings of a zone.",
        {"zone_id": ZONE},
        ("zone_id",),
        _get("/zones/{zone_id}/settings"),
    )

    # DNS records (R004, R005)
    rec = {
        "zone_id": ZONE,
        "type": _s("Record type.", enum=list(RECORD_TYPES)),
        "name": _s("Record name."),
        "content": _s("Record content."),
        "ttl": _i("Time to live in seconds; 1 is automatic."),
        "proxied": _b("Route the record through the provider proxy."),
        "priority": _i("Priority, for MX records."),
    }
    add(
        "dns",
        "list_dns_records",
        "List DNS records of a zone, optionally of one type.",
        {
            "zone_id": ZONE,
            "type": _s("Record type.", enum=list(RECORD_TYPES)),
            "name": _s("Record name."),
        },
        ("zone_id",),
        _get("/zones/{zone_id}/dns_records", "type", "name"),
    )
    add(
        "dns",
        "get_dns_record",
        "Read one DNS record.",
        {"zone_id": ZONE, "record_id": RECORD},
        ("zone_id", "record_id"),
        _get("/zones/{zone_id}/dns_records/{record_id}"),
    )
    add(
        "dns",
        "create_dns_record",
        "Create a DNS record of kind A, AAAA, CNAME, TXT or MX.",
        rec,
        ("zone_id", "type", "name", "content"),
        _send(
            "POST",
            "/zones/{zone_id}/dns_records",
            "type",
            "name",
            "content",
            "ttl",
            "proxied",
            "priority",
        ),
        check=_check_record,
        audit=_dns_audit,
    )
    add(
        "dns",
        "update_dns_record",
        "Update a DNS record.",
        {**rec, "record_id": RECORD},
        ("zone_id", "record_id", "type", "name", "content"),
        _send(
            "PUT",
            "/zones/{zone_id}/dns_records/{record_id}",
            "type",
            "name",
            "content",
            "ttl",
            "proxied",
            "priority",
        ),
        check=_check_record,
        before="get_dns_record",
        audit=_dns_audit,
    )
    add(
        "dns",
        "delete_dns_record",
        "Delete a DNS record.",
        {"zone_id": ZONE, "record_id": RECORD},
        ("zone_id", "record_id"),
        _send("DELETE", "/zones/{zone_id}/dns_records/{record_id}"),
        before="get_dns_record",
        audit=_dns_audit,
    )

    # TLS mode (R006)
    add(
        "tls",
        "get_tls_mode",
        "Read the TLS mode of a zone.",
        {"zone_id": ZONE},
        ("zone_id",),
        _get("/zones/{zone_id}/settings/ssl"),
    )
    add(
        "tls",
        "set_tls_mode",
        "Set the TLS mode of a zone to full or strict; off and flexible are refused as insecure.",
        {"zone_id": ZONE, "mode": _s("TLS mode: full or strict.")},
        ("zone_id", "mode"),
        lambda a: (
            "PATCH",
            _path("/zones/{zone_id}/settings/ssl", a),
            {},
            {"value": a["mode"]},
        ),
        check=_check_tls,
        before="get_tls_mode",
    )

    # Email Routing (R007)
    er = "/zones/{zone_id}/email/routing"
    rule = {
        "zone_id": ZONE,
        "rule_id": _s("Routing rule identifier."),
        "name": _s("Rule name."),
        "matchers": _a("Matchers, such as a literal recipient address."),
        "actions": _a("Actions, such as forward to a destination address."),
        "enabled": _b("Whether the rule is active."),
        "priority": _i("Rule priority."),
    }
    add(
        "email",
        "get_email_routing",
        "Read the Email Routing status of a zone.",
        {"zone_id": ZONE},
        ("zone_id",),
        _get(er),
    )
    add(
        "email",
        "enable_email_routing",
        "Enable Email Routing for a zone.",
        {"zone_id": ZONE},
        ("zone_id",),
        _send("POST", er + "/dns"),
    )
    add(
        "email",
        "disable_email_routing",
        "Disable Email Routing for a zone.",
        {"zone_id": ZONE},
        ("zone_id",),
        _send("DELETE", er + "/dns"),
    )
    add(
        "email",
        "list_email_routing_rules",
        "List the routing rules of a zone.",
        {"zone_id": ZONE},
        ("zone_id",),
        _get(er + "/rules"),
    )
    add(
        "email",
        "create_email_routing_rule",
        "Create a routing rule.",
        {k: v for k, v in rule.items() if k != "rule_id"},
        ("zone_id", "matchers", "actions"),
        _send(
            "POST", er + "/rules", "name", "matchers", "actions", "enabled", "priority"
        ),
    )
    add(
        "email",
        "update_email_routing_rule",
        "Update a routing rule.",
        rule,
        ("zone_id", "rule_id", "matchers", "actions"),
        _send(
            "PUT",
            er + "/rules/{rule_id}",
            "name",
            "matchers",
            "actions",
            "enabled",
            "priority",
        ),
    )
    add(
        "email",
        "delete_email_routing_rule",
        "Delete a routing rule.",
        {"zone_id": ZONE, "rule_id": rule["rule_id"]},
        ("zone_id", "rule_id"),
        _send("DELETE", er + "/rules/{rule_id}"),
    )
    acct_er = "/accounts/{account_id}/email/routing/addresses"
    add(
        "email",
        "list_email_routing_destinations",
        "List the destination addresses of an account.",
        {"account_id": ACCOUNT},
        ("account_id",),
        _get(acct_er),
    )
    add(
        "email",
        "create_email_routing_destination",
        "Add a destination address to an account.",
        {"account_id": ACCOUNT, "email": _s("Destination address.")},
        ("account_id", "email"),
        _send("POST", acct_er, "email"),
    )
    add(
        "email",
        "delete_email_routing_destination",
        "Remove a destination address.",
        {"account_id": ACCOUNT, "address_id": _s("Destination address identifier.")},
        ("account_id", "address_id"),
        _send("DELETE", acct_er + "/{address_id}"),
    )

    # Tunnels (R017)
    tn = "/accounts/{account_id}/cfd_tunnel"
    add(
        "tunnels",
        "list_tunnels",
        "List the tunnels of an account.",
        {"account_id": ACCOUNT},
        ("account_id",),
        _get(tn),
    )
    add(
        "tunnels",
        "get_tunnel",
        "Read one tunnel.",
        {"account_id": ACCOUNT, "tunnel_id": TUNNEL},
        ("account_id", "tunnel_id"),
        _get(tn + "/{tunnel_id}"),
    )
    add(
        "tunnels",
        "get_tunnel_ingress",
        "Read the ingress rules of a tunnel.",
        {"account_id": ACCOUNT, "tunnel_id": TUNNEL},
        ("account_id", "tunnel_id"),
        _get(tn + "/{tunnel_id}/configurations"),
    )
    add(
        "tunnels",
        "replace_tunnel_ingress",
        "Replace the ingress rules of a tunnel; the last rule must be a catch-all and no hostname may repeat.",
        {
            "account_id": ACCOUNT,
            "tunnel_id": TUNNEL,
            "ingress": _a(
                "Ingress rules; each has a service and, except the last, a hostname."
            ),
        },
        ("account_id", "tunnel_id", "ingress"),
        lambda a: (
            "PUT",
            _path(tn + "/{tunnel_id}/configurations", a),
            {},
            {
                "config": {
                    "ingress": [
                        {k: v for k, v in r.items() if k != "zone_id"}
                        for r in a["ingress"]
                    ]
                }
            },
        ),
        check=_check_ingress,
        before="get_tunnel_ingress",
    )
    add(
        "tunnels",
        "list_tunnel_connections",
        "List the connections of a tunnel.",
        {"account_id": ACCOUNT, "tunnel_id": TUNNEL},
        ("account_id", "tunnel_id"),
        _get(tn + "/{tunnel_id}/connections"),
    )

    # Access (R018)
    ap = "/accounts/{account_id}/access/apps"
    app_props = {
        "account_id": ACCOUNT,
        "name": _s("Application name."),
        "domain": _s("Application domain."),
        "type": _s("Application type."),
        "session_duration": _s("Session duration."),
        "policies": _a("Policies of the application; at least one."),
    }
    add(
        "access",
        "list_access_applications",
        "List Access applications.",
        {"account_id": ACCOUNT},
        ("account_id",),
        _get(ap),
    )
    add(
        "access",
        "get_access_application",
        "Read one Access application.",
        {"account_id": ACCOUNT, "app_id": APP},
        ("account_id", "app_id"),
        _get(ap + "/{app_id}"),
    )
    add(
        "access",
        "create_access_application",
        "Create an Access application; it must have a policy.",
        app_props,
        ("account_id", "name", "domain", "policies"),
        _send("POST", ap, "name", "domain", "type", "session_duration", "policies"),
        check=_check_application,
    )
    add(
        "access",
        "update_access_application",
        "Update an Access application; it must keep a policy.",
        {**app_props, "app_id": APP},
        ("account_id", "app_id", "name", "domain", "policies"),
        _send(
            "PUT",
            ap + "/{app_id}",
            "name",
            "domain",
            "type",
            "session_duration",
            "policies",
        ),
        check=_check_application,
        before="get_access_application",
    )
    add(
        "access",
        "delete_access_application",
        "Delete an Access application.",
        {"account_id": ACCOUNT, "app_id": APP},
        ("account_id", "app_id"),
        _send("DELETE", ap + "/{app_id}"),
        before="get_access_application",
    )
    pol = {
        "account_id": ACCOUNT,
        "app_id": APP,
        "name": _s("Policy name."),
        "decision": _s("allow, deny, bypass or non_identity."),
        "include": _a("Include conditions."),
        "exclude": _a("Exclude conditions."),
        "require": _a("Require conditions."),
    }
    add(
        "access",
        "list_access_policies",
        "List the policies of an Access application.",
        {"account_id": ACCOUNT, "app_id": APP},
        ("account_id", "app_id"),
        _get(ap + "/{app_id}/policies"),
    )
    add(
        "access",
        "get_access_policy",
        "Read one Access policy.",
        {"account_id": ACCOUNT, "app_id": APP, "policy_id": POLICY},
        ("account_id", "app_id", "policy_id"),
        _get(ap + "/{app_id}/policies/{policy_id}"),
    )
    add(
        "access",
        "create_access_policy",
        "Create an Access policy; one that includes everyone needs a condition.",
        pol,
        ("account_id", "app_id", "name", "decision", "include"),
        _send(
            "POST",
            ap + "/{app_id}/policies",
            "name",
            "decision",
            "include",
            "exclude",
            "require",
        ),
        check=_check_policy,
    )
    add(
        "access",
        "update_access_policy",
        "Update an Access policy.",
        {**pol, "policy_id": POLICY},
        ("account_id", "app_id", "policy_id", "name", "decision", "include"),
        _send(
            "PUT",
            ap + "/{app_id}/policies/{policy_id}",
            "name",
            "decision",
            "include",
            "exclude",
            "require",
        ),
        check=_check_policy,
        before="get_access_policy",
    )
    add(
        "access",
        "delete_access_policy",
        "Delete an Access policy.",
        {"account_id": ACCOUNT, "app_id": APP, "policy_id": POLICY},
        ("account_id", "app_id", "policy_id"),
        _send("DELETE", ap + "/{app_id}/policies/{policy_id}"),
        before="get_access_policy",
    )
    add(
        "access",
        "list_access_service_tokens",
        "List Access service tokens; no secret is returned.",
        {"account_id": ACCOUNT},
        ("account_id",),
        _get("/accounts/{account_id}/access/service_tokens"),
        clean=_drop("client_secret"),
    )

    # WAF and rate limits (R019)
    rs = "/zones/{zone_id}/rulesets"
    add(
        "waf",
        "list_rulesets",
        "List the rulesets of a zone.",
        {"zone_id": ZONE},
        ("zone_id",),
        _get(rs),
    )
    for kind, phase, noun, extra in (
        ("firewall", FIREWALL_PHASE, "custom firewall rule", {}),
        (
            "rate_limit",
            RATE_LIMIT_PHASE,
            "rate-limit rule",
            {
                "ratelimit": _o(
                    "Rate-limit settings: characteristics, period, requests_per_period."
                )
            },
        ),
    ):
        rp = {
            "zone_id": ZONE,
            "ruleset_id": RULESET,
            "expression": _s("Rule expression."),
            "rule_action": _s("Rule action, such as block or challenge."),
            "description": _s("Rule description."),
            **extra,
        }
        body = ("expression", "rule_action", "description", *extra)
        add(
            "waf",
            f"list_{kind}_rules",
            f"List the {noun}s of a zone.",
            {"zone_id": ZONE},
            ("zone_id",),
            _get(rs + f"/phases/{phase}/entrypoint"),
        )
        add(
            "waf",
            f"get_{kind}_rule",
            f"Read one {noun}.",
            {"zone_id": ZONE, "ruleset_id": RULESET, "rule_id": RULE},
            ("zone_id", "ruleset_id", "rule_id"),
            _get(rs + "/{ruleset_id}"),
            clean=None,
        )
        add(
            "waf",
            f"create_{kind}_rule",
            f"Create a {noun}; it needs an expression, an action and a description.",
            rp,
            ("zone_id", "ruleset_id", "expression", "rule_action", "description"),
            _send(
                "POST",
                rs + "/{ruleset_id}/rules",
                *body,
                rename={"rule_action": "action"},
            ),
            check=_check_rule,
            audit=_rule_audit,
        )
        add(
            "waf",
            f"update_{kind}_rule",
            f"Update a {noun}.",
            {**rp, "rule_id": RULE},
            (
                "zone_id",
                "ruleset_id",
                "rule_id",
                "expression",
                "rule_action",
                "description",
            ),
            _send(
                "PATCH",
                rs + "/{ruleset_id}/rules/{rule_id}",
                *body,
                rename={"rule_action": "action"},
            ),
            check=_check_rule,
            before=f"get_{kind}_rule",
            audit=_rule_audit,
        )
        add(
            "waf",
            f"delete_{kind}_rule",
            f"Delete a {noun}.",
            {"zone_id": ZONE, "ruleset_id": RULESET, "rule_id": RULE},
            ("zone_id", "ruleset_id", "rule_id"),
            _send("DELETE", rs + "/{ruleset_id}/rules/{rule_id}"),
            before=f"get_{kind}_rule",
            audit=_rule_audit,
        )

    # Turnstile (R020)
    ts = "/accounts/{account_id}/challenges/widgets"
    wid = {
        "account_id": ACCOUNT,
        "name": _s("Widget name."),
        "domains": _a("Domains the widget serves; at least one.", "string"),
        "mode": _s("managed, non-interactive or invisible."),
    }
    strip = _drop("secret")
    add(
        "turnstile",
        "list_turnstile_widgets",
        "List Turnstile widgets; each carries its site key and no secret.",
        {"account_id": ACCOUNT},
        ("account_id",),
        _get(ts),
        clean=strip,
    )
    add(
        "turnstile",
        "get_turnstile_widget",
        "Read one Turnstile widget; no secret is returned.",
        {"account_id": ACCOUNT, "sitekey": SITEKEY},
        ("account_id", "sitekey"),
        _get(ts + "/{sitekey}"),
        clean=strip,
    )
    add(
        "turnstile",
        "create_turnstile_widget",
        "Create a Turnstile widget; it needs at least one domain.",
        wid,
        ("account_id", "name", "domains", "mode"),
        _send("POST", ts, "name", "domains", "mode"),
        check=_check_domains,
        clean=strip,
    )
    add(
        "turnstile",
        "update_turnstile_widget",
        "Update a Turnstile widget; it needs at least one domain.",
        {**wid, "sitekey": SITEKEY},
        ("account_id", "sitekey", "name", "domains", "mode"),
        _send("PUT", ts + "/{sitekey}", "name", "domains", "mode"),
        check=_check_domains,
        clean=strip,
    )
    add(
        "turnstile",
        "delete_turnstile_widget",
        "Delete a Turnstile widget.",
        {"account_id": ACCOUNT, "sitekey": SITEKEY},
        ("account_id", "sitekey"),
        _send("DELETE", ts + "/{sitekey}"),
    )
    add(
        "turnstile",
        "rotate_turnstile_secret",
        "Rotate the secret of a Turnstile widget; the new secret key is returned once and is marked sensitive.",
        {
            "account_id": ACCOUNT,
            "sitekey": SITEKEY,
            "invalidate_immediately": _b("Invalidate the old secret at once."),
        },
        ("account_id", "sitekey"),
        _send("POST", ts + "/{sitekey}/rotate_secret", "invalidate_immediately"),
        sensitive=True,
    )
    return tuple(ops)


OPS: tuple[Op, ...] = _ops()
FACADE_TOOLS: tuple[str, ...] = tuple(op.tool for op in OPS)


# ---------------------------------------------------------------- tool


def _js(plan: Plan) -> str:
    method, path, query, body = plan
    request: dict[str, Any] = {"method": method, "path": path}
    if query:
        request["query"] = query
    if body is not None:
        request["body"] = body
    return (
        f"async () => await cloudflare.request({json.dumps(request, sort_keys=True)})"
    )


def _parse(result: ToolResult) -> Any:
    payload = result.structured_content
    if payload is None:
        text = "".join(getattr(c, "text", "") for c in result.content)
        payload = json.loads(text) if text else None
    if (
        isinstance(payload, dict)
        and "result" in payload
        and ("success" in payload or "errors" in payload)
    ):
        if payload.get("success") is False:
            raise RuntimeError(f"provider error: {payload.get('errors')}")
        return payload["result"]
    if isinstance(payload, dict) and payload.get("success") is False:
        raise RuntimeError(f"provider error: {payload.get('errors')}")
    return payload.get("result", payload) if isinstance(payload, dict) else payload


class FacadeTool(Tool):
    """One typed operation served as ``cloudflare_<name>``."""

    model_config: ClassVar[dict[str, Any]] = {"arbitrary_types_allowed": True}
    op: Any = Field(default=None, exclude=True)

    async def _upstream(self, plan: Plan, account_id: str | None = None) -> Any:
        server = get_context().fastmcp
        execute = await server.get_tool(EXECUTE)
        arguments: dict[str, Any] = {"code": _js(plan), "truncate": False}
        if account_id:
            arguments["account_id"] = account_id
        return _parse(await execute.run(arguments))

    async def read(self, name: str, arguments: dict[str, Any]) -> Any:
        """Run one read operation of the table (used for read-before-write)."""
        op = next(o for o in OPS if o.name == name)
        value = await self._upstream(op.plan(arguments))
        if name.startswith("get_") and "rule" in name:
            value = _rule_of(value, arguments.get("rule_id", ""))
        return op.clean(value) if op.clean else value

    async def audit_fields(
        self, arguments: dict[str, Any], result: Any
    ) -> dict[str, Any]:
        """Old and new values of a write, read before the call by :meth:`snapshot`."""
        return (self.op.audit or (lambda a, o, r: {}))(arguments, result[0], result[1])

    async def snapshot(self, arguments: dict[str, Any]) -> Any:
        """The value a write replaces; ``None`` when the write creates it."""
        if self.op is None or self.op.before is None:
            return None
        return await self.read(self.op.before, arguments)

    async def run(self, arguments: dict[str, Any]) -> ToolResult:
        op = self.op
        assert op is not None
        try:
            for name in op.required:
                if arguments.get(name) in (None, ""):
                    raise Refusal(INVALID_ARGUMENT, f"{name} is required")
            if op.check:
                op.check(arguments)
        except Refusal as refusal:
            payload = {"refused": True, "code": refusal.code, "detail": refusal.detail}
            return ToolResult(content=json.dumps(payload), structured_content=payload)
        value = await self._upstream(op.plan(arguments), arguments.get("account_id"))
        if op.name.startswith("get_") and op.name.endswith("_rule"):
            value = _rule_of(value, arguments.get("rule_id", ""))
        if op.clean:
            value = op.clean(value)
        payload: dict[str, Any] = {"result": value}
        meta = None
        if op.sensitive:
            # The one place a newly minted secret key leaves the connector: a
            # declared secret-bearing top-level field, never inside ``result``.
            body = dict(value) if isinstance(value, dict) else {}
            payload = {"result": body, "secret": body.pop("secret", None)}
            meta = secret_bearing_meta("secret")
        return ToolResult(
            content=json.dumps(payload), structured_content=payload, meta=meta
        )


def register_facades(ctx: Any) -> None:
    """Serve every operation of the table as a typed tool."""
    for op in OPS:
        properties = dict(op.properties)
        if not op.read_only:
            properties["confirm"] = CONFIRM
        annotations = ToolAnnotations(
            title=op.name.replace("_", " "),
            readOnlyHint=op.read_only,
            destructiveHint=op.name.startswith("delete_"),
            idempotentHint=op.read_only,
            openWorldHint=True,
        )
        ctx.server.add_tool(
            FacadeTool(
                name=op.tool,
                description=op.description,
                parameters={
                    "type": "object",
                    "properties": properties,
                    "required": list(op.required),
                },
                annotations=annotations,
                tags={"edge", op.group},
                op=op,
                **(
                    {
                        "meta": secret_bearing_meta("secret"),
                        "output_schema": {
                            "type": "object",
                            "properties": {
                                "result": {"type": "object"},
                                "secret": {"type": "string"},
                            },
                        },
                    }
                    if op.sensitive
                    else {}
                ),
            )
        )
