"""Distribution metadata: PyPI ownership proof, official MCP registry manifest, Glama ownership."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MCP_NAME = "io.github.Acta-Probata/acta-probata-mcp"


def test_version_is_consistent_everywhere():
    from acta_probata_mcp import __version__

    assert __version__ == "1.1.3"
    assert 'version = "1.1.3"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version: "1.1.3"' in (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    server = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    assert server["version"] == "1.1.3"
    assert server["packages"][0]["version"] == "1.1.3"


def test_readme_carries_the_pypi_ownership_line():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"mcp-name: {MCP_NAME}" in readme
    assert "<!--" not in readme.split("mcp-name:")[0].split("\n")[-1]


def test_official_registry_manifest():
    server = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    assert server["name"] == MCP_NAME
    assert len(server["description"]) <= 100 and len(server["description"]) > 30
    assert "!" not in server["description"]
    assert server["repository"] == {"url": "https://github.com/Acta-Probata/acta-probata-mcp", "source": "github"}
    package = server["packages"][0]
    assert package["registryType"] == "pypi"
    assert package["identifier"] == "acta-probata-mcp"
    assert package["transport"] == {"type": "stdio"}
    assert "environmentVariables" not in package
    assert "remotes" not in server


def test_readme_links_the_public_listings():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for url in (
        "https://glama.ai/mcp/servers/oqdsw7ye6d",
        "https://registry.modelcontextprotocol.io/v0/servers?search=io.github.Acta-Probata/acta-probata-mcp",
        "https://osf.io/preprints/metaarxiv/h8tbq_v1",
    ):
        assert url in readme, url


def test_glama_ownership_file():
    glama = json.loads((ROOT / "glama.json").read_text(encoding="utf-8"))
    assert glama["maintainers"] == ["actaprobata"]
    assert glama["$schema"] == "https://glama.ai/mcp/schemas/server.json"


def test_registry_workflow_uses_github_oidc_without_secrets():
    workflow = (ROOT / ".github" / "workflows" / "publish-mcp-registry.yml").read_text(encoding="utf-8")
    assert "mcp-publisher login github-oidc" in workflow
    assert "mcp-publisher publish" in workflow
    assert "mcp-publisher validate" in workflow
    assert "id-token: write" in workflow
    assert "secrets." not in workflow
    assert "workflow_dispatch" in workflow and "release:" in workflow
