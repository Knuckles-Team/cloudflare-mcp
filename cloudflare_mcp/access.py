"""Typed Access tools: read what guards a hostname, grant and revoke a person.

Every tool is a typed facade over the provider ``execute`` tool, like the edge
facades. The find tool matches application domains against a hostname, exact or
wildcard, most specific first; the rules tool reads one policy by id or name
and types every include, exclude and require rule. Both only read.

The grant tool creates one NEW Access application per request, whose include
rules are explicit emails only, and marks it. The revoke tool edits and deletes
only marked applications. No tool here ever edits an application or policy it
did not create, so a wildcard or catch-all application is never widened.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from fastmcp.tools import ToolResult
from mcp.types import ToolAnnotations

from .facades import CONFIRM, INVALID_ARGUMENT, PREFIX, FacadeTool, Op, Refusal, _get
from .governance import EFFECT_KEY

__all__ = [
    "ACCESS_OPS",
    "ACCESS_TOOLS",
    "AccessTool",
    "app_name",
    "is_marked",
    "register_access",
]

ACCESS_NO_APPLICATION = "ACCESS_NO_APPLICATION"
INVALID_HOSTNAME = "INVALID_HOSTNAME"
ACCESS_POLICY_NOT_FOUND = "ACCESS_POLICY_NOT_FOUND"
ACCESS_POLICY_AMBIGUOUS = "ACCESS_POLICY_AMBIGUOUS"
ACCESS_INCLUDE_NOT_EXPLICIT = "ACCESS_INCLUDE_NOT_EXPLICIT"
ACCESS_HOSTNAME_NOT_REQUESTED = "ACCESS_HOSTNAME_NOT_REQUESTED"
ACCESS_APP_NOT_OWNED = "ACCESS_APP_NOT_OWNED"
ACCESS_READBACK_MISMATCH = "ACCESS_READBACK_MISMATCH"
INVALID_EMAIL = "INVALID_EMAIL"

#: The marker of an application this connector created (R018.6): both parts.
MARKER_PREFIX = "arbora-onboard-"
MARKER_TAG = "arbora-onboarding"
SESSION_DURATION = "24h"
_ADDRESS = re.compile(r"^[^@\s*,;]+@[^@\s*,;]+\.[^@\s*,;]+$")

#: The operations that read; every other operation of the table writes.
_READ_OPS = frozenset({"find_for_hostname", "get_policy_rules"})
#: The writes that remove or replace access.
_DESTRUCTIVE_OPS = frozenset({"revoke"})


def _s(description: str) -> dict[str, Any]:
    return {"type": "string", "description": description}


ACCOUNT = _s("Account identifier.")
HOSTNAME = _s("Hostname the Access applications must cover.")
POLICY_ID = _s("Access policy identifier.")
POLICY_NAME = _s("Access policy name, when the identifier is not known.")


def _covers(domain: str, hostname: str) -> bool:
    """Whether an application domain covers a hostname: equal, or a wildcard spanning it."""
    if not domain or not hostname:
        return False
    if domain == hostname:
        return True
    return (
        domain.startswith("*.")
        and hostname.endswith(domain[1:])
        and len(hostname) > len(domain[1:])
    )


def _hostname(value: Any) -> str:
    """The normalized hostname, or ``""`` when it is not a hostname."""
    host = str(value or "").strip().lower()
    if not host or "." not in host or any(c in host for c in " \t@/"):
        return ""
    return host


def _rule_type(rule: Any) -> str:
    if isinstance(rule, dict):
        for kind in ("email", "email_domain", "group", "everyone"):
            if kind in rule:
                return kind
    return "other"


def _typed_rule(rule: Any) -> dict[str, Any]:
    if isinstance(rule, dict):
        return {"type": _rule_type(rule), **rule}
    return {"type": "other", "rule": rule}


def _include_types(rules: Any) -> dict[str, int]:
    counts: dict[str, int] = {}
    for rule in rules or []:
        kind = _rule_type(rule)
        counts[kind] = counts.get(kind, 0) + 1
    return counts


def _apps_path(account_id: str) -> str:
    return f"/accounts/{account_id}/access/apps"


def is_marked(app: dict[str, Any]) -> bool:
    """Whether this connector created the application: the name prefix and the tag."""
    tags = [t.get("name") if isinstance(t, dict) else t for t in app.get("tags") or []]
    return str(app.get("name", "")).startswith(MARKER_PREFIX) and MARKER_TAG in tags


def _digest(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:12]


def app_name(emails: list[str], hostnames: list[str]) -> str:
    """The derived application name: the same emails and hostnames give the same name."""
    return MARKER_PREFIX + _digest(*sorted(emails), "|", *sorted(hostnames))


def _explicit_email(value: Any) -> str:
    """One explicit lower-cased address; a domain, everyone or a wildcard is refused."""
    text = str(value or "").strip().lower()
    if not _ADDRESS.match(text):
        kind = (
            "a wildcard"
            if "*" in text
            else "everyone"
            if text in ("everyone", "all", "any")
            else "a domain"
            if "@" not in text or text.startswith("@")
            else "not an address"
        )
        raise Refusal(
            ACCESS_INCLUDE_NOT_EXPLICIT,
            f"an include must be one explicit email address, got {kind}",
        )
    return text


def _list(arguments: dict[str, Any], name: str) -> list[Any]:
    value = arguments.get(name)
    if not isinstance(value, list) or not value:
        raise Refusal(INVALID_ARGUMENT, f"{name} must be a non-empty list")
    return value


def _emails_of(include: Any) -> list[str]:
    """The addresses of the email rules of an include list, lower-cased."""
    found = []
    for rule in include or []:
        if isinstance(rule, dict) and isinstance(rule.get("email"), dict):
            found.append(str(rule["email"].get("email", "")).lower())
    return found


def _domains_of(app: dict[str, Any]) -> set[str]:
    domains = {str(d).lower() for d in app.get("self_hosted_domains") or []}
    if app.get("domain"):
        domains.add(str(app["domain"]).lower())
    for dest in app.get("destinations") or []:
        if isinstance(dest, dict) and dest.get("uri"):
            domains.add(str(dest["uri"]).lower())
    return domains


class AccessTool(FacadeTool):
    """The typed Access tools; each run is its own read sequence."""

    async def _apps(self, account_id: str) -> list[dict[str, Any]]:
        value = await self._upstream(
            ("GET", _apps_path(account_id), {}, None), account_id
        )
        return (
            [app for app in value if isinstance(app, dict)]
            if isinstance(value, list)
            else []
        )

    async def _policies(self, account_id: str, app_id: str) -> list[dict[str, Any]]:
        value = await self._upstream(
            ("GET", f"{_apps_path(account_id)}/{app_id}/policies", {}, None), account_id
        )
        return (
            [policy for policy in value if isinstance(policy, dict)]
            if isinstance(value, list)
            else []
        )

    async def _locate(self, arguments: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        """The one policy of the account that matches the given id or name."""
        account_id = str(arguments["account_id"])
        policy_id = arguments.get("policy_id")
        policy_name = arguments.get("policy_name")
        if policy_id in (None, "") and policy_name in (None, ""):
            raise Refusal(INVALID_ARGUMENT, "policy_id or policy_name is required")
        by_id = policy_id not in (None, "")
        matches: list[tuple[str, dict[str, Any]]] = []
        for app in await self._apps(account_id):
            app_id = str(app.get("id", ""))
            for policy in await self._policies(account_id, app_id):
                if by_id:
                    hit = policy.get("id") == policy_id
                else:
                    hit = (
                        str(policy.get("name", "")).lower() == str(policy_name).lower()
                    )
                if hit:
                    matches.append((app_id, policy))
        if not matches:
            raise Refusal(
                ACCESS_POLICY_NOT_FOUND, "no Access policy matches the id or name"
            )
        if len(matches) > 1:
            raise Refusal(
                ACCESS_POLICY_AMBIGUOUS,
                "more than one Access policy matches the id or name",
            )
        return matches[0]

    def _policy_view(self, app_id: str, policy: dict[str, Any]) -> dict[str, Any]:
        return {
            "policy_id": policy.get("id"),
            "policy_name": policy.get("name"),
            "app_id": app_id,
            "decision": policy.get("decision"),
            "include": [_typed_rule(rule) for rule in policy.get("include") or []],
            "exclude": [_typed_rule(rule) for rule in policy.get("exclude") or []],
            "require": [_typed_rule(rule) for rule in policy.get("require") or []],
        }

    async def _do_find_for_hostname(self, arguments: dict[str, Any]) -> dict[str, Any]:
        account_id = str(arguments["account_id"])
        hostname = _hostname(arguments.get("hostname"))
        if not hostname:
            raise Refusal(INVALID_HOSTNAME, "hostname is not a valid hostname")
        covering: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
        for app in await self._apps(account_id):
            domain = str(app.get("domain", "")).lower()
            if not _covers(domain, hostname):
                continue
            policies = await self._policies(account_id, str(app.get("id", "")))
            covering.append((app, policies))
        if not covering:
            raise Refusal(
                ACCESS_NO_APPLICATION, f"no Access application covers {hostname}"
            )
        covering.sort(
            key=lambda pair: (
                0 if str(pair[0].get("domain", "")).lower() == hostname else 1,
                -len(str(pair[0].get("domain", ""))),
            )
        )
        applications = [
            {
                "id": app.get("id"),
                "name": app.get("name"),
                "domain": app.get("domain"),
                "session_duration": app.get("session_duration"),
                "effective": index == 0,
                "policies": [
                    {
                        "id": policy.get("id"),
                        "name": policy.get("name"),
                        "decision": policy.get("decision"),
                        "include_count": len(policy.get("include") or []),
                        "include_types": _include_types(policy.get("include")),
                    }
                    for policy in policies
                ],
            }
            for index, (app, policies) in enumerate(covering)
        ]
        return {"hostname": hostname, "applications": applications}

    async def _do_get_policy_rules(self, arguments: dict[str, Any]) -> dict[str, Any]:
        app_id, policy = await self._locate(arguments)
        return self._policy_view(app_id, policy)

    async def _do_grant(self, arguments: dict[str, Any]) -> dict[str, Any]:
        account_id = str(arguments["account_id"])
        emails = sorted({_explicit_email(e) for e in _list(arguments, "emails")})
        hostnames = []
        for value in _list(arguments, "hostnames"):
            host = _hostname(value)
            if not host or host.startswith("*"):
                raise Refusal(INVALID_HOSTNAME, "a hostname must be one explicit host")
            hostnames.append(host)
        requested = {
            str(h).strip().lower() for h in _list(arguments, "requested_hostnames")
        }
        for host in hostnames:
            if host not in requested:
                raise Refusal(
                    ACCESS_HOSTNAME_NOT_REQUESTED,
                    f"{host} is not in the requested hostname list",
                )
        hostnames = sorted(set(hostnames))
        name = app_name(emails, hostnames)
        for app in await self._apps(account_id):
            if app.get("name") != name:
                continue
            if not is_marked(app):
                raise Refusal(
                    ACCESS_APP_NOT_OWNED,
                    "an application with the derived name exists without the marker",
                )
            await self._confirm(account_id, app, emails, hostnames)
            return {"changed": False, "app_id": app.get("id"), "name": name}
        body = {
            "name": name,
            "type": "self_hosted",
            "domain": hostnames[0],
            "self_hosted_domains": hostnames,
            "tags": [MARKER_TAG],
            "session_duration": SESSION_DURATION,
            "policies": [
                {
                    "name": f"{name}-allow",
                    "decision": "allow",
                    "include": [{"email": {"email": e}} for e in emails],
                }
            ],
        }
        created = await self._upstream(
            ("POST", _apps_path(account_id), {}, body), account_id
        )
        app_id = str((created or {}).get("id", ""))
        read = await self._upstream(
            ("GET", f"{_apps_path(account_id)}/{app_id}", {}, None), account_id
        )
        await self._confirm(
            account_id, read if isinstance(read, dict) else {}, emails, hostnames
        )
        return {"changed": True, "app_id": app_id, "name": name}

    async def _confirm(
        self,
        account_id: str,
        app: dict[str, Any],
        emails: list[str],
        hostnames: list[str],
    ) -> None:
        """Read the application back; it must be marked, cover the hostnames and the emails."""
        policies = await self._policies(account_id, str(app.get("id", "")))
        have = sorted({e for p in policies for e in _emails_of(p.get("include"))})
        broad = any(
            any(
                not (isinstance(r, dict) and "email" in r)
                for r in p.get("include") or []
            )
            for p in policies
        )
        if (
            not is_marked(app)
            or _domains_of(app) != set(hostnames)
            or have != emails
            or broad
        ):
            raise Refusal(
                ACCESS_READBACK_MISMATCH, "the application does not match the request"
            )

    async def _do_revoke(self, arguments: dict[str, Any]) -> dict[str, Any]:
        account_id = str(arguments["account_id"])
        try:
            email = _explicit_email(arguments.get("email"))
        except Refusal:
            raise Refusal(INVALID_EMAIL, "email is not an address") from None
        only = arguments.get("app_id")
        apps = await self._apps(account_id)
        if only:
            named = [a for a in apps if a.get("id") == only]
            if not named:
                raise Refusal(ACCESS_NO_APPLICATION, "no application has that id")
            if not is_marked(named[0]):
                raise Refusal(
                    ACCESS_APP_NOT_OWNED, "the application was not created here"
                )
            apps = named
        updated: list[str] = []
        deleted: list[str] = []
        for app in apps:
            if not is_marked(app):
                continue
            app_id = str(app.get("id", ""))
            policies = await self._policies(account_id, app_id)
            hits = [p for p in policies if email in _emails_of(p.get("include"))]
            if not hits:
                continue
            emptied = any(
                not [
                    r
                    for r in p.get("include") or []
                    if not (
                        isinstance(r, dict)
                        and isinstance(r.get("email"), dict)
                        and str(r["email"].get("email", "")).lower() == email
                    )
                ]
                for p in hits
            )
            if emptied:
                await self._upstream(
                    ("DELETE", f"{_apps_path(account_id)}/{app_id}", {}, None),
                    account_id,
                )
                deleted.append(app_id)
                continue
            for policy in hits:
                body = {
                    **{
                        k: policy[k]
                        for k in ("name", "decision", "exclude", "require")
                        if k in policy
                    },
                    "include": [
                        r
                        for r in policy.get("include") or []
                        if not (
                            isinstance(r, dict)
                            and isinstance(r.get("email"), dict)
                            and str(r["email"].get("email", "")).lower() == email
                        )
                    ],
                }
                await self._upstream(
                    (
                        "PUT",
                        f"{_apps_path(account_id)}/{app_id}/policies/{policy['id']}",
                        {},
                        body,
                    ),
                    account_id,
                )
            updated.append(app_id)
        ended = False
        if arguments.get("end_sessions") is True:
            await self._upstream(
                (
                    "POST",
                    f"/accounts/{account_id}/access/organizations/revoke_user",
                    {},
                    {"email": email},
                ),
                account_id,
            )
            ended = True
        return {
            "changed": bool(updated or deleted),
            "updated": updated,
            "deleted": deleted,
            "sessions_ended": ended,
        }

    async def run(self, arguments: dict[str, Any]) -> ToolResult:
        op = self.op
        assert op is not None
        try:
            for name in op.required:
                if arguments.get(name) in (None, ""):
                    raise Refusal(INVALID_ARGUMENT, f"{name} is required")
            handler = getattr(self, f"_do_{op.name}")
            payload: dict[str, Any] = {"result": await handler(arguments)}
        except Refusal as refusal:
            payload = {"refused": True, "code": refusal.code, "detail": refusal.detail}
        return ToolResult(content=json.dumps(payload), structured_content=payload)


def _effect(name: str) -> str:
    """The declared effect of an operation; governance reads it to demand approval."""
    if name in _DESTRUCTIVE_OPS:
        return "destructive"
    return "read" if name in _READ_OPS else "write"


def _audit(arguments: dict[str, Any], old: Any, new: Any) -> dict[str, Any]:
    """The application ids a write touched; emails reach the log as hashes only."""
    new = new if isinstance(new, dict) else {}
    ids = [new.get("app_id"), *new.get("updated", []), *new.get("deleted", [])]
    return {"applications": [i for i in ids if i], "changed": new.get("changed")}


def _ops() -> tuple[Op, ...]:
    return (
        Op(
            "find_for_hostname",
            "Find the Access applications and policies that cover a hostname, most specific first, with the effective one marked.",
            {"account_id": ACCOUNT, "hostname": HOSTNAME},
            ("account_id", "hostname"),
            _get("/accounts/{account_id}/access/apps"),
            group="access",
        ),
        Op(
            "get_policy_rules",
            "Read one Access policy by id or name with its decision and its typed include, exclude and require rules.",
            {
                "account_id": ACCOUNT,
                "policy_id": POLICY_ID,
                "policy_name": POLICY_NAME,
            },
            ("account_id",),
            _get("/accounts/{account_id}/access/apps"),
            group="access",
        ),
        Op(
            "grant",
            "Create one new Access application for explicit emails and a named hostname list; it never edits an existing application.",
            {
                "account_id": ACCOUNT,
                "emails": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Explicit email addresses; no domain, everyone or wildcard.",
                },
                "hostnames": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Hostnames the application covers.",
                },
                "requested_hostnames": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "The hostnames the person was approved for; hostnames must be in it.",
                },
            },
            ("account_id", "emails", "hostnames", "requested_hostnames"),
            _get("/accounts/{account_id}/access/apps"),
            audit=_audit,
            group="access",
        ),
        Op(
            "revoke",
            "Remove one email from the applications this connector created and delete one whose include list becomes empty.",
            {
                "account_id": ACCOUNT,
                "email": _s("The address to remove."),
                "app_id": _s("Limit the revoke to one application created here."),
                "end_sessions": {
                    "type": "boolean",
                    "description": "Also end the person's Access sessions.",
                },
            },
            ("account_id", "email"),
            _get("/accounts/{account_id}/access/apps"),
            audit=_audit,
            group="access",
        ),
    )


ACCESS_OPS: tuple[Op, ...] = _ops()
ACCESS_TOOLS: tuple[str, ...] = tuple(f"{PREFIX}_access_{op.name}" for op in ACCESS_OPS)


def register_access(ctx: Any) -> None:
    """Serve the typed Access tools."""
    for op in ACCESS_OPS:
        read_only = op.name in _READ_OPS
        ctx.server.add_tool(
            AccessTool(
                name=f"{PREFIX}_access_{op.name}",
                description=op.description,
                parameters={
                    "type": "object",
                    "properties": {
                        **op.properties,
                        **({} if read_only else {"confirm": CONFIRM}),
                    },
                    "required": list(op.required),
                },
                annotations=ToolAnnotations(
                    title=op.name.replace("_", " "),
                    readOnlyHint=read_only,
                    destructiveHint=op.name in _DESTRUCTIVE_OPS,
                    idempotentHint=read_only or op.name == "grant",
                    openWorldHint=True,
                ),
                tags={"access", op.group},
                meta={EFFECT_KEY: _effect(op.name)},
                op=op,
            )
        )
