---
name: cloudflare-operations
skill_type: skill
domain: connector
description: Operate Cloudflare through its provider tools served as cloudflare_<tool>. Use when reading or changing Cloudflare state.
---

# Cloudflare operations

1. Call `cloudflare_whoami` to see which account the connection acts as. Find the operation with `cloudflare_search`, or read `cloudflare_docs`; every provider tool is served as `cloudflare_<tool>`.
2. Read first: `cloudflare_search`, `cloudflare_docs` and `cloudflare_whoami` change nothing.
3. `cloudflare_execute` calls the provider API. A write returns a confirmation request: approve it, or it is refused with `WRITE_NOT_APPROVED`.
4. Refusal codes: `WRITE_NOT_APPROVED`, `SCOPE_NOT_ALLOWED`, `CREDENTIAL_UNSET`, `RATE_LIMITED`, `UPSTREAM_ERROR`.
5. Namespaces: `registry_list_namespaces` lists the provider namespaces with their state, `registry_activate` reveals one to this session (`UPSTREAM_NAMESPACE_UNKNOWN`, `UPSTREAM_DISABLED` or `UPSTREAM_ACTIVE_CAP` refuse it), `registry_status` checks its health, and `registry_deactivate` hides it again.

6. Typed tools, one per operation, over `cloudflare_execute`. They share the same approval, scope check, audit and typed refusals; prefer them to hand-written code:
   - Zones: `edge_list_zones`, `edge_get_zone`, `edge_get_zone_settings`
   - DNS records: `edge_list_dns_records`, `edge_get_dns_record`, `edge_create_dns_record`, `edge_update_dns_record`, `edge_delete_dns_record`
   - TLS mode: `edge_get_tls_mode`, `edge_set_tls_mode`
   - Email Routing: `edge_get_email_routing`, `edge_enable_email_routing`, `edge_disable_email_routing`, `edge_list_email_routing_rules`, `edge_create_email_routing_rule`, `edge_update_email_routing_rule`, `edge_delete_email_routing_rule`, `edge_list_email_routing_destinations`, `edge_create_email_routing_destination`, `edge_delete_email_routing_destination`
   - Tunnels: `edge_list_tunnels`, `edge_get_tunnel`, `edge_get_tunnel_ingress`, `edge_replace_tunnel_ingress`, `edge_list_tunnel_connections`
   - Access: `edge_list_access_applications`, `edge_get_access_application`, `edge_create_access_application`, `edge_update_access_application`, `edge_delete_access_application`, `edge_list_access_policies`, `edge_get_access_policy`, `edge_create_access_policy`, `edge_update_access_policy`, `edge_delete_access_policy`, `edge_list_access_service_tokens`, `edge_access_find_for_hostname`, `edge_access_get_policy_rules`, `edge_access_grant`, `edge_access_revoke`
   - Onboarding access: `edge_access_grant` creates one new marked application for explicit emails and a named hostname list; `edge_access_revoke` removes an email from marked applications only. Never edit a wildcard or catch-all application.
   - WAF and rate limits: `edge_list_rulesets`, `edge_list_firewall_rules`, `edge_get_firewall_rule`, `edge_create_firewall_rule`, `edge_update_firewall_rule`, `edge_delete_firewall_rule`, `edge_list_rate_limit_rules`, `edge_get_rate_limit_rule`, `edge_create_rate_limit_rule`, `edge_update_rate_limit_rule`, `edge_delete_rate_limit_rule`
   - Turnstile: `edge_list_turnstile_widgets`, `edge_get_turnstile_widget`, `edge_create_turnstile_widget`, `edge_update_turnstile_widget`, `edge_delete_turnstile_widget`, `edge_rotate_turnstile_secret`
   - Mail authentication: `edge_get_mail_auth_records`, `edge_publish_mail_auth_records`, `edge_verify_mail_auth_records`
7. Typed refusals raised before any request: `INVALID_ARGUMENT`, `RECORD_TYPE_NOT_PROXIABLE`, `INGRESS_INVALID`, `APPLICATION_WITHOUT_POLICY`, `POLICY_OPEN_TO_EVERYONE`, `EXPRESSION_TOO_LONG`, `RULE_INCOMPLETE`, `DOMAINS_EMPTY`. The scope allow list `CLOUDFLARE_ALLOWED_SCOPES` holds zone and account identifiers.
