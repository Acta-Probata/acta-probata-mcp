"""Metadata coherence: the published tool count must match the live MCP server."""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

from acta_probata_mcp.server import build_server

ROOT = Path(__file__).resolve().parents[1]
COUNT = 11
NUMBER_WORDS = {"eight": 8, "ten": 10, "eleven": 11, "nine": 9, "seven": 7, "twelve": 12}


def tool_names() -> list:
    return [tool.name for tool in asyncio.run(build_server().list_tools())]


def test_the_server_exposes_exactly_eleven_tools():
    names = tool_names()
    assert len(names) == COUNT
    assert names[0] == "evaluate_evidence_readiness"


def test_pyproject_declares_the_live_tool_count():
    match = re.search(r"exposing (\w+) deterministic", (ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert match and NUMBER_WORDS[match.group(1).lower()] == COUNT


def test_citation_declares_the_live_tool_count():
    match = re.search(r"exposing (\w+) deterministic", (ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    assert match and NUMBER_WORDS[match.group(1).lower()] == COUNT


def test_readme_declares_the_live_tool_count_and_lists_every_tool():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "eleven deterministic forensic tools" in text
    assert "## The eleven tools" in text
    assert "The ten tools" not in text and "ten deterministic" not in text
    listed = set(re.findall(r"^\| `([a-z_]+)\(", text, re.M))
    assert listed == set(tool_names())


def test_server_json_declares_the_live_tool_count():
    detail = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    assert re.search(rf"\b{COUNT}\b", detail["description"])


def test_no_stale_tool_count_claim_remains():
    for name in ("pyproject.toml", "CITATION.cff", "README.md", "server.json", "src/acta_probata_mcp/server.py"):
        text = (ROOT / name).read_text(encoding="utf-8")
        for match in re.finditer(r"\b(eight|ten)\b[^.\n]{0,40}tool|\btools?\b[^.\n]{0,20}\b(eight|ten)\b", text, re.IGNORECASE):
            raise AssertionError(f"{name}: stale tool count claim {match.group(0)!r}")
