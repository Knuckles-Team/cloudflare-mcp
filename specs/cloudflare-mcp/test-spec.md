# CONN-CLOUDFLARE-MCP — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Level | Setup and input | Expected observation | Evidence |
|---|---|---|---|---|---|
| T-001 | `CONN-CLOUDFLARE-MCP-R001` | Contract | `tests/test_upstreams.py::test_upstream_declared_without_host` | Declare the provider upstream holds. |  |
| T-002 | `CONN-CLOUDFLARE-MCP-R002` | Contract | `tests/test_probe.py::test_probe_reports_drift` | Probe the upstream tool list holds. |  |
| T-003 | `CONN-CLOUDFLARE-MCP-R003` | Contract | `tests/test_zone_tools.py::test_zone_reads_are_typed_reads` | Zone tools holds. |  |
| T-004 | `CONN-CLOUDFLARE-MCP-R004` | Contract | `tests/test_dns_record_tools.py::test_one_tool_per_record_operation` | DNS record tools holds. |  |
| T-005 | `CONN-CLOUDFLARE-MCP-R005` | Contract | `tests/test_dns_record_tools.py::test_proxied_flag_and_unproxiable_refusal` | Proxy flag holds. |  |
| T-006 | `CONN-CLOUDFLARE-MCP-R006` | Contract | `tests/test_tls_tools.py::test_tls_mode_closed_set` | TLS mode holds. |  |
| T-007 | `CONN-CLOUDFLARE-MCP-R007` | Contract | `tests/test_email_routing_tools.py::test_routing_enable_rules_destinations` | Email Routing holds. |  |
| T-008 | `CONN-CLOUDFLARE-MCP-R008` | Contract | `tests/test_mail_auth_tools.py::test_dkim_spf_dmarc_publish_and_verify` | Mail authentication records holds. |  |
| T-009 | `CONN-CLOUDFLARE-MCP-R009` | Contract | `tests/test_governance.py::test_unapproved_write_sends_nothing_upstream` | Write approval for DNS changes holds. |  |
| T-010 | `CONN-CLOUDFLARE-MCP-R010` | Contract | `tests/test_governance.py::test_each_failure_has_a_typed_code` | Typed refusals holds. |  |
| T-011 | `CONN-CLOUDFLARE-MCP-R011` | Contract | `tests/test_governance.py::test_foreign_scope_refused_before_upstream` | Zone allow list holds. |  |
| T-012 | `CONN-CLOUDFLARE-MCP-R012` | Contract | `tests/test_governance.py::test_audit_record_redacts_secrets` | Audit holds. |  |
| T-013 | `CONN-CLOUDFLARE-MCP-R012.1` | Contract | `tests/test_audit.py::test_write_audit_record_has_old_and_new_value` | Audit old and new values holds. |  |
| T-014 | `CONN-CLOUDFLARE-MCP-R013` | Contract | `tests/integration/test_fleet_coverage.py::test_single_entry_passes_coverage_gate` | Fleet onboarding holds. |  |
| T-015 | `CONN-CLOUDFLARE-MCP-R014` | Contract | `tests/integration/test_edge_journey_served.py::test_record_tls_and_mail_auth_journey` | Hot-path proof holds. |  |
| T-016 | `CONN-CLOUDFLARE-MCP-R015` | Contract | `tests/test_coverage.py::test_served_tools_cover_upstream_with_typed_schemas` | Served coverage holds. |  |
| T-017 | `CONN-CLOUDFLARE-MCP-R016` | Contract | `tests/test_declared_surface.py::test_declared_upstream_tools_match_the_published_list` | The declared upstream surface holds. |  |
| T-018 | `CONN-CLOUDFLARE-MCP-R017` | Contract | `tests/test_tunnel_tools.py::test_ingress_replace_validates_catch_all_and_scope_before_upstream` | Tunnel configuration tools holds. |  |
| T-019 | `CONN-CLOUDFLARE-MCP-R018` | Contract | `tests/test_access_tools.py::test_application_without_policy_and_open_policy_are_refused` | Access application and policy tools holds. |  |
| T-020 | `CONN-CLOUDFLARE-MCP-R019` | Contract | `tests/test_waf_tools.py::test_rule_writes_validate_expression_and_audit_old_and_new` | WAF and rate-limit rule tools holds. |  |
| T-021 | `CONN-CLOUDFLARE-MCP-R020` | Contract | `tests/test_turnstile_tools.py::test_secret_key_appears_only_in_the_rotate_result_and_never_in_audit` | Turnstile widget tools holds. |  |
| T-022 | `CONN-CLOUDFLARE-MCP-R021` | Contract | `tests/test_governance.py::test_edge_write_tools_use_the_shared_guards_and_account_scope` | Edge facades share the write guards holds. |  |
| T-023 | `CONN-CLOUDFLARE-MCP-R022` | Contract | `tests/test_connector_content.py::test_served_content_matches_the_built_wheel_contents` | The connector pack is complete and publishable holds. |  |
| T-024 | `CONN-CLOUDFLARE-MCP-R023` | Contract | `tests/test_tls_tools.py::test_insecure_tls_mode_refused` | Refuse insecure edge TLS modes holds. |  |
| T-025 | `CONN-CLOUDFLARE-MCP-R027` | `tests/test_repo_video_source.py::test_the_video_source_shape_is_valid` |
| T-026 | `CONN-CLOUDFLARE-MCP-R027` | `tests/test_repo_video_source.py::test_the_video_source_stays_inside_the_sentence_ceiling` |
| T-027 | `CONN-CLOUDFLARE-MCP-R027` | `tests/test_repo_video_source.py::test_the_video_source_names_its_grounding` |
| T-028 | `CONN-CLOUDFLARE-MCP-R027` | `tests/test_repo_video_source.py::test_the_video_source_holds_no_private_content` |
| T-029 | `CONN-CLOUDFLARE-MCP-R028` | `tests/test_repo_video_source.py::test_the_scene_content_digest_matches_the_sources` |
| T-030 | `CONN-CLOUDFLARE-MCP-R028` | `tests/test_repo_video_source.py::test_the_readme_links_the_video_by_release_asset_url` |
| T-031 | `CONN-CLOUDFLARE-MCP-R029` | `tests/test_repo_video_source.py::test_the_video_source_shape_is_valid` |
| T-032 | `CONN-CLOUDFLARE-MCP-R029` | `tests/test_repo_video_source.py::test_the_video_source_stays_inside_the_sentence_ceiling` |
| T-033 | `CONN-CLOUDFLARE-MCP-R029` | `tests/test_repo_video_source.py::test_the_video_source_names_its_grounding` |
| T-034 | `CONN-CLOUDFLARE-MCP-R029` | `tests/test_repo_video_source.py::test_the_video_source_holds_no_private_content` |
| T-035 | `CONN-CLOUDFLARE-MCP-R030` | `tests/test_repo_video_source.py::test_the_scene_content_digest_matches_the_sources` |
| T-036 | `CONN-CLOUDFLARE-MCP-R030` | `tests/test_repo_video_source.py::test_the_readme_links_the_video_by_release_asset_url` |

## Negative and boundary cases

Refusals and denials are proved by the bound tests of `CONN-CLOUDFLARE-MCP-R001` and its siblings.

## Quality and release proof

The shared `tests-fast`, `spec` and `connector-standard` hooks pass on the pull request.

## Row test entries

- `CONN-CLOUDFLARE-MCP-R029`: `tests/test_repo_video_source.py::test_the_video_source_shape_is_valid` (with the ceiling, grounding and privacy tests beside it): the committed source validates against its shape, stays inside the sentence ceiling, names the document each sentence echoes, and holds no private content.
- `CONN-CLOUDFLARE-MCP-R030`: `tests/test_repo_video_source.py::test_the_scene_content_digest_matches_the_sources` (with the release-asset embed test beside it): the recorded scene content digest matches the committed scene sources, and the README links the video by release asset URL.

- `CONN-CLOUDFLARE-MCP-R027`: `tests/test_repo_video_source.py::test_the_video_source_shape_is_valid` (with the ceiling, grounding and privacy tests beside it): the committed source validates against its shape, stays inside the sentence ceiling, names the document each sentence echoes, and holds no private content.
- `CONN-CLOUDFLARE-MCP-R028`: `tests/test_repo_video_source.py::test_the_scene_content_digest_matches_the_sources` (with the release-asset embed test beside it): the recorded scene content digest matches the committed scene sources, and the README links the video by release asset URL.

- `CONN-CLOUDFLARE-MCP-R024`: `tests/test_scion_0_17.py::test_the_scion_sdk_0_17_line_is_served` — parses pyproject.toml, asserts every scion-sdk requirement holds >=0.17.1,<0.18, reads uv.lock for a resolved scion-sdk of 0.17 or newer, and imports the SDK RefusalError the served refusals ride on.
- `CONN-CLOUDFLARE-MCP-R025`: `tests/test_surface_aggregator.py::test_the_served_surface_is_byte_identical` (planned): the served surface reads byte-identical through the declaration module alone and through the aggregator's reachable modules.
- `CONN-CLOUDFLARE-MCP-R026`: `tests/test_link_emission.py::test_a_record_mints_the_shared_hostname_key_through_the_contract` — syncs recorded zones and records through the SDK runner and asserts the key node ids and `hasLinkKey` relationships match the contract's normalization of each name, and that a replay mints the same nodes; `::test_an_unusable_name_is_refused_for_that_edge_not_the_run` asserts the per-edge refusal; `::test_the_dns_source_declares_a_peer_edge_of_the_contract` asserts the declaration; `::test_the_served_declaration_reads_back_with_its_edge` reads the served `connector://resources` declaration end to end and asserts the edge survives the round trip.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-CLOUDFLARE-MCP-R024` | n/a: the row reads a manifest and a lock, it takes no input | n/a: the dependency set is fixed by pyproject.toml | n/a: resolution is single-threaded at build time | n/a: the manifest and the lock resolve whole or not at all | n/a: reading them is a pure read | n/a: no I/O beyond the local files | n/a: the row holds no credential | `CONN-CLOUDFLARE-MCP-R024` (the bound test fails when a pin drops below the 0.17 floor or the lock resolves an older release) |
| `CONN-CLOUDFLARE-MCP-R025` | `CONN-CLOUDFLARE-MCP-R025` (a malformed aggregator re-export refuses at the reader, naming the module and the line). | `CONN-CLOUDFLARE-MCP-R025` (the reader follows the aggregator's in-package imports; without the reachable modules it reads nothing rather than a partial surface). | n/a: the audit reads the package offline and holds no shared state. | n/a: the audit reads every reachable module in one run and reports all gaps at once. | n/a: the read is deterministic over the package content. | n/a: the read sets no limit and walks the package only. | n/a: the audit reads the package and holds no credentials. | n/a: the re-export is a module shape inside the package; a rollback restores the single-module declaration file. |
| `CONN-CLOUDFLARE-MCP-R026` | `CONN-CLOUDFLARE-MCP-R026` (a value that is no key is refused for that edge) | n/a: the row reads only the record the source tool already returned | n/a: the key is a pure function of one record and holds no shared state | `CONN-CLOUDFLARE-MCP-R026` (one refused key leaves the record's other edges and every other record) | `CONN-CLOUDFLARE-MCP-R026` (the same record mints the same key node on every replay) | n/a: the sync budget of the SDK bounds the run and the row adds one key per record | n/a: the edge reads fields of records the read-only source tool already returned | `CONN-CLOUDFLARE-MCP-R026` (the bound test fails when the contract stops taking the declared class and role) |
| `CONN-CLOUDFLARE-MCP-R027` | `CONN-CLOUDFLARE-MCP-R027` (an empty sentence or a broken palette color refuses, named by the bound test) | n/a: the bound test reads no external service | n/a: one test process reads the files | n/a: validation refuses before any upload | n/a: the suite reruns identically | n/a: the suite bounds the run | n/a: the test reads the checkout only | n/a: no state persists between releases |
| `CONN-CLOUDFLARE-MCP-R028` | `CONN-CLOUDFLARE-MCP-R028` (a stale digest refuses before any upload) | n/a: the README holds a plain release URL | n/a: one release cuts per version | n/a: a missing asset fails the release procedure | n/a: cutting the release is idempotent | n/a: the release procedure bounds the run | n/a: only the owner cuts a release | n/a: a removed release fails the embed check |
| `CONN-CLOUDFLARE-MCP-R029` | `CONN-CLOUDFLARE-MCP-R029` (an empty sentence or a broken palette color refuses, named by the bound test) | n/a: the bound test reads no external service | n/a: one test process reads the files | n/a: validation refuses before any upload | n/a: the suite reruns identically | n/a: the suite bounds the run | n/a: the test reads the checkout only | n/a: no state persists between releases |
| `CONN-CLOUDFLARE-MCP-R030` | `CONN-CLOUDFLARE-MCP-R030` (a stale digest refuses before any upload) | n/a: the README holds a plain release URL | n/a: one release cuts per version | n/a: a missing asset fails the release procedure | n/a: cutting the release is idempotent | n/a: the release procedure bounds the run | n/a: only the owner cuts a release | n/a: a removed release fails the embed check |
