"""What Cloudflare provides to the core (SCION-CONNECTOR-CONTROL-R075.9).

Declared in typed code; the served ``connector://resources`` is derived from it.
"""

from __future__ import annotations

from scion_sdk.manifest.connector_declaration import (
    ConnectorDeclaration,
)
from scion_sdk.manifest.connector_profile import (
    ConnectorProfile,
    ProfileExample,
    ProfilePurpose,
    ProfileSetting,
)

PROFILE = ConnectorProfile(
    sentence=(
        "Manage Cloudflare DNS, TLS, email routing, tunnels, Access, firewall and rate-limit rules "
        "and Turnstile widgets, with deletes refused until you confirm them."
    ),
    asks=(
        "List the DNS records of example.com and tell me which ones are proxied.",
        "Add a CNAME record named docs that points to example.net.",
        "Which Access applications and tunnels does my account have, and what are their policies?",
    ),
    example=ProfileExample(
        tool="edge_list_zones",
        arguments={},
        text="Lists the zones of your Cloudflare account; nothing is changed.",
    ),
    purposes=(
        ProfilePurpose(
            purpose="Zones and TLS",
            can_do="List zones, read their settings and read or set the TLS mode.",
            tools=(
                "edge_list_zones",
                "edge_get_zone",
                "edge_get_zone_settings",
                "edge_get_tls_mode",
                "edge_set_tls_mode",
            ),
        ),
        ProfilePurpose(
            purpose="DNS records",
            can_do="List, read, create, update and delete DNS records of a zone.",
            tools=("edge_*_dns_record", "edge_list_dns_records"),
        ),
        ProfilePurpose(
            purpose="Email routing",
            can_do="Turn Email Routing on or off, manage routing rules and manage destination addresses.",
            tools=("edge_*_email_routing*",),
        ),
        ProfilePurpose(
            purpose="Mail authentication",
            can_do="Read, publish and verify the DKIM, SPF and DMARC records of a zone.",
            tools=("edge_*_mail_auth_records",),
        ),
        ProfilePurpose(
            purpose="Tunnels",
            can_do="List tunnels, read their connections and ingress rules and replace the ingress rules.",
            tools=("edge_*_tunnel*",),
        ),
        ProfilePurpose(
            purpose="Access",
            can_do="Manage Access applications and their policies, and list service tokens without secrets.",
            tools=("edge_*_access_*",),
        ),
        ProfilePurpose(
            purpose="Firewall and rate limits",
            can_do="List rulesets and manage custom firewall rules and rate-limit rules.",
            tools=(
                "edge_list_rulesets",
                "edge_*_firewall_rule*",
                "edge_*_rate_limit_rule*",
            ),
        ),
        ProfilePurpose(
            purpose="Turnstile",
            can_do="Manage Turnstile widgets and rotate a widget secret.",
            tools=("edge_*_turnstile_*",),
        ),
        ProfilePurpose(
            purpose="Provider tool sets",
            can_do="See which of the provider's own tool groups are available and show or hide them for this session.",
            tools=("registry_*",),
        ),
    ),
    settings=(
        ProfileSetting(
            name="CLOUDFLARE_TOKEN",
            required=True,
            meaning="A Cloudflare API token with the permissions for the zones and account you want to manage.",
            example="your-api-token",
        ),
        ProfileSetting(
            name="CLOUDFLARE_UPSTREAM_URL",
            required=True,
            meaning="Address of the Cloudflare MCP server this connector wraps.",
            example="https://example.com/mcp",
        ),
        ProfileSetting(
            name="CLOUDFLARE_ALLOWED_SCOPES",
            required=False,
            meaning="Limit the connector to the listed scopes, such as one zone or one account.",
            example="dns,email",
        ),
        ProfileSetting(
            name="CLOUDFLARE_UPSTREAM_FINGERPRINT",
            required=False,
            meaning="Expected fingerprint of the upstream server; a different one is refused.",
            example="sha256:...",
        ),
    ),
)

DECLARATION = ConnectorDeclaration.provides_nothing(
    title="Cloudflare",
    profile=PROFILE,
)
