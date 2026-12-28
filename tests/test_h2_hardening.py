"""H2 hardening: 50 dirty vectors Python/JS parity, ReDoS bound, payload budget, COA rules.

The vectors are read from the H2-DEV split only; the sealed split is never opened here.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from acta_probata_mcp import core
from acta_probata_mcp import tools as T

BENCH = Path(__file__).resolve().parents[2] / "nutra-forensics-bench"
SITE = Path(__file__).resolve().parents[2] / "actaprobata-site"
DEV = BENCH / "datasets" / "h2_realworld" / "h2_dev.jsonl"
NODE = shutil.which("node")

ADVERSARIAL = [
    "Magnesium bisglycinate " + "1" * 20000,
    "(" * 10000 + "mg" + ")" * 10000,
    ("Vitamin " * 2500).strip(),
    "500 mg " + "-" * 20000,
    "9" * 20000 + " mg",
]

NODE_PARITY = r"""
import { readFileSync } from 'node:fs';
const { analyzeLabel } = await import(process.env.SCAN_ENGINE);
const { analyzeCoa } = await import(process.env.COA_ENGINE);
const payload = JSON.parse(readFileSync(0, 'utf8'));
const out = { labels: {}, coa: {}, redos: [], redos_coa: [] };
for (const row of payload.labels) {
  const r = analyzeLabel(row.text);
  const engines = {};
  for (const e of r.engines ?? []) engines[e.id] = e.status;
  out.labels[row.id] = {
    fill: engines.fill ?? null,
    stoich: engines.stoichiometry ?? null,
    blend: engines.blend === 'INFO' || engines.blend === 'WARN',
    mg_per_capsule: r.meta?.mgPerCapsule ?? null,
    format: r.meta?.format ?? null,
    payload: Buffer.byteLength(JSON.stringify(r)),
  };
}
for (const row of payload.coa) {
  const r = analyzeCoa({ text: row.text, pageCount: 1, sizeBytes: row.text.length, sha256: 'x', now: '2026-12-28' });
  out.coa[row.id] = {
    verdict_class: r.verdictClass ?? null,
    heavy_metal_verdicts: r.heavyMetalVerdicts ?? null,
    loq_verifiable: r.loqVerifiable ?? null,
  };
}
for (const text of payload.redos) {
  let t = process.hrtime.bigint();
  try { analyzeLabel(text); } catch (e) {}
  out.redos.push(Number(process.hrtime.bigint() - t) / 1e6);
  t = process.hrtime.bigint();
  try { analyzeCoa({ text, pageCount: 1, sizeBytes: text.length, sha256: 'x', now: '2026-12-28' }); } catch (e) {}
  out.redos_coa.push(Number(process.hrtime.bigint() - t) / 1e6);
}
process.stdout.write(JSON.stringify(out));
"""


def _dev_rows() -> list[dict]:
    return [json.loads(line) for line in DEV.read_text(encoding="utf-8").splitlines() if line.strip()]


def _vectors() -> list[dict]:
    """50 dirty vectors: all 12 COA (S4) + 30 S1 + 8 S2, deterministic order."""
    rows = _dev_rows()
    s4 = sorted((r for r in rows if r["stratum"].startswith("S4")), key=lambda r: r["id"])
    s1 = sorted((r for r in rows if r["stratum"].startswith("S1")), key=lambda r: r["id"])[:30]
    s2 = sorted((r for r in rows if r["stratum"].startswith("S2")), key=lambda r: r["id"])[:8]
    return s4 + s1 + s2


def _node_run(labels: list[dict], coa: list[dict], redos: list[str]) -> dict:
    if NODE is None:
        pytest.skip("node is not installed")
    payload = {
        "labels": [{"id": r["id"], "text": r["label_text"]} for r in labels],
        "coa": [{"id": r["id"], "text": r["label_text"]} for r in coa],
        "redos": redos,
    }
    env = {
        "SCAN_ENGINE": str(SITE / "src" / "lib" / "scan-engine.mjs"),
        "COA_ENGINE": str(SITE / "src" / "lib" / "coa-check.mjs"),
        "PATH": "/usr/local/bin:/usr/bin:/bin",
    }
    proc = subprocess.run(["node", "--input-type=module", "-e", NODE_PARITY], input=json.dumps(payload),
                          capture_output=True, text=True, env=env, timeout=600)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)


def test_fifty_dirty_vectors_are_identical_in_python_and_js():
    vectors = _vectors()
    assert len(vectors) == 50
    labels = [r for r in vectors if not r["stratum"].startswith("S4")]
    coa = [r for r in vectors if r["stratum"].startswith("S4")]
    js = _node_run(labels, coa, [])
    for row in labels:
        result = T.parse_and_audit_label_text(row["label_text"])
        calc = result.get("calculations", {})
        mine = {
            "fill": (calc.get("capsule_fill") or {}).get("status"),
            "stoich": (calc.get("stoichiometry") or [{}])[0].get("status") if calc.get("stoichiometry") else None,
            "blend": bool(calc.get("proprietary_blend")),
            "mg_per_capsule": result.get("authoritative_total_mg_per_capsule"),
        }
        theirs = js["labels"][row["id"]]
        assert mine["fill"] == (theirs["fill"] if theirs["fill"] not in ("MISSING", None) else None), row["id"]
        assert mine["stoich"] == (theirs["stoich"] if theirs["stoich"] not in ("MISSING", None) else None), row["id"]
        assert mine["blend"] == bool(theirs["blend"]), row["id"]
        if mine["mg_per_capsule"] is not None and theirs["mg_per_capsule"] is not None and mine["mg_per_capsule"] > 0:
            assert abs(mine["mg_per_capsule"] - theirs["mg_per_capsule"]) / mine["mg_per_capsule"] <= 0.01, row["id"]
    for row in coa:
        result = T.parse_and_audit_coa_text(row["label_text"])
        theirs = js["coa"][row["id"]]
        assert result["verdict_class"] == theirs["verdict_class"], row["id"]
        assert result["heavy_metal_verdicts"] == theirs["heavy_metal_verdicts"], row["id"]
        assert result["loq_verifiable"] == theirs["loq_verifiable"], row["id"]


def test_coa_generalisation_classes_cover_multilingual_and_full_names():
    moah_text = "Certificate of analysis\nMineral oil aromatic hydrocarbons C10-C50: 15,0 mg/kg"
    moah_full = T.parse_and_audit_coa_text(moah_text, reference_date="2027-01-01")
    assert moah_full["verdict_class"] == "PROVEN_ARITHMETIC_ANOMALY"
    moah_before = T.parse_and_audit_coa_text(moah_text, reference_date="2026-12-28")
    assert moah_before["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED"
    assert "moah_limit_not_yet_applicable" in [c["rule"] for c in moah_before["calculations"]["checks"]]
    assert moah_before["verdict_class"] != moah_full["verdict_class"]
    mosh_only = T.parse_and_audit_coa_text("Certificate of analysis\nMOSH C10-C50 30 mg/kg")
    assert mosh_only["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED"
    for label, metal in (
        ("Mercure (Hg) 0,05 mg/kg", "mercury"), ("Quecksilber (Hg) 0,02 mg/kg", "mercury"),
        ("Plomb (Pb) 0,10 mg/kg", "lead"), ("Blei (Pb) 0,10 mg/kg", "lead"),
    ):
        res = T.parse_and_audit_coa_text(f"Certificate of analysis\n{label}")
        assert res["heavy_metal_verdicts"][metal] == "COMPLIANCE_VERIFIABLE", label
    mercuric = T.parse_and_audit_coa_text("Certificate of analysis\nMercure (Hg) 0,50 mg/kg")
    assert mercuric["heavy_metal_verdicts"]["mercury"] == "EXCEEDS_THRESHOLD"
    for raw in ("matière première", "Rohstoff", "bulk ingredient", "API certificate"):
        res = T.parse_and_audit_coa_text(f"Certificate of analysis — {raw}\nLead (Pb) 0,02 mg/kg")
        assert res["verdict_class"] == "INSUFFICIENT_DATA", raw
    comma = T.parse_and_audit_coa_text("Certificate of analysis\nCadmium (Cd) < 0,5 mg/kg, daily serving 2 g")
    assert comma["heavy_metal_verdicts"]["cadmium"] == "UNVERIFIABLE_LOQ_TOO_HIGH"


def test_serving_vocabulary_covers_real_units():
    for text in (
        "Serving size: 1 lozenge\nZinc 5 mg", "Serving size: 1 chew\nZinc 5 mg",
        "Serving size: 1 stick pack\nZinc 5 mg", "Serving size: 1 fl oz\nZinc 5 mg",
        "Serving size: 1 Lutschtablette\nZinc 5 mg", "Serving size: 2 Teelöffel\nZinc 5 mg",
        "Serving size: 500 mg\nMulberry extract 500 mg",
    ):
        res = T.parse_and_audit_label_text(text)
        assert res["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED", text


def test_regulatory_clock_is_dynamic_and_never_frozen():
    import datetime as _dt

    assert not hasattr(T, "_EU_REFERENCE_DATE")
    assert T._eu_reference_date() == _dt.date.today().isoformat()
    assert T._eu_reference_date("2027-01-04") == "2027-01-04"
    assert T._moah_limit_for("2026-12-31", {"2027-01-01": 10.0, "2030-01-01": 5.0}) is None
    assert T._moah_limit_for("2027-01-01", {"2027-01-01": 10.0, "2030-01-01": 5.0}) == 10.0
    assert T._moah_limit_for("2030-01-01", {"2027-01-01": 10.0, "2030-01-01": 5.0}) == 5.0


def test_beta_nmn_milestone_on_four_january_2027():
    label = "Serving size: 1 capsule\nBeta-nicotinamide mononucleotide 250 mg"
    before = T.parse_and_audit_label_text(label, reference_date="2026-12-28")
    after = T.parse_and_audit_label_text(label, reference_date="2027-01-04")
    codes_before = [flag["code"] for flag in before["calculations"].get("eu_regulatory_flags", [])]
    codes_after = [flag["code"] for flag in after["calculations"].get("eu_regulatory_flags", [])]
    assert "authorized_novel_food_not_yet_applicable" in codes_before
    assert "authorized_novel_food_within_ceiling" in codes_after
    assert "authorized_novel_food_not_yet_applicable" not in codes_after
    assert before["verdict_class"] != after["verdict_class"]


def test_monacolin_transitional_period_closes_on_29_december_2027():
    during = T.check_eu_regulatory_status("monacolins from red yeast rice", 5, reference_date="2027-01-01")
    after = T.check_eu_regulatory_status("monacolins from red yeast rice", 5, reference_date="2027-12-30")
    assert during["calculations"]["transitional_stock_expired"] is False
    assert after["calculations"]["transitional_stock_expired"] is True
    assert during["calculations"]["transitional_stock_until"] == "2027-12-29"


def test_serving_size_adjectives_are_tolerated():
    for text, count in (
        ("Serving Size: 1 White Caplets\nZinc 5 mg", 1),
        ("Serving Size: 2 Enteric-Coated Tablets\nZinc 10 mg", 2),
        ("Serving Size: 1 Film Coated Caplet\nZinc 5 mg", 1),
        ("Serving Size: 1 Gastro-Résistante Gélule\nZinc 5 mg", 1),
        ("Serving Size: 1 Magensaftresistente Tablette\nZinc 5 mg", 1),
    ):
        res = T.parse_and_audit_label_text(text)
        assert res["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED", text
        assert res["calculations"]["capsules_per_serving"] == count, text


def test_redos_is_bounded_on_twenty_kilobyte_adversarial_strings():
    # warm up the lazy shared-rules load so the timed pass measures regex behaviour only
    T.parse_and_audit_label_text("Serving size: 1 capsule\nZinc 5 mg")
    T.parse_and_audit_coa_text("Certificate of analysis\nLead (Pb) 0.10 mg/kg")
    for text in ADVERSARIAL:
        started = time.perf_counter()
        T.parse_and_audit_label_text(text)
        assert (time.perf_counter() - started) * 1000 < 50
        started = time.perf_counter()
        T.parse_and_audit_coa_text(text)
        assert (time.perf_counter() - started) * 1000 < 50
    js = _node_run([], [], ADVERSARIAL)
    assert max(js["redos"] + js["redos_coa"]) < 50


def test_payload_stays_under_two_thousand_chars_on_the_whole_dev_split():
    rows = _dev_rows()
    payloads = []
    for row in rows:
        if row["stratum"].startswith("S4"):
            payloads.append(len(json.dumps(T.parse_and_audit_coa_text(row["label_text"]), ensure_ascii=False)))
        else:
            payloads.append(len(json.dumps(T.parse_and_audit_label_text(row["label_text"]), ensure_ascii=False)))
    for query in ("isomaltulose", "beta-glucan", "zzzunknown"):
        payloads.append(len(json.dumps(T.check_eu_health_claim(query), ensure_ascii=False)))
    assert max(payloads) < 2000
    assert len(payloads) == len(rows) + 3


def test_by_input_has_three_strict_levels():
    contaminant = T.parse_and_audit_coa_text("Certificate of analysis\nBy Input: heavy metals lead 0.02 mg/kg")
    assert contaminant["verdict_class"] == "PROVEN_ARITHMETIC_ANOMALY"
    assert any(c["rule"] == "by_input_on_contaminant" and c["status"] == "CRITICAL" for c in contaminant["calculations"]["checks"])

    small = T.parse_and_audit_coa_text("Certificate of analysis\nBy Input: NMN 99 %")
    assert small["verdict_class"] == "PROBABLE_ANOMALY"
    assert any(c["rule"] == "by_input_on_assayable_molecule" and c["status"] == "WARN" for c in small["calculations"]["checks"])

    botanical = T.parse_and_audit_coa_text("Certificate of analysis\nBy Input: ashwagandha dry root extract 98 %")
    assert botanical["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED"
    assert not any(c["status"] == "CRITICAL" for c in botanical["calculations"]["checks"])


def test_moah_maximum_level_is_ten_mg_kg_and_a_misstated_limit_is_proven():
    honest = T.parse_and_audit_coa_text("Certificate of analysis\nMOAH: 0.8 mg/kg (limit 10.0 mg/kg)", reference_date="2027-01-01")
    assert honest["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED"
    misstated = T.parse_and_audit_coa_text(
        "Certificate of analysis\nMOAH: 0.8 mg/kg (EU) 2026/2695 limit 0.5 mg/kg for food supplement",
        reference_date="2027-01-01",
    )
    assert misstated["verdict_class"] == "PROVEN_ARITHMETIC_ANOMALY"
    assert any(c["rule"] == "moah_limit_misstated" for c in misstated["calculations"]["checks"])
    above = T.parse_and_audit_coa_text("Certificate of analysis\nMOAH 12.0 mg/kg", reference_date="2027-01-01")
    assert above["verdict_class"] == "PROVEN_ARITHMETIC_ANOMALY"


def test_heavy_metal_verdicts_strict_three_values():
    clean = T.parse_and_audit_coa_text("Certificate of analysis\nLead (Pb) 0.12 mg/kg (LOQ 0.10 mg/kg)")
    assert clean["heavy_metal_verdicts"]["lead"] == "COMPLIANCE_VERIFIABLE"
    unverifiable = T.parse_and_audit_coa_text(
        "Certificate of analysis\nCadmium (Cd) <0.20 mg/kg, LOQ 0.20 mg/kg, daily serving 5 g"
    )
    assert unverifiable["heavy_metal_verdicts"]["cadmium"] == "UNVERIFIABLE_LOQ_TOO_HIGH"
    assert unverifiable["loq_verifiable"] is False
    assert unverifiable["verdict_class"] == "INSUFFICIENT_DATA"
    exceeded = T.parse_and_audit_coa_text(
        "Certificate of analysis\nLead (Pb) 0.90 mg/kg, daily serving 2 g\nProp 65 MADL lead 0.5 ug/day"
    )
    # California Prop 65 MADL is a warning threshold: above it is not a proven anomaly by itself
    assert exceeded["heavy_metal_verdicts"]["lead"] == "COMPLIANCE_VERIFIABLE"
    assert exceeded["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED"
    assert any(c["rule"] == "prop65_madl_exceeded" and c["status"] == "INFO" for c in exceeded["calculations"]["checks"])


def test_moah_and_eur_atomic_weight_rules_are_shared_from_the_core():
    rules = core.parser_rules()["coa_markers"]
    assert rules["mass_equivalents"]["mg/kg"] == "ppm"
    assert rules["mass_equivalents"]["µg/kg"] == "ppb"
    assert "BRL" in rules["censored"]
    assert rules["microbiology"]["scientific"] == ["1.0E+03", "10^3"]


def test_retinol_conversion_refuses_the_beta_carotene_form():
    conversions = core.parser_rules()["conversions"]["vitamin_a_iu_to_ug_retinol"]
    assert "beta-carotene" in conversions["forbidden_forms"]
    assert conversions["absent_form_status"] == "source_form_ambiguous"
    assert T._to_canonical(1000, "iu", "vitamin_a") == (300.0, "ug RE")


def test_product_code_ten_is_not_swallowed_as_a_thousands_separator():
    result = T.parse_and_audit_label_text("Pro Kapsel: Coenzym Q10 100 mg\nServing size: 1 capsule")
    assert result["authoritative_total_mg_per_capsule"] == 100.0


def test_health_claim_register_is_lazy_loaded():
    code = (
        "import json\n"
        "from acta_probata_mcp import core, tools\n"
        "before = core._read.cache_info().misses\n"
        "tools.check_eu_health_claim('isomaltulose')\n"
        "after = core._read.cache_info().misses\n"
        "print(json.dumps([before, after]))\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr[-300:]
    before, after = json.loads(proc.stdout)
    # the register is read lazily on first use; parser_rules (claim detectors) may be cached alongside it
    assert 1 <= after - before <= 2


def test_beta_nmn_date_guard_uses_an_explicit_reference_date():
    result = T.parse_and_audit_label_text("Serving Size: 1 Capsule\nBeta-NMN 300 mg", reference_date="2026-12-28")
    flags = result["calculations"].get("eu_regulatory_flags") or []
    assert any(flag["code"] == "authorized_novel_food_not_yet_applicable" for flag in flags)
    assert result["verdict_class"] == "PROBABLE_ANOMALY"
    data = json.loads((Path(core.__file__).with_name("data") / "core" / "eu_annex_iii_and_novel_food_v2.json").read_text(encoding="utf-8"))
    entry = next(e for e in data["novel_food_entries_v2"] if e["id"] == "beta_nmn")
    assert entry["effective"] == "2027-01-04"
    assert T._eu_reference_date("2026-12-28") < entry["effective"]
