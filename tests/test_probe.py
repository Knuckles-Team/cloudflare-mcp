"""The probe reports the upstream fingerprint and exits 1 on drift."""

from types import SimpleNamespace

import pytest

from cloudflare_mcp import probe


def _tool(name):
    return SimpleNamespace(
        name=name,
        inputSchema={"type": "object", "properties": {"zone_id": {"type": "string"}}},
        outputSchema=None,
    )


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R002")
def test_probe_reports_drift(monkeypatch, capsys):
    async def tools(url):
        return [_tool("get_zones"), _tool("get_zones_zone_id_dns_records")]

    monkeypatch.setattr(probe, "_tools", tools)
    monkeypatch.setenv(probe.URL_SETTING, "https://upstream.invalid/mcp")
    monkeypatch.delenv(probe.FINGERPRINT_SETTING, raising=False)
    assert probe.main() == 0
    assert '"tools": 2' in capsys.readouterr().out
    monkeypatch.setenv(probe.FINGERPRINT_SETTING, "0" * 64)
    assert probe.main() == 1


def test_probe_failure_does_not_leak_the_token(monkeypatch):
    import asyncio

    import pytest

    class Boom:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("401 for Bearer tok-abc123 rejected")

    monkeypatch.setattr(probe, "Client", Boom)
    monkeypatch.setenv("CLOUDFLARE_TOKEN", "tok-abc123")
    with pytest.raises(RuntimeError) as failure:
        asyncio.run(probe._tools("https://upstream.invalid/mcp"))
    assert "tok-abc123" not in str(failure.value)
    assert failure.value.__cause__ is None
    assert failure.value.__suppress_context__
