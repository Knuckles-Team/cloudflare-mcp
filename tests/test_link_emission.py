"""DNS and proxy records join the network-edge link by record name (CONN-CLOUDFLARE-MCP-R026)."""

from __future__ import annotations

import asyncio

import pytest
from link_support import sync_source
from scion_sdk.ingest import load_declaration
from scion_sdk.links import get_contract, normalize_key

PACKAGE = "cloudflare_mcp"
SOURCE = "cloudflare-dns-records"
CONTRACT = "network-edge-link"
ZONES = [{"id": "zone-1", "name": "example.test"}]


def _sync(records: list[dict[str, object]]):
    return asyncio.run(
        sync_source(PACKAGE, SOURCE, records, parents={"cloudflare-zones": ZONES})
    )


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R026")
def test_the_dns_source_declares_a_peer_edge_of_the_contract() -> None:
    spec = load_declaration(PACKAGE).source(SOURCE)
    assert spec is not None and spec.record_type == "CloudflareOperation"
    assert spec.for_each is not None and spec.for_each.argument == "zone_id"
    (edge,) = spec.edges
    assert (edge.contract, edge.role) == (CONTRACT, "peer")
    assert (edge.relationship, edge.target_field) == ("hasLinkKey", "name")


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R026")
def test_a_record_mints_the_shared_hostname_key_through_the_contract() -> None:
    contract = get_contract(CONTRACT)
    records = [
        {"id": "r1", "type": "A", "name": "WWW.Example.test", "content": "192.0.2.1"},
        {
            "id": "r2",
            "type": "CNAME",
            "name": "*.example.test.",
            "content": "x.example.test",
        },
    ]
    report, batches = _sync(records)
    assert report.state == "completed" and report.link_refusals == 0
    (changes,) = batches
    expected = {r["id"]: normalize_key(contract, r["name"]) for r in records}
    assert expected == {
        "r1": "hostname:www.example.test",
        "r2": "hostname:*.example.test",
    }
    assert {
        e.id: e.properties for e in changes.entities if e.node_type == "LinkKey"
    } == {
        f"linkkey:{CONTRACT}:{key}": {"contract": CONTRACT, "key": key}
        for key in expected.values()
    }
    assert {
        (r.source.id, r.target)
        for r in changes.relationships
        if r.relationship == "hasLinkKey"
    } == {(rid, f"linkkey:{CONTRACT}:{key}") for rid, key in expected.items()}
    _, replay = _sync(records)
    assert [e.id for e in replay[0].entities] == [e.id for e in changes.entities]


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R026")
def test_an_unusable_name_is_refused_for_that_edge_not_the_run() -> None:
    records = [
        {"id": "r1", "type": "TXT", "name": "not a host", "content": "v=spf1"},
        {"id": "r2", "type": "A", "name": "ok.example.test", "content": "192.0.2.2"},
    ]
    report, batches = _sync(records)
    assert report.state == "completed" and report.submitted == 2
    assert report.link_refusals == 1
    (sample,) = report.link_refusal_samples
    assert (sample.record_id, sample.code, sample.contract) == (
        "r1",
        "LINK_KEY_INVALID",
        CONTRACT,
    )
    (changes,) = batches
    assert {e.id for e in changes.entities if e.node_type == "LinkKey"} == {
        f"linkkey:{CONTRACT}:hostname:ok.example.test"
    }


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R026")
def test_the_served_declaration_reads_back_with_its_edge() -> None:
    """``connector://resources`` serves the declaration, edge included, and it parses again."""
    import json

    from fastmcp import Client
    from scion_sdk.connector import build_server
    from scion_sdk.manifest.sources import IngestSourceDeclaration

    async def read() -> str:
        server = build_server(
            PACKAGE, command_args=["--transport", "stdio", "--auth-type", "none"]
        )[1]
        async with Client(server) as client:
            return (await client.read_resource("connector://resources"))[0].text

    declaration = IngestSourceDeclaration.model_validate(
        json.loads(asyncio.run(read()))
    )
    served = declaration.source("cloudflare-dns-records")
    assert served is not None
    assert [(e.contract, e.role, e.relationship) for e in served.edges] == [
        ("network-edge-link", "peer", "hasLinkKey")
    ]
