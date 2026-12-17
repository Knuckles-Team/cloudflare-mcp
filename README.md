# Cloudflare

[Pages](https://knuckles-team.github.io/cloudflare-mcp/) | [Canopy](https://knuckles-team.github.io/architecture/#repo=cloudflare-mcp) | [Organization](https://knuckles-team.github.io/)

[![PyPI](https://img.shields.io/pypi/v/cloudflare-mcp)](https://pypi.org/project/cloudflare-mcp/) [![License](https://img.shields.io/pypi/l/cloudflare-mcp)](LICENSE) [![CI](https://github.com/Knuckles-Team/cloudflare-mcp/actions/workflows/connector.yml/badge.svg)](https://github.com/Knuckles-Team/cloudflare-mcp/actions/workflows/connector.yml)

Manage Cloudflare DNS, TLS, email routing, tunnels, Access, firewall and rate-limit rules and Turnstile widgets, with deletes refused until you confirm them.

## What you can ask

- List the DNS records of example.com and tell me which ones are proxied.
- Add a CNAME record named docs that points to example.net.
- Which Access applications and tunnels does my account have, and what are their policies?

## Use it through Arbora

```bash
arbora plugin install --harness <harness>
```

`<harness>` is one of `claude-code`, `opencode`, `codex`, `grok`. Then ask your harness to find the tools: `find(intent="Cloudflare tools")`. Arbora serves this connector as the fleet server `cloudflare-mcp`.

If `find` does not list the tools, the connector is not enabled in your Arbora yet. Ask the operator of your Arbora to enable `cloudflare-mcp`, or start it yourself as below.

Without Arbora, install the package and start the server yourself:

```bash
pip install cloudflare-mcp
CLOUDFLARE_TOKEN=your-api-token CLOUDFLARE_UPSTREAM_URL=https://example.com/mcp cloudflare-mcp --transport stdio
```

## Example

Lists the zones of your Cloudflare account; nothing is changed.

```python
act(
    op="fleet.call",
    params={
        "server": "cloudflare-mcp",
        "tool": "edge_list_zones",
        "arguments": {},
    },
)
```

## Tools by purpose

60 tools; 29 only read and change nothing. The last column names every tool that changes or removes data.

| Purpose | What you can do | Tools that change or remove data |
|---|---|---|
| Zones and TLS | List zones, read their settings and read or set the TLS mode. | `edge_set_tls_mode` |
| DNS records | List, read, create, update and delete DNS records of a zone. | `edge_create_dns_record`, `edge_delete_dns_record`, `edge_update_dns_record` |
| Email routing | Turn Email Routing on or off, manage routing rules and manage destination addresses. | `edge_create_email_routing_destination`, `edge_create_email_routing_rule`, `edge_delete_email_routing_destination`, `edge_delete_email_routing_rule`, `edge_disable_email_routing`, `edge_enable_email_routing`, `edge_update_email_routing_rule` |
| Mail authentication | Read, publish and verify the DKIM, SPF and DMARC records of a zone. | `edge_publish_mail_auth_records` |
| Tunnels | List tunnels, read their connections and ingress rules and replace the ingress rules. | `edge_replace_tunnel_ingress` |
| Access | Manage Access applications and their policies, and list service tokens without secrets. | `edge_create_access_application`, `edge_create_access_policy`, `edge_delete_access_application`, `edge_delete_access_policy`, `edge_update_access_application`, `edge_update_access_policy` |
| Firewall and rate limits | List rulesets and manage custom firewall rules and rate-limit rules. | `edge_create_firewall_rule`, `edge_create_rate_limit_rule`, `edge_delete_firewall_rule`, `edge_delete_rate_limit_rule`, `edge_update_firewall_rule`, `edge_update_rate_limit_rule` |
| Turnstile | Manage Turnstile widgets and rotate a widget secret. | `edge_create_turnstile_widget`, `edge_delete_turnstile_widget`, `edge_rotate_turnstile_secret`, `edge_update_turnstile_widget` |
| Provider tool sets | See which of the provider's own tool groups are available and show or hide them for this session. | `registry_activate`, `registry_deactivate` |

## Settings

| Setting | Required | What it does |
|---|---|---|
| `CLOUDFLARE_TOKEN` | yes | A Cloudflare API token with the permissions for the zones and account you want to manage. |
| `CLOUDFLARE_UPSTREAM_URL` | yes | Address of the Cloudflare MCP server this connector wraps. |
| `CLOUDFLARE_ALLOWED_SCOPES` | no | Limit the connector to the listed scopes, such as one zone or one account. |
| `CLOUDFLARE_UPSTREAM_FINGERPRINT` | no | Expected fingerprint of the upstream server; a different one is refused. |

Transport, port, TLS profile and telemetry settings that every connector shares come from the SDK (`SCION_*` and `MCP_*`; see the scion-sdk documentation). Secrets are never written to logs.

## Development

```bash
scripts/bootstrap.sh
uv run pytest
```

Architecture and the full environment-variable reference are in [`docs/`](docs/).

## License

MIT. See [LICENSE](LICENSE).
