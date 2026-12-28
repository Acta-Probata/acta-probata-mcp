"""Canonical core tables v2.0.0: integrity, arithmetic and byte parity with the site repository."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / "src" / "acta_probata_mcp" / "data" / "core"
SITE_CORE = Path(__file__).resolve().parents[2] / "actaprobata-site" / "src" / "data" / "core"


def _load(name):
    return json.loads((CORE / name).read_text(encoding="utf-8"))


def test_core_manifest_matches_the_files_on_disk():
    manifest = _load("sha256sums.json")
    assert manifest["core_version"] == "2.2.0"
    for name, expected in manifest["files"].items():
        payload = (CORE / name).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == expected["sha256"], name
        assert len(payload) == expected["bytes"], name
    listed = set(manifest["files"])
    present = {p.name for p in CORE.glob("*.json")} - {"sha256sums.json"}
    assert listed == present


def test_salts_table_carries_pubchem_identifiers_and_computed_shares():
    table = _load("mineral_salts_v2.json")
    assert table["core_version"] == "2.0.0"
    assert table["licence"] == "CC BY 4.0"
    assert len(table["salts"]) >= 60
    for salt in table["salts"]:
        if salt.get("provenance", "").startswith("legacy specification"):
            assert salt["source_url"].startswith("https://actaprobata.org/specs/"), salt["id"]
        else:
            assert salt["pubchem_cid"], salt["id"]
            assert salt["source_url"].startswith("https://pubchem.ncbi.nlm.nih.gov/compound/")
        assert salt["formula"] and salt["molar_mass_g_mol"] > 0
        assert len(salt["aliases"]) >= 2
        assert salt["theoretical_elemental_pct"] is not None


def test_twenty_five_parity_vectors_recompute_identically():
    weights = _load("atomic_weights_v2.json")["weights"]
    vectors = _load("parity_vectors_v2.json")["vectors"]
    assert len(vectors) == 25
    symbols = {"magnesium": "Mg", "calcium": "Ca", "zinc": "Zn", "iron": "Fe", "copper": "Cu",
               "manganese": "Mn", "selenium": "Se", "chromium": "Cr", "potassium": "K", "boron": "B", "iodine": "I"}
    for vector in vectors:
        computed = vector["element_atoms"] * weights[symbols[vector["element"]]] / vector["molar_mass_g_mol"] * 100
        assert abs(computed - vector["theoretical_elemental_pct"]) < 0.01, vector["id"]


def test_limits_table_marks_absent_ul_as_not_derived_and_keeps_the_source():
    table = _load("efsa_ul_and_national_limits_v2.json")
    assert table["core_version"] == "2.0.0"
    assert table["source_url"].startswith("https://multimedia.efsa.europa.eu/drvs/")
    assert len(table["nutrients"]) >= 30
    established = [n for n in table["nutrients"] if n["efsa_status"] == "ul_established"]
    assert len(established) >= 14
    for nutrient in table["nutrients"]:
        if nutrient["efsa_ul_adult"] is None:
            assert nutrient["efsa_status"] in ("ul_not_derived", "no_ul_established", "not_evaluated_by_efsa_drv_finder"), nutrient["id"]
        else:
            assert nutrient["efsa_status"] == "ul_established", nutrient["id"]
            assert nutrient["unit"] in ("mg", "ug"), nutrient["id"]


def test_rejected_health_claims_table_is_ingested_from_the_register():
    table = _load("eu_rejected_health_claims_v2.json")
    assert table["status"] == "ingested"
    assert table["total_entries"] == len(table["claims"]) > 2000
    assert table["source_sha256"]
    first = table["claims"][0]
    for key in ("claim_id", "nutrient_substance", "claim_text", "status", "source_url", "source_sha256", "fetched_at"):
        assert key in first
    assert all(claim["status"] == "non_authorised" for claim in table["claims"])


def test_annex_iii_is_parsed_from_the_consolidated_regulation():
    table = _load("eu_annex_iii_and_novel_food_v2.json")
    annex = table["annex_iii_consolidated"]
    assert annex["celex"] == "02006R1925-20251126"
    assert len(annex["part_a"]) >= 6 and len(annex["part_b"]) >= 3 and len(annex["part_c"]) >= 5
    joined = " ".join(row["substance_text"] for row in annex["part_b"]).lower()
    assert "monacolins" in joined and "egcg" not in joined or "green tea" in joined


def test_core_files_are_byte_identical_to_the_site_repository():
    if not SITE_CORE.exists():
        return
    for path in sorted(CORE.glob("*.json")):
        sibling = SITE_CORE / path.name
        assert sibling.exists(), path.name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == hashlib.sha256(sibling.read_bytes()).hexdigest(), path.name
