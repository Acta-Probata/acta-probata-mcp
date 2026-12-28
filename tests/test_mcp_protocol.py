
"""Real protocol exchange: the server lists its tools, calls each one and reads both resources."""

import asyncio
import json

from acta_probata_mcp.server import build_server

EXPECTED_TOOLS = {
    "check_stoichiometry",
    "check_proprietary_blend",
    "check_capsule_capacity",
    "check_heavy_metals_loq",
    "check_eu_regulatory_status",
    "audit_micronutrient_stack",
    "parse_and_audit_label_text",
    "verify_opencoa_document",
    "check_eu_health_claim",
    "parse_and_audit_coa_text",
    "evaluate_evidence_readiness",
}


def _run(coroutine):
    return asyncio.run(coroutine)


def _blocks(result):
    """mcp 1.x returns a list of content blocks, mcp 2.x a CallToolResult."""
    return result.content if hasattr(result, "content") else result


def _resource_text(items):
    first = items[0]
    return first.text if hasattr(first, "text") else first.content


def test_list_tools_exposes_the_eight_tools():
    server = build_server()
    tools = _run(server.list_tools())
    assert {tool.name for tool in tools} == EXPECTED_TOOLS
    for tool in tools:
        assert tool.description and len(tool.description) > 20
        assert tool.inputSchema.get("type") == "object"


def test_every_tool_carries_read_only_annotations():
    """The eight tools are pure functions: they must advertise readOnlyHint and never destroy data."""
    server = build_server()
    tools = _run(server.list_tools())
    for tool in tools:
        annotations = getattr(tool, "annotations", None)
        assert annotations is not None, f"{tool.name} has no annotations"
        assert annotations.readOnlyHint is True, tool.name
        assert annotations.destructiveHint is False, tool.name
        assert annotations.idempotentHint is True, tool.name
        assert annotations.openWorldHint is False, tool.name


def test_call_tool_returns_a_json_payload_for_each_tool():
    server = build_server()
    calls = {
        "check_stoichiometry": {"salt_type": "magnesium bisglycinate", "compound_mg": 1000, "elemental_mg": 141},
        "check_proprietary_blend": {"total_blend_mg": 1000, "ingredient_count": 5, "target_rank": 2},
        "check_capsule_capacity": {"total_active_mg": 700, "capsule_count": 1, "capsule_size": "00"},
        "check_heavy_metals_loq": {"metal": "lead", "daily_serving_g": 2, "loq_mg_kg": 0.05, "below_loq": True},
        "check_eu_regulatory_status": {"ingredient_name": "beta-NMN", "daily_dose_mg": 300},
        "audit_micronutrient_stack": {"items": [{"name": "Zinc", "dose": 30, "unit": "mg"}], "jurisdiction": "EU"},
        "verify_opencoa_document": {"document": {"schema_version": "1.0.0", "document_id": "d", "scope": "finished_product", "product": {}, "laboratory": {}, "assays": []}},
        "parse_and_audit_label_text": {"label_text": "Serving size: 1 capsule\nZinc 15 mg"},
        "check_eu_health_claim": {"query": "isomaltulose"},
        "parse_and_audit_coa_text": {"coa_text": "Certificate of analysis\nLead (Pb) 0.12 mg/kg (LOQ 0.10 mg/kg)", "daily_serving_g": 2},
        "evaluate_evidence_readiness": {"label_text": "Serving size: 1 capsule\nCoenzyme Q10 100 mg"},
    }
    assert set(calls) == EXPECTED_TOOLS
    for name, arguments in calls.items():
        result = _run(server.call_tool(name, arguments))
        text = _blocks(result)[0].text
        payload = json.loads(text)
        if name == "evaluate_evidence_readiness":
            assert payload["evidence_level"].startswith("E")
            continue
        assert payload["status"] in ("PASS", "INFO", "INSUFFICIENT_DATA", "WARN", "CRITICAL", "INVALID"), name
        assert payload["verdict_class"] in ("PROVEN_ARITHMETIC_ANOMALY", "PROBABLE_ANOMALY", "INSUFFICIENT_DATA", "COMPLIANT_NO_ANOMALY_DETECTED"), name
        assert isinstance(payload["advisory_notes"], list), name
        assert payload["ap_codes"], name
        assert payload["calculations"], name
        assert list(payload)[:2] == ["status", "verdict_class"], name
        assert payload["evidence_basis"], name
        assert payload["limitations"], name
        assert payload["canonical_urls"], name
        assert all(url.startswith("https://actaprobata.org/specs/ap-m") for url in payload["canonical_urls"]), name


def test_call_tool_unknown_name_is_reported_not_raised():
    server = build_server()
    try:
        result = _run(server.call_tool("does_not_exist", {}))
    except Exception as error:  # the SDK may raise a tool error; both paths are acceptable
        assert "does_not_exist" in str(error) or "Unknown" in str(error)
    else:
        text = "".join(block.text for block in _blocks(result))
        assert "does_not_exist" in text or "unknown" in text.lower()


def test_list_resources_and_read_both():
    server = build_server()
    resources = _run(server.list_resources())
    uris = {str(resource.uri) for resource in resources}
    assert uris == {"actaprobata://taxonomy/ap-m", "actaprobata://standards/opencoa"}

    taxonomy = _run(server.read_resource("actaprobata://taxonomy/ap-m"))
    payload = json.loads(_resource_text(taxonomy))
    assert payload["count"] == 42
    assert payload["published"] == 42
    assert payload["scheduled"] == 0
    assert payload["specifications"][0]["id"] == "AP-M01"
    assert payload["specifications"][-1]["id"] == "AP-M42"
    assert all(entry["canonical_url"].startswith("https://actaprobata.org/specs/") for entry in payload["specifications"])

    opencoa = _run(server.read_resource("actaprobata://standards/opencoa"))
    text = _resource_text(opencoa)
    meta = json.loads(text)
    assert meta["doi"] == "10.5281/zenodo.25690121"
    assert meta["release_archived"] == "1.0.0"
    assert meta["validator_patch"] == "1.0.1"
    assert meta["next_minor"] == "1.1.0"


def test_cli_catalogue_lists_the_tools(capsys):
    from acta_probata_mcp.server import main

    exit_code = main(["--catalogue"])
    assert exit_code == 0
    output = json.loads(capsys.readouterr().out)
    assert set(output["tools"]) == EXPECTED_TOOLS
    assert output["resources"] == ["actaprobata://taxonomy/ap-m", "actaprobata://standards/opencoa"]
    assert len(output["specifications"]) == 42


def test_web_protocol_and_cli_parity_for_the_truncation_guard():
    """The MCP server (protocol) returns exactly what the pure Python function returns."""
    from acta_probata_mcp.tools import parse_and_audit_label_text

    label = "Ingredient 1: Magnesium bisglycinate 220 mg (providing 31.0 mg elemental magnesium)"
    direct = parse_and_audit_label_text(label)
    server = build_server()
    result = _run(server.call_tool("parse_and_audit_label_text", {"label_text": label}))
    payload = json.loads(_blocks(result)[0].text)
    assert payload == direct
    assert payload["verdict_class"] == "INSUFFICIENT_DATA"
    assert payload["missing_fields"] == ["serving_size_or_unit_count"]
    assert payload["authoritative_total_mg_per_capsule"] is None


def test_tool_descriptions_carry_the_entry_point_contract():
    server = build_server()
    tools = {tool.name: tool for tool in _run(server.list_tools())}
    ordered = list(_run(server.list_tools()))
    assert ordered[0].name == "evaluate_evidence_readiness"
    assert ordered[0].description.startswith("DEFAULT FIRST CALL for any supplement evaluation.")
    for tool in ordered[1:]:
        assert tool.description.startswith("[Single-check sub-tool"), tool.name
    parse = tools["parse_and_audit_label_text"]
    assert "Full label audit with the verbatim label text" in parse.description
    assert "Do NOT call check_capsule_capacity separately" in parse.description
    assert "NEVER override authoritative_total_mg_per_capsule with mental arithmetic" in parse.description
    capsule = tools["check_capsule_capacity"]
    assert "LOW-LEVEL CALCULATOR ONLY" in capsule.description
    assert "call parse_and_audit_label_text instead" in capsule.description
    assert "serving_size_capsules" in parse.inputSchema["properties"]

    from acta_probata_mcp.tools import check_capsule_capacity as capsule_fn
    from acta_probata_mcp.tools import parse_and_audit_label_text as parse_fn

    parse_doc = " ".join((parse_fn.__doc__ or "").split())
    capsule_doc = " ".join((capsule_fn.__doc__ or "").split())
    assert parse_doc.startswith(
        "PRIMARY ENTRY POINT for any supplement label text. Always call this FIRST with the verbatim label text "
        "(and serving_size_capsules if known). Handles capsule fill (AP-M02), mineral stoichiometry "
        "(AP-M03/AP-M08), proprietary blends (AP-M01), and standardization in one deterministic call. Do NOT call "
        "check_capsule_capacity separately when auditing a printed label, and NEVER override "
        "authoritative_total_mg_per_capsule with mental arithmetic."
    )
    assert capsule_doc.startswith(
        "LOW-LEVEL CALCULATOR ONLY when you already have a single verified numeric mass and NO multi-line label "
        "text. Do NOT use on full supplement labels (dry-herb equivalents and salt/elemental lines will be "
        "double-counted); call parse_and_audit_label_text instead."
    )
