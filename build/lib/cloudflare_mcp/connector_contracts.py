"""Surface contracts of the Cloudflare connector (SCION-CONNECTOR-CONTROL-R916).

The connector proxies the provider's own MCP server, so it registers no tool
offline. ``UPSTREAM_TOOLS`` declares the tools that server publishes, served
as ``cloudflare_<tool>``.

Source of the tool list: the provider's public repository for its MCP server
(``cloudflare/mcp``, README, section "Tools") and the provider's developer
documentation page "Cloudflare's own MCP servers", which list ``search``,
``execute``, ``docs`` and ``whoami`` on ``https://mcp.cloudflare.com/mcp``.
Names, descriptions and the ``code``, ``truncate`` and ``account_id``
parameters are quoted from those pages. The provider publishes no formal JSON
Schema; ``docs`` documents no parameter, so its schema declares none.
``execute`` calls the provider API with any method and is therefore the only
tool declared destructive. Re-check the list with ``cloudflare-mcp-probe``
when the upstream fingerprint changes.
"""

from scion_sdk.surface_contracts import (
    BusinessRole,
    DataLocation,
    Refusal,
    SurfaceLink,
    ToolStep,
    ToolUseContract,
    UpstreamTool,
)

_CODE = {"type": "string", "description": "JavaScript async function to run."}
_TRUNCATE = {"type": "boolean", "description": "Set false to return the whole result."}

UPSTREAM_TOOLS = (
    UpstreamTool(
        "cloudflare",
        "search",
        "Write JavaScript to query spec.paths and find endpoints",
        {
            "type": "object",
            "properties": {"code": _CODE, "truncate": _TRUNCATE},
            "required": ["code"],
        },
        False,
    ),
    UpstreamTool(
        "cloudflare",
        "execute",
        "Write JavaScript to call cloudflare.request() with the discovered endpoints",
        {
            "type": "object",
            "properties": {
                "code": _CODE,
                "account_id": {
                    "type": "string",
                    "description": "Account id; omitted with an account token.",
                },
                "truncate": _TRUNCATE,
            },
            "required": ["code"],
        },
        True,
    ),
    UpstreamTool(
        "cloudflare",
        "docs",
        "Search Cloudflare developer documentation",
        {"type": "object", "properties": {}},
        False,
    ),
    UpstreamTool(
        "cloudflare",
        "whoami",
        "Return the Cloudflare user or account this connection is authenticated as",
        {"type": "object", "properties": {}},
        False,
    ),
)


CONTRACTS = (
    ToolUseContract(
        "manage-cloudflare-namespaces",
        (
            ToolStep(
                "registry_list_namespaces", (), ("namespace", "state", "tool_count")
            ),
            ToolStep(
                "registry_activate",
                ("namespace",),
                ("namespace", "state", "changed"),
                (
                    Refusal(
                        "UPSTREAM_NAMESPACE_UNKNOWN", "the namespace is not declared"
                    ),
                    Refusal("UPSTREAM_DISABLED", "the namespace is disabled"),
                    Refusal(
                        "UPSTREAM_ACTIVE_CAP",
                        "the session reached its active namespace cap",
                    ),
                ),
            ),
            ToolStep(
                "registry_status", (), ("namespace", "state", "tool_count", "version")
            ),
            ToolStep(
                "registry_deactivate",
                ("namespace",),
                ("namespace", "state", "changed"),
                (
                    Refusal(
                        "UPSTREAM_NAMESPACE_UNKNOWN", "the namespace is not declared"
                    ),
                ),
            ),
        ),
        "List the provider namespaces, reveal one for the session, check its health, then hide it again.",
    ),
    ToolUseContract(
        "operate-cloudflare",
        (
            ToolStep("cloudflare_whoami", (), ("id", "name")),
            ToolStep("cloudflare_search", ("code",), ("endpoints",)),
            ToolStep(
                "cloudflare_execute",
                ("code", "account_id"),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal("SCOPE_NOT_ALLOWED", "the zone is outside the allow list"),
                    Refusal("CREDENTIAL_UNSET", "no credential is configured"),
                    Refusal("RATE_LIMITED", "the provider rate limit was reached"),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "Identify the connection, find the endpoint, then call it with approval for writes.",
    ),
    ToolUseContract(
        "read-cloudflare-docs",
        (ToolStep("cloudflare_docs", (), ("results",)),),
        "Look up provider documentation before choosing an endpoint.",
    ),
    ToolUseContract(
        "manage-cloudflare-zones",
        (
            ToolStep(
                "edge_list_zones",
                (),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_zone",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_zone_settings",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "List the zones of the account, then read one zone and its settings.",
    ),
    ToolUseContract(
        "manage-cloudflare-dns",
        (
            ToolStep(
                "edge_list_dns_records",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_dns_record",
                (
                    "zone_id",
                    "record_id",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_create_dns_record",
                (
                    "zone_id",
                    "type",
                    "name",
                    "content",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "RECORD_TYPE_NOT_PROXIABLE", "the record type cannot be proxied"
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_update_dns_record",
                (
                    "zone_id",
                    "record_id",
                    "type",
                    "name",
                    "content",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "RECORD_TYPE_NOT_PROXIABLE", "the record type cannot be proxied"
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_delete_dns_record",
                (
                    "zone_id",
                    "record_id",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "List and read DNS records of a zone, then create, update or delete one with approval.",
    ),
    ToolUseContract(
        "manage-cloudflare-tls",
        (
            ToolStep(
                "edge_get_tls_mode",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_set_tls_mode",
                (
                    "zone_id",
                    "mode",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "INSECURE_TLS_MODE",
                        "the mode is off or flexible, an insecure edge configuration",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "Read the TLS mode of a zone, then change it with approval.",
    ),
    ToolUseContract(
        "manage-cloudflare-email",
        (
            ToolStep(
                "edge_get_email_routing",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_enable_email_routing",
                ("zone_id",),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_disable_email_routing",
                ("zone_id",),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_list_email_routing_rules",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_create_email_routing_rule",
                (
                    "zone_id",
                    "matchers",
                    "actions",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_update_email_routing_rule",
                (
                    "zone_id",
                    "rule_id",
                    "matchers",
                    "actions",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_delete_email_routing_rule",
                (
                    "zone_id",
                    "rule_id",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_list_email_routing_destinations",
                ("account_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_create_email_routing_destination",
                (
                    "account_id",
                    "email",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_delete_email_routing_destination",
                (
                    "account_id",
                    "address_id",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "Read Email Routing for a zone, then enable it, manage its rules and its destination addresses with approval.",
    ),
    ToolUseContract(
        "manage-cloudflare-tunnels",
        (
            ToolStep(
                "edge_list_tunnels",
                ("account_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_tunnel",
                (
                    "account_id",
                    "tunnel_id",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_tunnel_ingress",
                (
                    "account_id",
                    "tunnel_id",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_replace_tunnel_ingress",
                (
                    "account_id",
                    "tunnel_id",
                    "ingress",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "INGRESS_INVALID",
                        "the ingress is not valid or names a zone outside the allow list",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_list_tunnel_connections",
                (
                    "account_id",
                    "tunnel_id",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "List and read tunnels, their ingress and connections, then replace the ingress with approval.",
    ),
    ToolUseContract(
        "manage-cloudflare-access",
        (
            ToolStep(
                "edge_list_access_applications",
                ("account_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_access_application",
                (
                    "account_id",
                    "app_id",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_create_access_application",
                (
                    "account_id",
                    "name",
                    "domain",
                    "policies",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "APPLICATION_WITHOUT_POLICY", "an application needs a policy"
                    ),
                    Refusal(
                        "POLICY_OPEN_TO_EVERYONE",
                        "a policy that includes everyone needs a condition",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_update_access_application",
                (
                    "account_id",
                    "app_id",
                    "name",
                    "domain",
                    "policies",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "APPLICATION_WITHOUT_POLICY", "an application needs a policy"
                    ),
                    Refusal(
                        "POLICY_OPEN_TO_EVERYONE",
                        "a policy that includes everyone needs a condition",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_delete_access_application",
                (
                    "account_id",
                    "app_id",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_list_access_policies",
                (
                    "account_id",
                    "app_id",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_access_policy",
                (
                    "account_id",
                    "app_id",
                    "policy_id",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_create_access_policy",
                (
                    "account_id",
                    "app_id",
                    "name",
                    "decision",
                    "include",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "POLICY_OPEN_TO_EVERYONE",
                        "a policy that includes everyone needs a condition",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_update_access_policy",
                (
                    "account_id",
                    "app_id",
                    "policy_id",
                    "name",
                    "decision",
                    "include",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "POLICY_OPEN_TO_EVERYONE",
                        "a policy that includes everyone needs a condition",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_delete_access_policy",
                (
                    "account_id",
                    "app_id",
                    "policy_id",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_list_access_service_tokens",
                ("account_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_access_find_for_hostname",
                ("account_id", "hostname"),
                ("result",),
                (
                    Refusal(
                        "ACCESS_NO_APPLICATION",
                        "no Access application covers the hostname",
                    ),
                    Refusal(
                        "INVALID_HOSTNAME",
                        "the hostname is not a valid hostname",
                    ),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_access_get_policy_rules",
                ("account_id", "policy_id", "policy_name"),
                ("result",),
                (
                    Refusal(
                        "ACCESS_POLICY_NOT_FOUND",
                        "no Access policy matches the id or name",
                    ),
                    Refusal(
                        "ACCESS_POLICY_AMBIGUOUS",
                        "more than one Access policy matches the id or name",
                    ),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_access_grant",
                (
                    "account_id",
                    "emails",
                    "hostnames",
                    "requested_hostnames",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "ACCESS_INCLUDE_NOT_EXPLICIT",
                        "an include must be one explicit email address",
                    ),
                    Refusal(
                        "INVALID_HOSTNAME", "the hostname is not one explicit host"
                    ),
                    Refusal(
                        "ACCESS_HOSTNAME_NOT_REQUESTED",
                        "a hostname is outside the requested list",
                    ),
                    Refusal(
                        "ACCESS_APP_NOT_OWNED",
                        "the application was not created by this connector",
                    ),
                    Refusal(
                        "ACCESS_READBACK_MISMATCH",
                        "the application does not match the request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_access_revoke",
                (
                    "account_id",
                    "email",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("INVALID_EMAIL", "the email is not an address"),
                    Refusal("ACCESS_NO_APPLICATION", "no application has that id"),
                    Refusal(
                        "ACCESS_APP_NOT_OWNED",
                        "the application was not created by this connector",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "List and read Access applications, policies and service tokens, then change them with approval.",
    ),
    ToolUseContract(
        "manage-cloudflare-waf",
        (
            ToolStep(
                "edge_list_rulesets",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_list_firewall_rules",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_firewall_rule",
                (
                    "zone_id",
                    "ruleset_id",
                    "rule_id",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_create_firewall_rule",
                (
                    "zone_id",
                    "ruleset_id",
                    "expression",
                    "rule_action",
                    "description",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "RULE_INCOMPLETE",
                        "a rule needs an expression, an action and a description",
                    ),
                    Refusal(
                        "EXPRESSION_TOO_LONG",
                        "the expression is longer than the provider limit",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_update_firewall_rule",
                (
                    "zone_id",
                    "ruleset_id",
                    "rule_id",
                    "expression",
                    "rule_action",
                    "description",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "RULE_INCOMPLETE",
                        "a rule needs an expression, an action and a description",
                    ),
                    Refusal(
                        "EXPRESSION_TOO_LONG",
                        "the expression is longer than the provider limit",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_delete_firewall_rule",
                (
                    "zone_id",
                    "ruleset_id",
                    "rule_id",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_list_rate_limit_rules",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_rate_limit_rule",
                (
                    "zone_id",
                    "ruleset_id",
                    "rule_id",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_create_rate_limit_rule",
                (
                    "zone_id",
                    "ruleset_id",
                    "expression",
                    "rule_action",
                    "description",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "RULE_INCOMPLETE",
                        "a rule needs an expression, an action and a description",
                    ),
                    Refusal(
                        "EXPRESSION_TOO_LONG",
                        "the expression is longer than the provider limit",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_update_rate_limit_rule",
                (
                    "zone_id",
                    "ruleset_id",
                    "rule_id",
                    "expression",
                    "rule_action",
                    "description",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal(
                        "RULE_INCOMPLETE",
                        "a rule needs an expression, an action and a description",
                    ),
                    Refusal(
                        "EXPRESSION_TOO_LONG",
                        "the expression is longer than the provider limit",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_delete_rate_limit_rule",
                (
                    "zone_id",
                    "ruleset_id",
                    "rule_id",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "List the rulesets of a zone, read its firewall and rate-limit rules, then change them with approval.",
    ),
    ToolUseContract(
        "manage-cloudflare-turnstile",
        (
            ToolStep(
                "edge_list_turnstile_widgets",
                ("account_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_get_turnstile_widget",
                (
                    "account_id",
                    "sitekey",
                ),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_create_turnstile_widget",
                (
                    "account_id",
                    "name",
                    "domains",
                    "mode",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("DOMAINS_EMPTY", "a widget needs at least one domain"),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_update_turnstile_widget",
                (
                    "account_id",
                    "sitekey",
                    "name",
                    "domains",
                    "mode",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("DOMAINS_EMPTY", "a widget needs at least one domain"),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_delete_turnstile_widget",
                (
                    "account_id",
                    "sitekey",
                ),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_rotate_turnstile_secret",
                (
                    "account_id",
                    "sitekey",
                ),
                ("result", "secret"),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "List and read Turnstile widgets, then create, update, delete or rotate one with approval.",
    ),
    ToolUseContract(
        "manage-cloudflare-mail-auth",
        (
            ToolStep(
                "edge_get_mail_auth_records",
                ("zone_id",),
                ("result",),
                (
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_publish_mail_auth_records",
                ("zone_id",),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
            ToolStep(
                "edge_verify_mail_auth_records",
                ("zone_id",),
                ("result",),
                (
                    Refusal("WRITE_NOT_APPROVED", "a write was not approved"),
                    Refusal(
                        "SCOPE_NOT_ALLOWED",
                        "the zone or account is outside the allow list",
                    ),
                    Refusal(
                        "INVALID_ARGUMENT",
                        "an argument failed its check before any request",
                    ),
                    Refusal("UPSTREAM_ERROR", "the provider returned an error"),
                ),
            ),
        ),
        "Read the DKIM, SPF and DMARC records of a zone, publish the missing ones, then verify them.",
    ),
)

LINKS = (
    SurfaceLink(
        "manage-cloudflare-namespaces",
        tools=(
            "registry_list_namespaces",
            "registry_activate",
            "registry_status",
            "registry_deactivate",
        ),
        prompts=("cloudflare-operator",),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "operate-cloudflare",
        tools=("cloudflare_whoami", "cloudflare_search", "cloudflare_execute"),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "read-cloudflare-docs",
        tools=("cloudflare_docs",),
        prompts=("cloudflare-operator",),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "manage-cloudflare-zones",
        tools=(
            "edge_list_zones",
            "edge_get_zone",
            "edge_get_zone_settings",
        ),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "manage-cloudflare-dns",
        tools=(
            "edge_list_dns_records",
            "edge_get_dns_record",
            "edge_create_dns_record",
            "edge_update_dns_record",
            "edge_delete_dns_record",
        ),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "manage-cloudflare-tls",
        tools=(
            "edge_get_tls_mode",
            "edge_set_tls_mode",
        ),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "manage-cloudflare-email",
        tools=(
            "edge_get_email_routing",
            "edge_enable_email_routing",
            "edge_disable_email_routing",
            "edge_list_email_routing_rules",
            "edge_create_email_routing_rule",
            "edge_update_email_routing_rule",
            "edge_delete_email_routing_rule",
            "edge_list_email_routing_destinations",
            "edge_create_email_routing_destination",
            "edge_delete_email_routing_destination",
        ),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "manage-cloudflare-tunnels",
        tools=(
            "edge_list_tunnels",
            "edge_get_tunnel",
            "edge_get_tunnel_ingress",
            "edge_replace_tunnel_ingress",
            "edge_list_tunnel_connections",
        ),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "manage-cloudflare-access",
        tools=(
            "edge_list_access_applications",
            "edge_get_access_application",
            "edge_create_access_application",
            "edge_update_access_application",
            "edge_delete_access_application",
            "edge_list_access_policies",
            "edge_get_access_policy",
            "edge_create_access_policy",
            "edge_update_access_policy",
            "edge_delete_access_policy",
            "edge_list_access_service_tokens",
            "edge_access_find_for_hostname",
            "edge_access_get_policy_rules",
            "edge_access_grant",
            "edge_access_revoke",
        ),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "manage-cloudflare-waf",
        tools=(
            "edge_list_rulesets",
            "edge_list_firewall_rules",
            "edge_get_firewall_rule",
            "edge_create_firewall_rule",
            "edge_update_firewall_rule",
            "edge_delete_firewall_rule",
            "edge_list_rate_limit_rules",
            "edge_get_rate_limit_rule",
            "edge_create_rate_limit_rule",
            "edge_update_rate_limit_rule",
            "edge_delete_rate_limit_rule",
        ),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "manage-cloudflare-turnstile",
        tools=(
            "edge_list_turnstile_widgets",
            "edge_get_turnstile_widget",
            "edge_create_turnstile_widget",
            "edge_update_turnstile_widget",
            "edge_delete_turnstile_widget",
            "edge_rotate_turnstile_secret",
        ),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
    SurfaceLink(
        "manage-cloudflare-mail-auth",
        tools=(
            "edge_get_mail_auth_records",
            "edge_publish_mail_auth_records",
            "edge_verify_mail_auth_records",
        ),
        prompts=("cloudflare-operator", "cloudflare-zone-administrator"),
        skills=("cloudflare-operations",),
    ),
)

LOCATIONS = (
    DataLocation(
        "cloudflare-identity",
        ("CloudflareOperation",),
        "CLOUDFLARE_UPSTREAM_URL",
        "cloudflare_whoami",
        federation_key="id",
    ),
)

ROLES = (
    BusinessRole(
        "zone-administrator",
        (
            "operate-cloudflare",
            "manage-cloudflare-zones",
            "manage-cloudflare-dns",
            "manage-cloudflare-tls",
            "manage-cloudflare-email",
            "manage-cloudflare-tunnels",
            "manage-cloudflare-access",
            "manage-cloudflare-waf",
            "manage-cloudflare-turnstile",
            "manage-cloudflare-mail-auth",
        ),
        "Runs DNS, TLS and email routing for public zones.",
    ),
)
