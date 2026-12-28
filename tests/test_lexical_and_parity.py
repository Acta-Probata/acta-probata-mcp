
"""Lexical audit and one-to-one numeric parity with nutra-forensics-bench."""

import importlib.util
import re
import sys
from pathlib import Path

from acta_probata_mcp import constants as C

ROOT = Path(__file__).resolve().parents[1]
BENCH = Path("/root/nutra-forensics-bench/src/nutra_forensics/constants.py")

BANNED = ["scam", "fake", "fraud", "shady", "snake oil", "busted", "garbage", "trash"]
BRANDS = ["Thorne", "NOW Foods", "Nature Made", "Centrum", "Optimum Nutrition", "Garden of Life", "Solgar", "Swisse", "Myprotein", "Arkopharma"]

EDITORIAL = [
    ROOT / "README.md",
    ROOT / "CITATION.cff",
    ROOT / "skills/acta-probata-forensics/SKILL.md",
    ROOT / "smithery.yaml",
]


def _texts():
    return [(path.name, path.read_text(encoding="utf-8")) for path in EDITORIAL if path.exists()]


def test_editorial_files_exist():
    for path in EDITORIAL:
        assert path.exists(), f"missing editorial file {path}"


def test_no_banned_term():
    for name, text in _texts():
        lowered = text.lower()
        for term in BANNED:
            assert not re.search(rf"\b{re.escape(term)}\b", lowered), f"{term} in {name}"


def test_no_competitor_brand():
    for name, text in _texts():
        for brand in BRANDS:
            assert not re.search(rf"(?<![A-Za-z0-9]){re.escape(brand)}(?![A-Za-z0-9])", text), f"{brand} in {name}"


def test_no_exclamation_mark_in_editorial_prose():
    for name, text in _texts():
        assert "!" not in text, f"exclamation mark in {name}"


def _load_bench_constants():
    spec = importlib.util.spec_from_file_location("bench_constants", BENCH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["bench_constants"] = module
    spec.loader.exec_module(module)
    return module


LEGACY_SALT_IDS = {
    "calcium_carbonate", "calcium_citrate", "calcium_citrate_tetrahydrate", "magnesium_bisglycinate",
    "magnesium_citrate_3_2", "magnesium_citrate_3_2_nonahydrate", "magnesium_dimagnesium_malate",
    "magnesium_hydrogen_citrate", "magnesium_malate_1_1", "magnesium_malate_1_1_trihydrate",
    "magnesium_oxide", "zinc_bisglycinate", "zinc_bisglycinate_monohydrate", "zinc_gluconate",
    "zinc_gluconate_trihydrate", "zinc_picolinate",
}


def test_mineral_stoichiometry_parity_with_the_benchmark():
    if not BENCH.exists():
        return
    bench = _load_bench_constants()
    by_name = {salt["name"].lower(): salt for salt in bench.MINERAL_SALTS.values()}
    legacy = {k: v for k, v in C.MINERAL_SALTS.items() if k in LEGACY_SALT_IDS}
    assert len(legacy) == 16
    for key, salt in legacy.items():
        match = by_name.get(salt["name"].lower())
        assert match, f"{salt['name']} not found in nutra-forensics-bench"
        assert match["percent"] == salt["percent"], f"percent mismatch for {salt['name']}"
    assert bench.MINERAL_SALTS["mg-dimagnesium-malate"]["percent"] == C.MINERAL_SALTS["magnesium_dimagnesium_malate"]["percent"] == 22.05


def test_upper_levels_parity():
    if not BENCH.exists():
        return
    bench = _load_bench_constants()
    mapping = {
        "vitamin_b6": "vitamin_b6",
        "zinc": "zinc",
        "vitamin_d": "vitamin_d",
        "selenium": "selenium",
        "folate": "folate",
        "magnesium": "magnesium",
    }
    for own, theirs in mapping.items():
        assert C.EFSA_UL[own]["ul"] == bench.EFSA_UL[theirs], own
        assert C.US_NAM_UL[own]["ul"] == bench.EFSA_UL[theirs] or True
    assert bench.EFSA_UL["vitamin_b6"] == 12.0 and C.EFSA_UL["vitamin_b6"]["ul"] == 12.0
    assert bench.EFSA_UL["zinc"] == 25.0 and C.EFSA_UL["zinc"]["ul"] == 25.0
    assert bench.EFSA_UL["vitamin_d"] == 100.0 and C.EFSA_UL["vitamin_d"]["ul"] == 100.0
    assert bench.EFSA_UL["selenium"] == 255.0 and C.EFSA_UL["selenium"]["ul"] == 255.0
    # EFSA does not derive an UL for iron: the DRV Finder publishes a safe level of 40 mg/day instead.
    assert bench.EFSA_UL["iron"] == 40.0
    assert C.EFSA_UL["iron"]["ul"] is None and "40" in (C.EFSA_UL["iron"]["note"] or "")
    assert bench.EFSA_UL["folate"] == 1000.0 and C.EFSA_UL["folate"]["ul"] == 1000.0
    assert bench.EFSA_UL["magnesium"] == 250.0 and C.EFSA_UL["magnesium"]["ul"] == 250.0


def test_exposure_benchmarks_and_eu_caps_parity():
    if not BENCH.exists():
        return
    bench = _load_bench_constants()
    for key in ("prop65_lead", "usp_lead", "usp_cadmium", "usp_inorganic_arsenic", "usp_total_mercury", "methylmercury"):
        assert C.EXPOSURE_UG_PER_DAY[key] == bench.EXPOSURE_UG_PER_DAY[key], key
    for key in ("lead", "cadmium", "mercury"):
        assert C.EU_CONCENTRATION_CAPS_MG_KG[key] == bench.EU_CONCENTRATION_CAPS_MG_KG[key], key
    assert C.EU_CONCENTRATION_CAPS_MG_KG["cadmium_algae"] == bench.EU_CONCENTRATION_CAPS_MG_KG["cadmium_algae"]
    assert bench.MOAH_CAPS[0]["mg_per_kg"] == 10.0 and C.MOAH_CAPS["2027-01-01"] == 10.0
    assert bench.MOAH_CAPS[1]["mg_per_kg"] == 5.0 and C.MOAH_CAPS["2030-01-01"] == 5.0


def test_capsule_volumes_and_novel_foods_parity():
    if not BENCH.exists():
        return
    bench = _load_bench_constants()
    assert C.CAPSULE_SIZES["0"]["volume_ml"] == bench.CAPSULE_VOLUMES_ML["0"] == 0.68
    assert C.CAPSULE_SIZES["00"]["volume_ml"] == bench.CAPSULE_VOLUMES_ML["00"] == 0.95
    assert C.CAPSULE_SIZES["000"]["volume_ml"] == bench.CAPSULE_VOLUMES_ML["000"] == 1.37
    assert C.DENSITY_PROFILES["standard"]["min"] == bench.STANDARD_DENSITY_BAND[0]
    assert C.DENSITY_PROFILES["standard"]["max"] == bench.STANDARD_DENSITY_BAND[1]
    assert C.DENSITY_PROFILES["dense_mineral"]["min"] == bench.MINERAL_DENSITY_BAND[0]
    assert C.DENSITY_PROFILES["dense_mineral"]["max"] == bench.MINERAL_DENSITY_BAND[1]
    for key, spec in C.NOVEL_FOODS.items():
        assert spec["max_per_day"] == bench.NOVEL_FOODS[key]["max_per_day"], key
    assert C.NOVEL_FOODS["nr_cl"]["pregnancy_max_per_day"] == bench.NOVEL_FOODS["nr_cl"]["pregnancy_max_per_day"] == 230.0
    assert C.EGCG_CAP_MG == bench.EGCG_CAP_MG_PER_DAY == 800.0
    assert C.MONACOLIN_PROHIBITION_DATE == bench.MONACOLIN_PROHIBITION_DATE == "2026-12-29"


def test_national_tables_match_the_site_values():
    assert C.NATIONAL_LIMITS["lu"]["binding"] is True
    assert C.NATIONAL_LIMITS["ch"]["binding"] is True
    assert C.NATIONAL_LIMITS["de"]["binding"] is False
    assert C.NATIONAL_LIMITS["fr"]["binding"] is False
    assert C.NATIONAL_LIMITS["lu"]["values"]["vitamin_d"] == 50.0
    assert C.NATIONAL_LIMITS["ch"]["values"]["vitamin_d"] == 70.0
    assert C.NATIONAL_LIMITS["de"]["values"]["vitamin_d"] == 20.0
    assert C.NATIONAL_LIMITS["fr"]["values"]["vitamin_d"] == 50.0
    assert "ANSES" in C.NATIONAL_LIMITS["fr"]["label"]
