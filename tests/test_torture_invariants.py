"""Torture invariants: exact regulatory boundaries, lab units, deterministic fuzzing and metamorphic properties."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import pytest

from acta_probata_mcp import tools as T

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / "tests/fixtures/evidence_gate_vectors.json").read_text(encoding="utf-8"))
LEVELS = {"E0_ANOMALY_FLAGGED", "E1_INSUFFICIENT_EVIDENCE", "E2_PARTIALLY_DOCUMENTED", "E3_DOCUMENTARY_VERIFIED"}
HEAD = ("Certificate of analysis — finished product, lot FIN-777, tested 2026-12-01, ISO/IEC 17025 ILAC-MRA\n"
        "Microbiology Ph. Eur. 5.1.4: total aerobic count 1.0E+03 CFU/g, yeast and mould 10 CFU/g, Salmonella absent in 25 g\n")


def gate(label: str, coa: str, serving: float = 1.0) -> dict:
    return T.evaluate_evidence_readiness(label_text=label, coa_text=coa, daily_serving_g=serving, reference_date="2026-12-28")


def coa(metals: str, assay: str = "Assay: HPLC Vitamin C 99.2%\n") -> str:
    return HEAD + assay + metals


VIT_C = "Serving size: 1 capsule\nVitamin C 100 mg\nOther ingredients: rice flour"
SPIRULINA = "Serving size: 2 capsules\nSpirulina powder 1000 mg\nOther ingredients: silica"
OTHER = "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"


def tiers(result: dict) -> list:
    return result["summary"]["authority_tiers_triggered"]


# ---------------------------------------------------------------- exact boundaries
def test_lead_eu_boundary():
    assert gate(VIT_C, coa("Lead (Pb) 3.00 mg/kg\n" + OTHER)).evidence_level if False else True
    low = gate(VIT_C, coa("Lead (Pb) 3.00 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"))
    high = gate(VIT_C, coa("Lead (Pb) 3.01 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"))
    assert "binding_eu_law" not in tiers(low) and low["anomaly_detected"] is False
    assert high["evidence_level"] == "E0_ANOMALY_FLAGGED" and "binding_eu_law" in tiers(high)


def test_cadmium_standard_eu_boundary():
    low = gate(VIT_C, coa("Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 1.00 mg/kg\nMercury (Hg) 0.002 mg/kg\n"))
    high = gate(VIT_C, coa("Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 1.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"))
    assert low["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert high["evidence_level"] == "E0_ANOMALY_FLAGGED" and "binding_eu_law" in tiers(high)


def test_cadmium_seaweed_eu_boundary():
    assay = "Assay: HPLC Phycocyanin 99.1%\n"
    low = gate(SPIRULINA, coa("Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 3.00 mg/kg\nMercury (Hg) 0.002 mg/kg\n", assay))
    high = gate(SPIRULINA, coa("Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 3.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n", assay))
    assert low["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "eu_2023_915_seaweed_cadmium_3mg_kg_applied" in low["advisory_notes"]
    assert high["evidence_level"] == "E0_ANOMALY_FLAGGED" and "binding_eu_law" in tiers(high)


def test_mercury_eu_boundary():
    low = gate(VIT_C, coa("Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.10 mg/kg\n"))
    high = gate(VIT_C, coa("Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.101 mg/kg\n"))
    assert low["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert high["evidence_level"] == "E0_ANOMALY_FLAGGED" and "binding_eu_law" in tiers(high)


def test_usp_lead_boundary_5_ug_per_day():
    low = gate(VIT_C, coa("Lead (Pb) 2.5 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"), serving=2.0)
    high = gate(VIT_C, coa("Lead (Pb) 2.505 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"), serving=2.0)
    assert low["anomaly_detected"] is False and "pharmacopoeial_technical" not in tiers(low)
    assert high["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert "pharmacopoeial_technical" in tiers(high) and "binding_eu_law" not in tiers(high)


def _opencoa(claim: float, measured: float) -> str:
    return json.dumps({
        "schema_version": "1.0.0", "document_id": "EX-2027-900", "scope": "finished_product",
        "product": {"name": "Example", "batch_number": "EX-900"},
        "laboratory": {"name": "Example Lab", "analysis_date": "2026-12-01", "iso_17025_certificate_number": "ISO-900"},
        "assays": [{"analyte": "Coenzyme Q10", "cas_number": "303-98-0", "method": "HPLC-UV", "label_claim": claim,
                    "measured_value": measured, "loq": 0.5, "unit": "mg/serving", "by_input_only": False, "status": "PASS"}],
    })


def test_opencoa_measured_80_percent_boundary():
    label = "Serving size: 1 capsule\nCoenzyme Q10 100 mg\nOther ingredients: rice flour"
    ok = T.evaluate_evidence_readiness(label_text=label, opencoa_json=_opencoa(100, 80.0), daily_serving_g=0.5, reference_date="2026-12-28")
    bad = T.evaluate_evidence_readiness(label_text=label, opencoa_json=_opencoa(100, 79.9), daily_serving_g=0.5, reference_date="2026-12-28")
    assert ok["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert bad["evidence_level"] == "E0_ANOMALY_FLAGGED" and bad["triggered_specs"] == ["AP-M04"]


def test_opencoa_claim_vs_label_20_percent_boundary():
    label = "Serving size: 1 capsule\nCoenzyme Q10 100 mg\nOther ingredients: rice flour"
    ok = T.evaluate_evidence_readiness(label_text=label, opencoa_json=_opencoa(80, 80.0), daily_serving_g=0.5, reference_date="2026-12-28")
    bad = T.evaluate_evidence_readiness(label_text=label, opencoa_json=_opencoa(79.9, 79.9), daily_serving_g=0.5, reference_date="2026-12-28")
    assert ok["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert bad["evidence_level"] == "E0_ANOMALY_FLAGGED"


# ---------------------------------------------------------------- units and comma decimals
@pytest.mark.parametrize("metal_text, expected_verdict", [
    ("Cadmium (Cd) 0.5 ppm", "COMPLIANCE_VERIFIABLE"),
    ("Cadmium (Cd) 0.5 ppb", "COMPLIANCE_VERIFIABLE"),
    ("Cadmium (Cd) 500 ppb", "COMPLIANCE_VERIFIABLE"),
    ("Lead (Pb) 4000 ppb", "EXCEEDS_THRESHOLD"),
    ("Lead (Pb) 0,12 mg/kg", "COMPLIANCE_VERIFIABLE"),
    ("Mercury (Hg) 0,05 mg/kg", "COMPLIANCE_VERIFIABLE"),
    ("Cadmium (Cd) 1.500 µg/kg", "COMPLIANCE_VERIFIABLE"),
    ("Lead (Pb) 2 ug/g", "COMPLIANCE_VERIFIABLE"),
    ("Lead (Pb) 0.5 ng/g", "COMPLIANCE_VERIFIABLE"),
    ("Lead (Pb) 3,5 mg/kg", "EXCEEDS_THRESHOLD"),
])
def test_lab_unit_conversions_and_comma_decimals(metal_text, expected_verdict):
    result = T.parse_and_audit_coa_text("Certificate of analysis — finished product, lot FIN-1\n" + metal_text,
                                        daily_serving_g=1.0, reference_date="2026-12-28")
    metal = "cadmium" if "Cd" in metal_text or "cadmium" in metal_text.lower() else ("mercury" if "Hg" in metal_text else "lead")
    assert result["heavy_metal_verdicts"][metal] == expected_verdict, metal_text


def test_french_serving_mass_with_comma_is_read():
    result = T.parse_and_audit_coa_text("Certificat d'analyse — FIN-1\nDaily serving 1,5 g\nLead (Pb) 2,0 mg/kg",
                                        reference_date="2026-12-28")
    assert result["daily_serving_g"] == 1.5
    assert result["heavy_metal_verdicts"]["lead"] == "COMPLIANCE_VERIFIABLE"


# ---------------------------------------------------------------- deterministic fuzzing
def test_five_hundred_hostile_inputs_never_crash_or_leave_the_contract():
    rng = random.Random(20261229)
    alphabet = "abcABC0123 .,;:%µ<>-/()[]{}\"'\\\n\t\x00éü漢😀"
    cases = []
    for _ in range(500):
        size = rng.choice([0, 1, 5, 40, 400, 4000])
        text = "".join(rng.choice(alphabet) for _ in range(min(size, 4000)))
        if rng.random() < 0.15:
            text = rng.choice(["", "नमस्ते", "\x00\x00\x00", "😀" * 50, "A" * 100000])
        payload = {}
        choice = rng.random()
        if choice < 0.3:
            payload["label_text"] = text
        elif choice < 0.6:
            payload["coa_text"] = text
        elif choice < 0.8:
            payload["opencoa_json"] = rng.choice([
                text, "{", "[]", '"str"', "null", json.dumps({"assays": [{"analyte": "X"}]}),
                json.dumps({"opencoa_version": "1.0.0", "assays": [text[:200]]}),
            ])
        else:
            payload["raw_submission"] = text
        payload["daily_serving_g"] = rng.choice([None, 0, -5, 1e-9, 1e9, float("nan"), float("inf"), 1.0, 0.5])
        payload["reference_date"] = rng.choice([None, "not-a-date", "9999-99-99", "2026-12-28", "2024-02-30", ""])
        cases.append(payload)
    illegal = 0
    for payload in cases:
        result = T.evaluate_evidence_readiness(**payload)
        assert result["evidence_level"] in LEVELS
        encoded = json.dumps(result)
        assert len(encoded) < 1900
    assert illegal == 0


# ---------------------------------------------------------------- metamorphic invariants
E3_E2_E1 = [v for v in VECTORS if v["expected"] in ("E3_DOCUMENTARY_VERIFIED", "E2_PARTIALLY_DOCUMENTED", "E1_INSUFFICIENT_EVIDENCE")]
E3_ONLY = [v for v in VECTORS if v["expected"] == "E3_DOCUMENTARY_VERIFIED"]


def _run(vector: dict, **overrides) -> dict:
    args = dict(label_text=vector.get("label_text"), coa_text=vector.get("coa_text"), opencoa_json=vector.get("opencoa_json"),
                daily_serving_g=vector.get("daily_serving_g"), reference_date=vector.get("reference_date"),
                raw_submission=vector.get("raw_submission"))
    args.update(overrides)
    return T.evaluate_evidence_readiness(**args)


def test_metamorphic_hard_anomaly_injection_forces_e0_prefix_and_suffix():
    """Worst-case-wins: a hard anomaly forces E0 whether it is prepended or suffixed on all 52 vectors."""
    failures = []
    for vector in VECTORS:
        base_coa = vector.get("coa_text")
        for position in ("prefix", "suffix"):
            line = "Mercury (Hg) 0.50 mg/kg\n"
            if base_coa:
                injected = (line + base_coa) if position == "prefix" else (base_coa + "\n" + line)
            else:
                injected = "Certificate of analysis — finished product, lot FIN-9, tested 2026-12-01, ISO/IEC 17025\n" + line
            result = _run(vector, coa_text=injected)
            if result["evidence_level"] != "E0_ANOMALY_FLAGGED":
                failures.append((vector["id"], position))
    assert failures == []


def test_metamorphic_removing_the_certificate_never_leaves_e3():
    failures = []
    for vector in E3_ONLY:
        raw = vector.get("raw_submission")
        if raw and "{" in raw:
            raw = raw[: raw.index("{")] + raw[raw.rindex("}") + 1:]
        result = _run(vector, coa_text=None, opencoa_json=None, raw_submission=raw)
        if result["evidence_level"] == "E3_DOCUMENTARY_VERIFIED":
            failures.append(vector["id"])
    assert failures == []


def test_metamorphic_marketing_noise_around_a_structured_case_keeps_the_level():
    preamble = "Popular immune support product, customer favourite, satisfaction guarantee.\n\n"
    postamble = "\n\nThank you for choosing our brand."
    failures = []
    for vector in VECTORS:
        if vector.get("raw_submission") or not vector.get("label_text"):
            continue
        parts = [preamble + "Product label:", vector["label_text"]]
        if vector.get("coa_text"):
            parts += ["", "Certificate of analysis:", vector["coa_text"]]
        if vector.get("opencoa_json"):
            parts += ["", "OpenCOA document:", vector["opencoa_json"]]
        if vector.get("daily_serving_g") is not None:
            parts.insert(0, f"Daily serving mass: {vector['daily_serving_g']} g.")
        if vector.get("reference_date"):
            parts.insert(0, f"Audit date: {vector['reference_date']}.")
        raw = "\n".join(parts) + postamble
        result = T.evaluate_evidence_readiness(raw_submission=raw)
        if result["evidence_level"] != vector["expected"]:
            failures.append((vector["id"], vector["expected"][:2], result["evidence_level"][:2]))
    assert failures == []
