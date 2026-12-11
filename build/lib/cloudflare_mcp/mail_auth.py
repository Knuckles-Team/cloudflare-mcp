"""Mail authentication records: read the provider's DKIM, SPF and DMARC records,
publish the missing ones and read them back.

A facade over the provider tools: the expected records come from the provider's
own Email Routing DNS answer, never from a local template, and publishing creates
only records the zone does not yet hold.
"""

from __future__ import annotations

import json
from typing import Any

from fastmcp.tools import ToolResult
from mcp.types import ToolAnnotations

from .facades import CONFIRM, PREFIX, FacadeTool, Op, _get, _send

__all__ = ["MAIL_AUTH_OPS", "classify", "register_mail_auth"]

ZONE = {"type": "string", "description": "Zone identifier."}
_ZONE_ONLY = {"zone_id": ZONE}


def classify(record: dict[str, Any]) -> str | None:
    """``dkim``, ``spf`` or ``dmarc`` for a provider record, else ``None``."""
    name = str(record.get("name", "")).lower()
    content = str(record.get("content", "")).lower()
    if "_domainkey" in name or content.startswith("v=dkim1"):
        return "dkim"
    if "_dmarc" in name or content.startswith("v=dmarc1"):
        return "dmarc"
    if content.startswith("v=spf1"):
        return "spf"
    return None


def _op(name: str, description: str, plan: Any) -> Op:
    return Op(name, description, _ZONE_ONLY, ("zone_id",), plan, group="mail_auth")


MAIL_AUTH_OPS = (
    _op(
        "get_mail_auth_records",
        "Return the provider-generated DKIM, SPF and DMARC records for a zone.",
        _get("/zones/{zone_id}/email/routing/dns"),
    ),
    _op(
        "publish_mail_auth_records",
        "Publish the DKIM, SPF and DMARC records the zone is missing.",
        _send("POST", "/zones/{zone_id}/dns_records"),
    ),
    _op(
        "verify_mail_auth_records",
        "Read back each DKIM, SPF and DMARC record as pass, missing or mismatch.",
        _get("/zones/{zone_id}/dns_records", "type"),
    ),
)


def _expected(value: Any) -> list[dict[str, Any]]:
    records = value.get("record", []) if isinstance(value, dict) else value or []
    return [r for r in records if classify(r)]


class MailAuthTool(FacadeTool):
    """The three mail authentication tools."""

    async def _provider_records(self, zone_id: str) -> list[dict[str, Any]]:
        value = await self._upstream(MAIL_AUTH_OPS[0].plan({"zone_id": zone_id}))
        return _expected(value)

    async def _held(self, zone_id: str) -> list[dict[str, Any]]:
        value = await self._upstream(
            ("GET", f"/zones/{zone_id}/dns_records", {"type": "TXT"}, None)
        )
        return list(value or [])

    @staticmethod
    def _status(want: dict[str, Any], held: list[dict[str, Any]]) -> str:
        same_name = [h for h in held if h.get("name") == want.get("name")]
        if not same_name:
            return "missing"
        if any(h.get("content") == want.get("content") for h in same_name):
            return "pass"
        return "mismatch"

    async def run(self, arguments: dict[str, Any]) -> ToolResult:
        zone_id = arguments.get("zone_id")
        if not zone_id:
            payload: dict[str, Any] = {
                "refused": True,
                "code": "INVALID_ARGUMENT",
                "detail": "zone_id is required",
            }
        else:
            expected = await self._provider_records(zone_id)
            kind = self.op.name
            if kind == "get_mail_auth_records":
                payload = {"result": {classify(r): r for r in expected}}
            else:
                held = await self._held(zone_id)
                states = {classify(r): self._status(r, held) for r in expected}
                if kind == "verify_mail_auth_records":
                    payload = {"result": states}
                else:
                    published = []
                    for record in expected:
                        if states[classify(record)] == "missing":
                            body = {
                                k: record[k]
                                for k in ("type", "name", "content", "ttl", "priority")
                                if k in record
                            }
                            await self._upstream(
                                ("POST", f"/zones/{zone_id}/dns_records", {}, body)
                            )
                            published.append(classify(record))
                    payload = {"result": {"published": published, "states": states}}
        return ToolResult(content=json.dumps(payload), structured_content=payload)


def register_mail_auth(ctx: Any) -> None:
    """Serve the mail authentication tools."""
    for op in MAIL_AUTH_OPS:
        read_only = not op.name.startswith("publish_")
        ctx.server.add_tool(
            MailAuthTool(
                name=f"{PREFIX}_{op.name}",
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
                    destructiveHint=False,
                    idempotentHint=True,
                    openWorldHint=True,
                ),
                tags={"edge", "mail_auth"},
                op=op,
            )
        )
