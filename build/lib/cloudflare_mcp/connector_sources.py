"""Declared data sources. A wrapped upstream declares only the read it exposes for identity."""

from __future__ import annotations

from scion_sdk.ingest.live_declaration import source_meta

SCHEMA_VERSION = 1

SOURCES = (
    source_meta(
        tool="cloudflare_whoami",
        source_id="cloudflare-identity",
        record_type="identity",
        id_field="id",
    ),
    source_meta(
        tool="edge_list_zones",
        source_id="cloudflare-zones",
        record_type="CloudflareOperation",
        id_field="id",
        records_path="result",
        title_field="name",
        description="The zones of the account, followed by the DNS record source.",
    ),
    source_meta(
        tool="edge_list_dns_records",
        source_id="cloudflare-dns-records",
        record_type="CloudflareOperation",
        id_field="id",
        records_path="result",
        title_field="name",
        text_field="content",
        description="The DNS and proxy records of each zone.",
        for_each={"source": "cloudflare-zones", "argument": "zone_id", "field": "id"},
        edges=[
            {
                "relationship": "hasLinkKey",
                "target_field": "name",
                "contract": "network-edge-link",
                "role": "peer",
            }
        ],
    ),
)
