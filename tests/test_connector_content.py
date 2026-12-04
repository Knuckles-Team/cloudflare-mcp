"""CONN-CLOUDFLARE-MCP-R022: the served pack matches the built wheel."""

import subprocess
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "cloudflare_mcp"


def _wheel_names(tmp_path: Path) -> set[str]:
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(tmp_path / "dist"), str(ROOT)],
        check=True,
        capture_output=True,
        cwd=tmp_path,
    )
    wheel = next((tmp_path / "dist").glob("cloudflare_mcp-*.whl"))
    return set(zipfile.ZipFile(wheel).namelist())


@pytest.mark.spec("CONN-CLOUDFLARE-MCP-R022")
def test_served_content_matches_the_built_wheel_contents(tmp_path):
    import cloudflare_mcp

    assert cloudflare_mcp.connector is not None
    names = _wheel_names(tmp_path)
    for folder in ("ontology", "skills", "prompts"):
        packaged = {
            f"cloudflare_mcp/{p.relative_to(PACKAGE).as_posix()}"
            for p in (PACKAGE / folder).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        }
        assert packaged, folder
        assert packaged <= names, (folder, packaged - names)
    tracked = subprocess.run(
        ["git", "ls-files", "--", "*connector_manifest*"],
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=False,
    ).stdout
    assert tracked.strip() == ""
