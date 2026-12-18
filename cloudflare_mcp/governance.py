"""Governance on every served Cloudflare tool: refusals, approval, scope and audit.

Every call passes this middleware before the upstream. A write needs approval
through the SDK confirmation; an unapproved write sends nothing upstream. A
call that names a scope outside the allow list is refused before any request.
Failures return a typed code, never a raw exception. Every write is audited
without the credential.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from typing import Any

from fastmcp.exceptions import ToolError
from fastmcp.server.middleware import Middleware, MiddlewareContext
from fastmcp.tools import ToolResult
from mcp.shared.exceptions import MCPError
from scion_sdk.config import setting
from scion_sdk.mcp.confirmation import ctx_confirm_destructive

from .facades import PREFIX
from .upstreams import NAMESPACE

__all__ = [
    "EFFECT_KEY",
    "REFUSAL_CODES",
    "SCOPE_ARGUMENTS",
    "GovernanceMiddleware",
    "declared_effect",
    "is_write",
    "register_governance",
]

AUDIT = logging.getLogger("cloudflare_mcp.audit")

WRITE_NOT_APPROVED = "WRITE_NOT_APPROVED"
SCOPE_NOT_ALLOWED = "SCOPE_NOT_ALLOWED"
CREDENTIAL_UNSET = "CREDENTIAL_UNSET"
RATE_LIMITED = "RATE_LIMITED"
UPSTREAM_ERROR = "UPSTREAM_ERROR"
REFUSAL_CODES = (
    WRITE_NOT_APPROVED,
    SCOPE_NOT_ALLOWED,
    CREDENTIAL_UNSET,
    RATE_LIMITED,
    UPSTREAM_ERROR,
)

#: Upstream tool-name verbs that change state.
WRITE_VERBS = (
    "post",
    "put",
    "patch",
    "delete",
    "create",
    "update",
    "set",
    "remove",
    "enable",
    "disable",
    "replace",
    "rotate",
    "publish",
    "grant",
    "revoke",
)
#: Arguments that name a scope checked against the allow list.
SCOPE_ARGUMENTS: tuple[str, ...] = ("zone_id", "account_id")
ALLOWED_SCOPES_SETTING = "CLOUDFLARE_ALLOWED_SCOPES"
TOKEN_ENV = "CLOUDFLARE_TOKEN"
#: Personal addresses reach the audit log as hashes.
_HASHED_ARGUMENTS = ("email", "emails")
_SECRET_WORDS = ("token", "secret", "password", "key", "authorization")


#: The key of a tool's declared effect in its metadata: read, write or destructive.
EFFECT_KEY = "cloudflare/effect"
WRITE_EFFECTS = ("write", "destructive")


def declared_effect(tool: Any) -> str | None:
    """The effect a tool declares for itself, or ``None`` when it declares none."""
    meta = getattr(tool, "meta", None) or {}
    effect = meta.get(EFFECT_KEY)
    return effect if isinstance(effect, str) else None


def is_write(name: str, annotations: Any = None, effect: str | None = None) -> bool:
    """A tool writes when it declares a write effect; otherwise its verb decides.

    The declared effect is the authority: no name can hide a write from approval.
    The verb of the name is the secondary check for a tool that declares nothing.
    """
    if effect in WRITE_EFFECTS:
        return True
    if annotations is not None and getattr(annotations, "readOnlyHint", None) is True:
        return False
    bare = name.removeprefix(f"{NAMESPACE}_").removeprefix(f"{PREFIX}_")
    parts = bare.split("_")
    # Access tools read ``access_<verb>_...``: the verb follows the group word.
    verb = parts[1] if parts[0] == "access" and len(parts) > 1 else parts[0]
    return verb in WRITE_VERBS


def _refusal(code: str, detail: str) -> ToolResult:
    payload = {"refused": True, "code": code, "detail": detail}
    return ToolResult(content=json.dumps(payload), structured_content=payload)


def _allowed_scopes() -> frozenset[str]:
    raw = setting(ALLOWED_SCOPES_SETTING, "")
    return frozenset(part.strip() for part in raw.split(",") if part.strip())


def _hashed(value: Any) -> Any:
    if isinstance(value, list):
        return [_hashed(item) for item in value]
    return (
        "sha256:" + hashlib.sha256(str(value).strip().lower().encode()).hexdigest()[:12]
    )


def _redacted(arguments: dict[str, Any]) -> dict[str, Any]:
    return {
        key: (
            "<redacted>"
            if any(word in key.lower() for word in _SECRET_WORDS)
            else _hashed(value)
            if key in _HASHED_ARGUMENTS
            else value
        )
        for key, value in sorted(arguments.items())
    }


#: What a provider call may raise; anything else is a defect and propagates.
UPSTREAM_FAILURES = (ToolError, MCPError, RuntimeError, ValueError, OSError)


def _failure_code(error: Exception) -> str:
    text = str(error).lower()
    if "429" in text or "rate limit" in text:
        return RATE_LIMITED
    return getattr(error, "code", None) or UPSTREAM_ERROR


class GovernanceMiddleware(Middleware):
    """Typed refusals, write approval, scope allow list and audit."""

    async def on_call_tool(self, context: MiddlewareContext, call_next):
        name = context.message.name
        arguments = dict(context.message.arguments or {})
        if not name.startswith((f"{NAMESPACE}_", f"{PREFIX}_")):
            return await call_next(context)
        if not os.environ.get(TOKEN_ENV):
            return _refusal(CREDENTIAL_UNSET, f"{TOKEN_ENV} is not set")
        allowed = _allowed_scopes()
        for argument in SCOPE_ARGUMENTS:
            value = arguments.get(argument)
            if value is not None and str(value) not in allowed:
                return _refusal(
                    SCOPE_NOT_ALLOWED, f"{argument} is outside {ALLOWED_SCOPES_SETTING}"
                )
        tool = None
        if context.fastmcp_context is not None:
            tool = await context.fastmcp_context.fastmcp.get_tool(name)
        write = is_write(
            name, getattr(tool, "annotations", None), declared_effect(tool)
        )
        approval = None
        snapshot = getattr(tool, "snapshot", None)
        old_value = None
        if write:
            approved = await ctx_confirm_destructive(
                context.fastmcp_context,
                f"{name} changes Cloudflare state",
                confirmation_arguments=arguments,
                explicit_confirm=arguments.get("confirm") is True,
            )
            if approved is not True:
                if approved is not False:
                    return approved
                return _refusal(WRITE_NOT_APPROVED, f"{name} needs approval")
            approval = "confirmed"
            if snapshot is not None:
                try:
                    old_value = await snapshot(arguments)
                except UPSTREAM_FAILURES:
                    old_value = None
        try:
            result = await call_next(context)
        except UPSTREAM_FAILURES as error:
            return _refusal(_failure_code(error), type(error).__name__)
        if write:
            caller = getattr(context.fastmcp_context, "client_id", None)
            record = {
                "tool": name,
                "arguments": _redacted(arguments),
                "caller": caller,
                "approval": approval,
            }
            audit_fields = getattr(tool, "audit_fields", None)
            op = getattr(tool, "op", None)
            if audit_fields is not None and op is not None and op.audit is not None:
                new_value = getattr(result, "structured_content", None) or {}
                record.update(
                    await audit_fields(arguments, (old_value, new_value.get("result")))
                )
            AUDIT.info(json.dumps(record, sort_keys=True, default=str))
        return result


def register_governance(ctx: Any) -> None:
    """Install the governance middleware on the connector's server."""
    ctx.server.add_middleware(GovernanceMiddleware())
