# CONN-CLOUDFLARE-MCP — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

- [ ] T001 [US1] CONN-CLOUDFLARE-MCP-R001 Declare the provider upstream.
- [ ] T002 [US2] CONN-CLOUDFLARE-MCP-R002 Probe the upstream tool list.
- [ ] T003 [US3] CONN-CLOUDFLARE-MCP-R003 Zone tools.
- [ ] T004 [US4] CONN-CLOUDFLARE-MCP-R004 DNS record tools.
- [ ] T005 [US5] CONN-CLOUDFLARE-MCP-R005 Proxy flag.
- [ ] T006 [US6] CONN-CLOUDFLARE-MCP-R006 TLS mode.
- [ ] T007 [US7] CONN-CLOUDFLARE-MCP-R007 Email Routing.
- [ ] T008 [US8] CONN-CLOUDFLARE-MCP-R008 Mail authentication records.
- [ ] T009 [US9] CONN-CLOUDFLARE-MCP-R009 Write approval for DNS changes.
- [ ] T010 [US10] CONN-CLOUDFLARE-MCP-R010 Typed refusals.
- [ ] T011 [US11] CONN-CLOUDFLARE-MCP-R011 Zone allow list.
- [ ] T012 [US12] CONN-CLOUDFLARE-MCP-R012 Audit.
- [ ] T013 [US13] CONN-CLOUDFLARE-MCP-R012.1 Audit old and new values.
- [ ] T014 [US14] CONN-CLOUDFLARE-MCP-R013 Fleet onboarding.
- [ ] T015 [US15] CONN-CLOUDFLARE-MCP-R014 Hot-path proof.
- [ ] T016 [US16] CONN-CLOUDFLARE-MCP-R015 Served coverage.
- [ ] T017 [US17] CONN-CLOUDFLARE-MCP-R016 Declared upstream surface.
- [ ] T018 [US18] CONN-CLOUDFLARE-MCP-R017 Tunnel configuration tools.
- [ ] T019 [US19] CONN-CLOUDFLARE-MCP-R018 Access application and policy tools.
- [ ] T020 [US20] CONN-CLOUDFLARE-MCP-R019 WAF and rate-limit rule tools.
- [ ] T021 [US21] CONN-CLOUDFLARE-MCP-R020 Turnstile widget tools.
- [ ] T022 [US22] CONN-CLOUDFLARE-MCP-R021 Edge facades share the write guards.
- [ ] T023 [US23] CONN-CLOUDFLARE-MCP-R022 The connector pack is complete and publishable.
- [ ] T024 [US24] CONN-CLOUDFLARE-MCP-R023 Refuse insecure edge TLS modes.
- [x] T025 [US1] CONN-CLOUDFLARE-MCP-R024 Run on the scion-sdk the connector declares: bind the installed-version test.
- [ ] T026 [US1] CONN-CLOUDFLARE-MCP-R025 Serve the surface through the package aggregator: keep the declaration module as the re-export, keep the served surface byte-identical and bind the differential test.
- [ ] T027 [US1] CONN-CLOUDFLARE-MCP-R026 Declare the record source and its peer edge of the network-edge link and bind the tests.
- [ ] T028 [US1] CONN-CLOUDFLARE-MCP-R027 Cloudflare operator agent: use the Cloudflare tools safely.
- [ ] T029 [US1] CONN-CLOUDFLARE-MCP-R028 Cloudflare zone administrator agent: keep DNS, TLS and email routing of public zones correct.
- [ ] T030 [US1] CONN-CLOUDFLARE-MCP-R029 The connector declares what it provides to the core.
- [ ] T031 [US1] CONN-CLOUDFLARE-MCP-R030 Every hand-written tool states its effect: read, write or destructive.
- [ ] T032 [US1] CONN-CLOUDFLARE-MCP-R031 A destructive tool runs only on an approval for that call.
