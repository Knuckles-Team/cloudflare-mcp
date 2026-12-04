# Changelog

## [0.1.2] - 2026-12-03

### Added
- Typed tools (served as `edge_<operation>`) for zones, DNS records with the proxy flag, TLS mode, Email Routing, mail authentication records, tunnel ingress, Access applications and policies, WAF and rate-limit rules and Turnstile widgets, all on the shared governance guards.
- The scope allow list reads account identifiers as well as zone identifiers; the audit of a write holds the old and new value; a Turnstile secret rotation returns the new key once as a declared secret-bearing field.
- A fixture provider and bound tests for each operation group, the shared guards, the hot-path journey and the packaged content.

## [0.1.1] - 2026-12-03

### Changed
- Require scion-sdk 0.14.1. The server starts under the SDK's served-security profile and its owner-approval check.

