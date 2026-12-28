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
    assert manifest["core_version"] == "2.0.0"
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


def test_limits_table_marks_absent_ul_as_no_ul_established():
    table = _load("efsa_ul_and_national_limits_v2.json")
    assert table["core_version"] == "2.0.0"
    for nutrient in table["nutrients"]:
        if nutrient["efsa_ul_adult"] is None:
            assert nutrient["efsa_status"] == "no_ul_established", nutrient["id"]
        else:
            assert nutrient["efsa_status"] == "ul_established"


def test_core_files_are_byte_identical_to_the_site_repository():
    if not SITE_CORE.exists():
        return
    for path in sorted(CORE.glob("*.json")):
        sibling = SITE_CORE / path.name
        assert sibling.exists(), path.name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == hashlib.sha256(sibling.read_bytes()).hexdigest(), path.name
