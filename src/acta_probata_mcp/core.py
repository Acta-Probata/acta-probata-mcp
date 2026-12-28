"""Core loader v2.0.0: every engine table is read from data/core/*.json, nothing is duplicated.

The 16 ids of the historical v1.2 table are kept as legacy_id and resolve to the same core ids, so
existing callers and tests keep working while the tables grow.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parent / "data" / "core"
CORE_VERSION = "2.0.0"


@lru_cache(maxsize=None)
def _read(name: str) -> dict:
    return json.loads((CORE_DIR / name).read_text(encoding="utf-8"))


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def mineral_salts() -> dict:
    table = _read("mineral_salts_v2.json")
    out: dict[str, dict] = {}
    for salt in table["salts"]:
        out[salt.get("legacy_id") or salt["id"]] = {
            "name": salt.get("display_name") or salt.get("canonical_name"),
            "formula": salt["formula"],
            "mw": salt["molar_mass_g_mol"],
            "element": salt["element"],
            "percent": salt["theoretical_elemental_pct"],
            "hydration": salt["hydration_state"],
        }
    return out


def salt_aliases() -> dict:
    """Normalised alias -> key in mineral_salts() (legacy id when one exists)."""
    table = _read("mineral_salts_v2.json")
    out: dict[str, str] = {}
    for salt in table["salts"]:
        key = salt.get("legacy_id") or salt["id"]
        for name in [salt["id"], key, salt["query_name"], salt["id"].replace("_", " "), *salt.get("aliases", [])]:
            out.setdefault(normalise(name), key)
    return out


def ambiguous_aliases() -> dict:
    """Generic alias -> commercial forms that share it (ids as used by mineral_salts())."""
    table = _read("mineral_salts_v2.json")
    by_id = {salt["id"]: salt.get("legacy_id") or salt["id"] for salt in table["salts"]}
    out: dict[str, list[str]] = {}
    for salt in table["salts"]:
        for alias in salt.get("ambiguous_generic_aliases", []) or []:
            out.setdefault(normalise(alias), [])
            key = by_id[salt["id"]]
            if key not in out[normalise(alias)]:
                out[normalise(alias)].append(key)
    return out


def _limit_rows() -> dict:
    return {row["id"]: row for row in _read("efsa_ul_and_national_limits_v2.json")["nutrients"]}


def efsa_ul() -> dict:
    out = {}
    for key, row in _limit_rows().items():
        out[key] = {"label": row["label"], "ul": row["efsa_ul_adult"], "unit": row["unit"],
                    "status": row["efsa_status"], "note": row.get("efsa_note")}
    return out


def us_nam_ul() -> dict:
    out = {}
    for key, row in _limit_rows().items():
        if row.get("us_nam_ul_adult") is not None:
            out[key] = {"label": row["label"], "ul": row["us_nam_ul_adult"], "unit": row["unit"]}
    return out


def national_limits() -> dict:
    table = _read("efsa_ul_and_national_limits_v2.json")
    fields = {"fr": "france_dgccrf_max", "de": "germany_bfr_reco", "ch": "switzerland_osav_max", "lu": "luxembourg_binding_max"}
    frameworks = table.get("national_frameworks", {})
    out = {}
    for code, field in fields.items():
        values = {row["id"]: row[field] for row in table["nutrients"] if row.get(field) is not None}
        meta = frameworks.get(code, {})
        out[code] = {"label": meta.get("label"), "binding": meta.get("binding"), "values": values}
    return out


def novel_foods() -> dict:
    table = _read("eu_annex_iii_and_novel_food_v2.json")
    legacy = {row["id"]: row for row in table.get("novel_foods", [])}
    out = {}
    for entry in table.get("novel_food_entries_v2", []):
        if entry["status"] != "authorized_novel_food" or entry.get("max_per_day") is None:
            continue
        base = legacy.get(entry["id"], {})
        row = {
            "label": entry.get("label") or base.get("label"),
            "max_per_day": entry.get("max_per_day", base.get("max_per_day")),
            "unit": entry.get("unit") or base.get("unit"),
            "authorising": entry.get("authorising") or entry.get("authorising_regulation") or base.get("authorising"),
            "status": entry["status"],
            "source_basis": entry.get("source_basis"),
            "source_url": entry.get("source_url"),
        }
        for key in ("effective", "data_protection_until", "pregnancy_max_per_day"):
            value = entry.get(key, base.get(key))
            if value is not None:
                row[key] = value
        out[entry["id"]] = row
    return out


def novel_food_status(entry_id: str) -> dict | None:
    """Tri-state Novel Food status of one molecule (authorized / unauthorized / not on the list)."""
    for entry in _read("eu_annex_iii_and_novel_food_v2.json").get("novel_food_entries_v2", []):
        if entry["id"] == entry_id:
            return {"id": entry_id, "status": entry["status"], "source_basis": entry.get("source_basis"),
                    "label": entry.get("label"), "note": entry.get("note")}
    return None


def novel_food_unlisted() -> dict:
    """Molecules absent from the Union list: {normalised label or id: entry id}."""
    out = {}
    for entry in _read("eu_annex_iii_and_novel_food_v2.json").get("novel_food_entries_v2", []):
        if entry["status"] == "not_on_union_list_check_catalogue":
            out[entry["id"].replace("_", " ")] = entry["id"]
            out[entry["id"]] = entry["id"]
            if entry.get("label"):
                out.setdefault(normalise(entry["label"]), entry["id"])
    return out


def novel_food_unauthorised() -> list:
    return [entry["id"] for entry in _read("eu_annex_iii_and_novel_food_v2.json").get("novel_food_entries_v2", [])
            if entry["status"] == "unauthorized_novel_food"]


def annex_iii() -> dict:
    annex = _read("eu_annex_iii_and_novel_food_v2.json").get("annex_iii_consolidated", {})
    return {
        "part_a": annex.get("part_a", []),
        "part_b": annex.get("part_b", []),
        "part_c": annex.get("part_c", []),
        "amendments": annex.get("post_consolidation_amendments", []),
        "celex": annex.get("celex"),
        "source_url": annex.get("source_url"),
    }


def rejected_claims() -> dict:
    return _read("eu_rejected_health_claims_v2.json")


def parser_rules() -> dict:
    return _read("parser_rules_v2.json")
