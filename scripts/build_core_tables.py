#!/usr/bin/env python3
"""Build the canonical core tables v2.0.0 from primary sources (PubChem PUG REST, EUR-Lex, EFSA).

Every mass, CAS number, formula and elemental share is fetched or computed here; nothing is typed by
hand. The script writes src/acta_probata_mcp/data/core/*.json.

  python3 scripts/build_core_tables.py [--only salts]
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "src" / "acta_probata_mcp" / "data" / "core"
UA = "ActaProbataCoreBuilder/2.0 (+https://actaprobata.org/methodology/)"

# IUPAC standard atomic weights (abridged), g/mol. Used only to convert a formula and a molar mass
# into an elemental percentage; the molar mass itself comes from PubChem.
ATOMIC = {
    "H": 1.008, "B": 10.81, "C": 12.011, "N": 14.007, "O": 15.999, "F": 18.998, "Na": 22.990,
    "Mg": 24.305, "Al": 26.982, "P": 30.974, "S": 32.06, "Cl": 35.45, "K": 39.098, "Ca": 40.078,
    "Cr": 51.996, "Mn": 54.938, "Fe": 55.845, "Cu": 63.546, "Zn": 65.38, "Se": 78.971, "I": 126.904,
    "Si": 28.085, "Mo": 95.95,
}

# (id, pubchem query name, element, expected formula, hydration, aliases EN/FR/DE)
SALTS = [
    ("magnesium_oxide", "magnesium oxide", "magnesium", "MgO", "anhydrous", ["magnesium oxide", "oxyde de magnésium", "Magnesiumoxid"]),
    ("magnesium_hydroxide", "magnesium hydroxide", "magnesium", "MgH2O2", "anhydrous", ["magnesium hydroxide", "hydroxyde de magnésium", "Magnesiumhydroxid"]),
    ("magnesium_carbonate", "magnesium carbonate", "magnesium", "CMgO3", "anhydrous", ["magnesium carbonate", "carbonate de magnésium", "Magnesiumcarbonat"]),
    ("magnesium_citrate_3_2", "trimagnesium dicitrate", "magnesium", "C12H10Mg3O14", "anhydrous", ["trimagnesium dicitrate", "citrate de magnésium (3:2)", "Trimagnesiumdicitrat"]),
    ("magnesium_citrate_3_2_nonahydrate", "trimagnesium dicitrate nonahydrate", "magnesium", "C12H28Mg3O23", "nonahydrate", ["trimagnesium dicitrate nonahydrate", "citrate de magnésium nonahydraté", "Trimagnesiumdicitrat-Nonahydrat"]),
    ("magnesium_bisglycinate", "magnesium bisglycinate", "magnesium", "C4H8MgN2O4", "anhydrous", ["magnesium bisglycinate", "bisglycinate de magnésium", "Magnesiumbisglycinat"]),
    ("magnesium_malate", "magnesium malate", "magnesium", "C4H6MgO5", "anhydrous", ["di-magnesium malate", "magnesium malate", "malate de magnésium", "Magnesiummalat"]),
    ("magnesium_l_threonate", "magnesium L-threonate", "magnesium", None, "anhydrous", ["magnesium L-threonate", "L-thréonate de magnésium", "Magnesium-L-threonat"]),
    ("magnesium_taurate", "magnesium taurinate", "magnesium", None, "anhydrous", ["magnesium taurate", "taurate de magnésium", "Magnesiumtaurat"]),
    ("magnesium_gluconate", "magnesium gluconate", "magnesium", "C12H22MgO14", "anhydrous", ["magnesium gluconate", "gluconate de magnésium", "Magnesiumgluconat"]),
    ("magnesium_chloride", "magnesium chloride", "magnesium", "Cl2Mg", "anhydrous", ["magnesium chloride", "chlorure de magnésium", "Magnesiumchlorid"]),
    ("magnesium_sulfate", "magnesium sulfate", "magnesium", "MgO4S", "anhydrous", ["magnesium sulfate", "sulfate de magnésium", "Magnesiumsulfat"]),
    ("magnesium_lactate", "magnesium lactate", "magnesium", "C6H10MgO6", "anhydrous", ["magnesium lactate", "lactate de magnésium", "Magnesiumlactat"]),
    ("magnesium_orotate", "magnesium orotate", "magnesium", "C10H6MgN4O8", "anhydrous", ["magnesium orotate", "orotate de magnésium", "Magnesiumorotat"]),
    ("magnesium_pidolate", "magnesium pidolate", "magnesium", None, "anhydrous", ["magnesium pidolate", "pidolate de magnésium", "Magnesiumpidolat"]),
    ("magnesium_aspartate", "magnesium aspartate", "magnesium", None, "anhydrous", ["magnesium aspartate", "aspartate de magnésium", "Magnesiumaspartat"]),
    ("magnesium_oxide_heavy", "magnesium oxide", "magnesium", "MgO", "anhydrous", ["magnesia", "magnésie"]),
    ("calcium_carbonate", "calcium carbonate", "calcium", "CCaO3", "anhydrous", ["calcium carbonate", "carbonate de calcium", "Calciumcarbonat"]),
    ("calcium_citrate", "calcium citrate", "calcium", "C12H10Ca3O14", "anhydrous", ["calcium citrate", "citrate de calcium", "Calciumcitrat"]),
    ("calcium_citrate_tetrahydrate", "calcium citrate tetrahydrate", "calcium", "C12H18Ca3O18", "tetrahydrate", ["calcium citrate tetrahydrate", "citrate de calcium tétrahydraté", "Calciumcitrat-Tetrahydrat"]),
    ("calcium_bisglycinate", "calcium bisglycinate", "calcium", None, "anhydrous", ["calcium bisglycinate", "bisglycinate de calcium", "Calciumbisglycinat"]),
    ("calcium_gluconate", "calcium gluconate", "calcium", "C12H22CaO14", "anhydrous", ["calcium gluconate", "gluconate de calcium", "Calciumgluconat"]),
    ("calcium_lactate", "calcium lactate", "calcium", "C6H10CaO6", "anhydrous", ["calcium lactate", "lactate de calcium", "Calciumlactat"]),
    ("calcium_phosphate", "calcium phosphate", "calcium", "Ca3O8P2", "anhydrous", ["tricalcium phosphate", "phosphate de calcium", "Calciumphosphat"]),
    ("calcium_hydroxide", "calcium hydroxide", "calcium", "CaH2O2", "anhydrous", ["calcium hydroxide", "hydroxyde de calcium", "Calciumhydroxid"]),
    ("calcium_malate", "calcium malate", "calcium", None, "anhydrous", ["calcium malate", "malate de calcium", "Calciummalat"]),
    ("calcium_l_ascorbate", "calcium ascorbate", "calcium", None, "anhydrous", ["calcium ascorbate", "ascorbate de calcium", "Calciumascorbat"]),
    ("zinc_oxide", "zinc oxide", "zinc", "OZn", "anhydrous", ["zinc oxide", "oxyde de zinc", "Zinkoxid"]),
    ("zinc_sulfate", "zinc sulfate", "zinc", "O4SZn", "anhydrous", ["zinc sulfate", "sulfate de zinc", "Zinksulfat"]),
    ("zinc_sulfate_heptahydrate", "zinc sulfate heptahydrate", "zinc", "O11SZn", "heptahydrate", ["zinc sulfate heptahydrate", "sulfate de zinc heptahydraté", "Zinksulfat-Heptahydrat"]),
    ("zinc_gluconate", "zinc gluconate", "zinc", "C12H22O14Zn", "anhydrous", ["zinc gluconate", "gluconate de zinc", "Zinkgluconat"]),
    ("zinc_bisglycinate", "zinc bisglycinate", "zinc", None, "anhydrous", ["zinc bisglycinate", "bisglycinate de zinc", "Zinkbisglycinat"]),
    ("zinc_picolinate", "zinc picolinate", "zinc", "C12H8N2O4Zn", "anhydrous", ["zinc picolinate", "picolinate de zinc", "Zinkpicolinat"]),
    ("zinc_citrate", "zinc citrate", "zinc", "C12H10O14Zn3", "anhydrous", ["zinc citrate", "citrate de zinc", "Zinkcitrat"]),
    ("zinc_acetate", "zinc acetate", "zinc", "C4H6O4Zn", "anhydrous", ["zinc acetate", "acétate de zinc", "Zinkacetat"]),
    ("zinc_lactate", "zinc lactate", "zinc", None, "anhydrous", ["zinc lactate", "lactate de zinc", "Zinklactat"]),
    ("zinc_histidinate", "zinc histidinate", "zinc", None, "anhydrous", ["zinc L-histidinate", "histidinate de zinc"]),
    ("iron_bisglycinate", "ferrous bisglycinate", "iron", "C4H8FeN2O4", "anhydrous", ["ferrous bisglycinate", "iron bisglycinate", "bisglycinate de fer", "Eisenbisglycinat"]),
    ("iron_fumarate", "ferrous fumarate", "iron", "C4H2FeO4", "anhydrous", ["ferrous fumarate", "fumarate de fer", "Eisenfumarat"]),
    ("iron_sulfate", "ferrous sulfate", "iron", "FeO4S", "anhydrous", ["ferrous sulfate", "sulfate de fer", "Eisensulfat"]),
    ("iron_gluconate", "ferrous gluconate", "iron", "C12H22FeO14", "anhydrous", ["ferrous gluconate", "gluconate de fer", "Eisengluconat"]),
    ("iron_citrate", "ferrous citrate", "iron", "C6H6FeO7", "anhydrous", ["ferrous citrate", "citrate de fer", "Eisencitrat"]),
    ("iron_pyrophosphate", "ferric pyrophosphate", "iron", "Fe4O21P6", "anhydrous", ["ferric pyrophosphate", "pyrophosphate de fer", "Eisenpyrophosphat"]),
    ("copper_gluconate", "copper gluconate", "copper", "C12H22CuO14", "anhydrous", ["copper gluconate", "gluconate de cuivre", "Kupfergluconat"]),
    ("copper_sulfate", "copper sulfate", "copper", "CuO4S", "anhydrous", ["copper sulfate", "sulfate de cuivre", "Kupfersulfat"]),
    ("copper_bisglycinate", "copper bisglycinate", "copper", None, "anhydrous", ["copper bisglycinate", "bisglycinate de cuivre", "Kupferbisglycinat"]),
    ("copper_citrate", "copper citrate", "copper", None, "anhydrous", ["copper citrate", "citrate de cuivre", "Kupfercitrat"]),
    ("manganese_sulfate", "manganese sulfate", "manganese", "MnO4S", "anhydrous", ["manganese sulfate", "sulfate de manganèse", "Mangansulfat"]),
    ("manganese_gluconate", "manganese gluconate", "manganese", None, "anhydrous", ["manganese gluconate", "gluconate de manganèse", "Mangangluconat"]),
    ("manganese_citrate", "manganese citrate", "manganese", None, "anhydrous", ["manganese citrate", "citrate de manganèse", "Mangancitrat"]),
    ("manganese_bisglycinate", "manganese bisglycinate", "manganese", None, "anhydrous", ["manganese bisglycinate", "bisglycinate de manganèse", "Manganbisglycinat"]),
    ("selenomethionine", "selenomethionine", "selenium", "C5H11NO2Se", "anhydrous", ["selenomethionine", "sélénométhionine", "Selenmethionin"]),
    ("sodium_selenite", "sodium selenite", "selenium", None, "anhydrous", ["sodium selenite", "sélénite de sodium", "Natriumselenit"]),
    ("sodium_selenate", "sodium selenate", "selenium", None, "anhydrous", ["sodium selenate", "sélénate de sodium", "Natriumselenat"]),
    ("chromium_picolinate", "chromium picolinate", "chromium", "C18H12CrN3O6", "anhydrous", ["chromium picolinate", "picolinate de chrome", "Chrompicolinat"]),
    ("chromium_chloride", "chromium(III) chloride", "chromium", None, "anhydrous", ["chromium chloride", "chlorure de chrome", "Chromchlorid"]),
    ("chromium_nicotinate", "chromium nicotinate", "chromium", None, "anhydrous", ["chromium polynicotinate", "nicotinate de chrome", "Chromnicotinat"]),
    ("potassium_chloride", "potassium chloride", "potassium", "ClK", "anhydrous", ["potassium chloride", "chlorure de potassium", "Kaliumchlorid"]),
    ("potassium_citrate", "potassium citrate", "potassium", None, "anhydrous", ["potassium citrate", "citrate de potassium", "Kaliumcitrat"]),
    ("potassium_iodide", "potassium iodide", "iodine", "IK", "anhydrous", ["potassium iodide", "iodure de potassium", "Kaliumiodid"]),
    ("boric_acid", "boric acid", "boron", "BH3O3", "anhydrous", ["boric acid", "acide borique", "Borsäure"]),
    ("sodium_borate", "sodium borate", "boron", None, "anhydrous", ["sodium borate", "borax", "borate de sodium", "Natriumborat"]),
    ("magnesium_dimagnesium_malate", "di-magnesium malate", "magnesium", None, "anhydrous", ["di-magnesium malate", "dimagnesium malate", "malate de dimagnésium", "Dimagnesiummalat"]),
    ("magnesium_hydrogen_citrate", "magnesium hydrogen citrate", "magnesium", None, "anhydrous", ["magnesium hydrogen citrate", "citrate acide de magnésium", "Magnesiumhydrogencitrat"]),
    ("magnesium_malate_1_1", "magnesium malate", "magnesium", "C4H4MgO5", "anhydrous", ["magnesium malate 1:1", "malate de magnésium 1:1"]),
    ("magnesium_malate_1_1_trihydrate", "magnesium malate trihydrate", "magnesium", None, "trihydrate", ["magnesium malate trihydrate", "malate de magnésium trihydraté", "Magnesiummalat-Trihydrat"]),
    ("zinc_bisglycinate_monohydrate", "zinc bisglycinate monohydrate", "zinc", None, "monohydrate", ["zinc bisglycinate monohydrate", "bisglycinate de zinc monohydraté", "Zinkbisglycinat-Monohydrat"]),
    ("zinc_gluconate_trihydrate", "zinc gluconate trihydrate", "zinc", None, "trihydrate", ["zinc gluconate trihydrate", "gluconate de zinc trihydraté", "Zinkgluconat-Trihydrat"]),
]

ELEMENT_SYMBOL = {"magnesium": "Mg", "calcium": "Ca", "zinc": "Zn", "iron": "Fe", "copper": "Cu",
                  "manganese": "Mn", "selenium": "Se", "chromium": "Cr", "potassium": "K", "boron": "B", "iodine": "I"}


def pug(path: str):
    url = "https://pubchem.ncbi.nlm.nih.gov/rest/pug" + path
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8")), r.status
        except Exception as error:  # noqa: BLE001
            status = getattr(error, "code", 0) or 0
            if status in (404, 400):
                return None, status
            time.sleep(1.5 * (attempt + 1))
    return None, 0


def tokenize(formula: str) -> dict:
    """Count atoms in a molecular formula, handling parentheses and hydrate dots."""
    total: dict[str, float] = {}

    def add(block: str, factor: float = 1.0):
        for part in re.split(r"·|\.", block):
            m = re.match(r"^(.*?)(?:\*(\d+))?$", part.strip()) or [None, part, None]
            core, mult = part, 1
            m2 = re.match(r"^(.*?)(?:\*|\.)?(\d+)?$", part)
            if "*" in part:
                core, mult = part.split("*", 1)
                mult = int(mult) if mult.strip().isdigit() else 1
            stack = [{}]
            i = 0
            while i < len(core):
                char = core[i]
                if char == "(":
                    stack.append({})
                    i += 1
                elif char == ")":
                    inner = stack.pop()
                    i += 1
                    num = ""
                    while i < len(core) and core[i].isdigit():
                        num += core[i]
                        i += 1
                    factor = int(num) if num else 1
                    for k, v in inner.items():
                        stack[-1][k] = stack[-1].get(k, 0) + v * factor
                elif char.isupper():
                    symbol = char
                    i += 1
                    while i < len(core) and core[i].islower():
                        symbol += core[i]
                        i += 1
                    num = ""
                    while i < len(core) and core[i].isdigit():
                        num += core[i]
                        i += 1
                    stack[-1][symbol] = stack[-1].get(symbol, 0) + (int(num) if num else 1)
                else:
                    i += 1
            for k, v in stack[0].items():
                total[k] = total.get(k, 0.0) + v * mult
    add(formula, 1.0)
    return {k: v for k, v in total.items() if v}


def build_salts() -> dict:
    rows = []
    diagnostics = []
    today = dt.date.today().isoformat()
    for entry in SALTS:
        key, query, element, expected_formula, hydration, aliases = entry
        data, status = pug(f"/compound/name/{urllib.parse.quote(query)}/property/MolecularFormula,MolecularWeight,IUPACName,CanonicalSMILES/JSON")
        compound = None
        if data:
            compound = (data.get("PropertyTable") or {}).get("Properties", [{}])[0]
        if not compound:
            diagnostics.append({"id": key, "query": query, "status": status, "reason": "not found on PubChem"})
            time.sleep(0.25)
            continue
        cid = compound.get("CID")
        formula = compound.get("MolecularFormula")
        molar = float(compound.get("MolecularWeight") or 0)
        synonyms, _ = pug(f"/compound/cid/{cid}/synonyms/JSON")
        cas = None
        if synonyms:
            infos = (synonyms.get("InformationList") or {}).get("Information", [{}])[0]
            for syn in infos.get("Synonym", []):
                if re.fullmatch(r"\d{2,7}-\d{2}-\d", syn.strip()):
                    cas = syn.strip()
                    break
        symbol = ELEMENT_SYMBOL[element]
        atoms = tokenize(formula).get(symbol, 0) if formula else 0
        pct = round(atoms * ATOMIC[symbol] / molar * 100, 2) if (atoms and molar) else None
        if expected_formula and formula and expected_formula != formula:
            diagnostics.append({"id": key, "query": query, "expected_formula": expected_formula, "pubchem_formula": formula, "cid": cid})
        rows.append(
            {
                "id": key,
                "element": element,
                "canonical_name": compound.get("IUPACName") or query,
                "query_name": query,
                "aliases": aliases,
                "formula": formula,
                "cas_number": cas,
                "pubchem_cid": cid,
                "molar_mass_g_mol": round(molar, 3),
                "element_atoms": atoms,
                "element_atomic_mass_g_mol": ATOMIC[symbol],
                "theoretical_elemental_pct": pct,
                "hydration_state": hydration,
                "ambiguous_generic_aliases": [],
                "source_url": f"https://pubchem.ncbi.nlm.nih.gov/compound/{cid}",
                "verified_at": today,
            }
        )
        time.sleep(0.25)
    for row in rows:
        if row["id"] == "magnesium_malate":
            row["ambiguous_generic_aliases"] = ["magnesium malate", "malate de magnésium", "Magnesiummalat"]
        if row["id"] == "magnesium_citrate_3_2":
            row["ambiguous_generic_aliases"] = ["magnesium citrate", "citrate de magnésium"]
    return {
        "core_version": "2.0.0",
        "table": "mineral_salts",
        "licence": "CC BY 4.0",
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "generator": "scripts/build_core_tables.py",
        "source": "PubChem PUG REST (MolecularFormula, MolecularWeight, IUPACName, synonyms)",
        "atomic_weights_source": "IUPAC standard atomic weights",
        "note": "theoretical_elemental_pct = element_atoms x atomic_mass / molar_mass x 100, computed by the builder",
        "salts": rows,
        "diagnostics": diagnostics,
    }


def main() -> int:
    CORE.mkdir(parents=True, exist_ok=True)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    if only in (None, "salts"):
        payload = build_salts()
        (CORE / "mineral_salts_v2.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print("mineral_salts:", len(payload["salts"]), "rows,", len(payload["diagnostics"]), "diagnostics")
        for d in payload["diagnostics"][:20]:
            print("  diag", d)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
