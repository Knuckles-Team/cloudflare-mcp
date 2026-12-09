"""CONN-CLOUDFLARE-MCP-R013: fleet onboarding under arbora.

One fleet entry, lazy namespaces and a passing coverage gate: the connector
resolves as a single entry from its installed distribution, the upstream
declaration is always present but disabled while its URL setting is unset (no
upstream is contacted at build time), and the served surface satisfies the
SDK's declared surface contract.
"""

import importlib
from unittest import mock

import pytest
from scion_sdk.connector import installed_connectors, resolve_connector
from scion_sdk.testing.surface_check import surface_check

NAMESPACE = "cloudflare"
FLEET_NAME = "cloudflare-mcp"
PACKAGE = "cloudflare_mcp"


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R013")
def test_single_entry_passes_coverage_gate():
    # --- One fleet entry -----------------------------------------------
    # The installed distribution declares exactly one connector, resolved by
    # its fleet name — what the arbora fleet catalog serves.
    entries = [r for r in installed_connectors() if r.distribution == FLEET_NAME]
    assert len(entries) == 1
    resolved = resolve_connector(PACKAGE)
    assert resolved.name == FLEET_NAME
    assert resolved.version

    # --- Lazy namespaces --------------------------------------------------
    # The upstream declaration is always present (the SDK serves namespace
    # registry tools only for a connector that declares an upstream) but
    # stays disabled while the URL setting is unset: no upstream is contacted
    # at build time and the namespace activates lazily from the setting.
    # The settings reader is replaced for the build call, so the process
    # environment is never touched.
    upstreams = importlib.import_module(f"{PACKAGE}.upstreams")

    def unset(key, default=None, cast=None):
        return default

    def url_only(key, default=None, cast=None):
        return (
            "https://provider.example/mcp" if key == upstreams.URL_SETTING else default
        )

    with mock.patch.object(upstreams, "setting", unset):
        disabled = upstreams.build_upstreams()
    assert len(disabled) == 1
    assert disabled[0].name == NAMESPACE
    assert disabled[0].enabled is False

    with mock.patch.object(upstreams, "setting", url_only):
        enabled = upstreams.build_upstreams()
    assert enabled[0].enabled is True
    assert enabled[0].url == "https://provider.example/mcp"

    # --- Coverage gate -----------------------------------------------------
    # The served surface (tools, prompts, skills, resources) satisfies the
    # declared surface contract — the gate the fleet onboarding runs under
    # arbora. Zero findings means the served surface covers the declaration.
    assert surface_check(PACKAGE) == []
