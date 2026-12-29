# acta-probata-mcp

mcp-name: io.github.Acta-Probata/acta-probata-mcp

A Model Context Protocol server that exposes eleven deterministic forensic tools for dietary
supplement documents. Each tool is a pure function: no network access, no model call, no file
read. Every answer carries a status, the AP-M specifications it rests on, the arithmetic it
performed, the primary source of each constant, its limitations and the canonical specification URLs.

Version 1.2.0 adds a four-level epistemic verdict taxonomy (`verdict_class`), a separate list of
`advisory_notes`, a label truncation detector and an ambiguous salt hydration guard. Every answer
carries `verdict_class` and `advisory_notes`.

The constants mirror `actaprobata.org` release v2.0.0 (42 specifications, AP-M01 to AP-M42) and the
`nutra-forensics-bench` repository one to one; a test fails if a value drifts.

## Install

```bash
pip install acta-probata-mcp
# or run it without installing
uvx acta-probata-mcp
# from a clone
pip install -e .
acta-probata-mcp --catalogue
```

### Claude Desktop

`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS, or
`%APPDATA%\Claude\claude_desktop_config.json` on Windows:

```json
{
  "mcpServers": {
    "acta-probata": {
      "command": "uvx",
      "args": ["acta-probata-mcp"]
    }
  }
}
```

### Claude Code

```bash
claude mcp add acta-probata -- uvx acta-probata-mcp
```

### Cursor and other clients

Add a stdio server with the command `uvx` and the argument `acta-probata-mcp`, or
`acta-probata-mcp` when the package is installed in the active Python environment.

## The eleven tools

| Tool | Question it answers | Specifications |
| --- | --- | --- |
| `evaluate_evidence_readiness(raw_submission, label_text, coa_text, opencoa_json, daily_serving_g, reference_date)` | What is the documentary evidence readiness of a supplement file (E0 to E3): label arithmetic, certificate analyte and potency cross-check, declared-actives coverage, EU flags, in one deterministic call? | AP-M02, AP-M03, AP-M04, AP-M05, AP-M11, AP-M12, AP-M13, AP-M17, AP-M33 |
| `parse_and_audit_label_text(label_text, capsule_size, density_profile)` | What does a whole label printed as free text add up to? Counted powder mass per capsule (equivalence statements and IU excluded), proprietary blend bounds, salt versus elemental mass, standardised extract percentages | AP-M01, AP-M02, AP-M03, AP-M08 |
| `check_stoichiometry(salt_type, compound_mg, elemental_mg)` | Can this compound mass carry this elemental mass? Theoretical share of 14 reference salts with hydration states; di-magnesium malate accepted up to 23% magnesium | AP-M03, AP-M08 |
| `check_proprietary_blend(total_blend_mg, ingredient_count, target_rank)` | What is the strict bound `a_k <= W / k` of the k-th ingredient of a descending blend? | AP-M01 |
| `check_capsule_capacity(total_active_mg, capsule_count, dosage_form, capsule_size, density_profile)` | Does the powder mass per capsule fit the fill window volume x density? Size 0, 00, 000; standard or high-density mineral; hard capsules only | AP-M02 |
| `check_heavy_metals_loq(metal, daily_serving_g, loq_mg_kg, result_mg_kg, below_loq, matrix_type)` | What is the daily exposure `E` and how does it compare with Proposition 65, USP <2232>, Regulation (EU) 2023/915 and MOAH? | AP-M05, AP-M13 |
| `check_eu_regulatory_status(ingredient_name, daily_dose_mg, population, supply_chain_authorized)` | Is the ingredient within its Union ceiling, under data protection, restricted by Annex III or under national vigilance? | AP-M33, AP-M35, AP-M36 |
| `check_eu_health_claim(query, max_results)` | Search the EU register of rejected health claims (2 067 entries, Regulation (EC) No 1924/2006); the 1.6 MB table is loaded lazily on the first call. | AP-M18 |
| `parse_and_audit_coa_text(coa_text, daily_serving_g)` | Audit a certificate of analysis text: mixed mass units, censored results, three strict heavy-metal verdicts against (EU) 2023/915, Prop 65 and USP <2232>, MOAH maximum levels of (EU) 2026/2695, the three-level By Input rule, UV-Vis on beta-NMN, ISO/IEC 17025 and Ph. Eur. 5.1.4 microbiology. | AP-M04, AP-M05, AP-M12, AP-M13, AP-M17 |
| `audit_micronutrient_stack(items, jurisdiction)` | What do up to twelve products add up to, in IU and in mg, against the EFSA and US upper levels, and which interactions appear? | AP-M35 |
| `verify_opencoa_document(document)` | Does an OpenCOA v1.0.1 certificate hold: scope, by input, censored results, exposure, accreditation scope, methods? | AP-M04, AP-M11, AP-M15 |

### Answer envelope

```json
{
  "status": "WARN",
  "verdict_class": "PROVEN_ARITHMETIC_ANOMALY",
  "advisory_notes": [],
  "ap_codes": ["AP-M03", "AP-M08"],
  "calculations": { "observed_percent": 16.0, "theoretical_max_mg": 141.0, "reading": "..." },
  "evidence_basis": ["AP-M08: Magnesium bisglycinate ... carries 14.1% elemental magnesium."],
  "limitations": ["The calculation assumes the anhydrous form printed on the label ..."],
  "canonical_urls": ["https://actaprobata.org/specs/ap-m03/", "https://actaprobata.org/specs/ap-m08/"]
}
```

Statuses: `PASS` (consistent with the rule; a non-blocking `advisory_note` such as a rounding
tolerance inside 15% leaves `PASS` intact), `INFO` (documentary observation, conditional reading
inside an assumed window, or legitimate exception), `INSUFFICIENT_DATA` (missing, truncated or
ambiguous input, such as a label without its serving-size line or an ambiguous generic salt name;
never forced into PASS or FAIL, `human_review_required` is true), `WARN` (the arithmetic or the
document contradicts the rule), `CRITICAL` (a binding ceiling, a prohibition or a missing mandatory
element). A status describes a document, never a product, and no answer is medical advice.

`verdict_class` is exactly one of `PROVEN_ARITHMETIC_ANOMALY` (deterministic mathematical or
physical breach), `PROBABLE_ANOMALY` (conditional alert needing a complementary verification),
`INSUFFICIENT_DATA` (missing, truncated or ambiguous data) and `COMPLIANT_NO_ANOMALY_DETECTED` (no
documentary anomaly on the provided inputs).

`parse_and_audit_label_text` is the primary entry point and must be called first with the complete,
verbatim label text (serving size line and every printed ingredient line, never a summary); when the
serving-size line is absent, pass `serving_size_capsules` as an integer. The payload opens with the
decisive keys in order: `status`, `verdict_class`, `authoritative_total_mg_per_capsule`,
`advisory_notes`, then `calculations` with the concise sub-checks `capsule_fill`, `stoichiometry`,
`proprietary_blend`, `counted_lines` and `excluded_lines` (each excluded line carries
`dry_herb_equivalence`, `iu_or_trace_unit` or `elemental_sub_declaration`). A mass below the fill
window is a legal light fill and reads `Within physical capacity (light fill; not an AP-M02 overload
breach)`. Never add `equivalent to` / `dry herb equivalent` lines in `check_capsule_capacity`, never
call it on a full label, and never override the authoritative total or a
`COMPLIANT_NO_ANOMALY_DETECTED` verdict with mental arithmetic; if the tool returns
`INSUFFICIENT_DATA`, pass `serving_size_capsules` or include the serving-size line, or conclude that
the evidence is insufficient.

## Real-world benchmark (H2 splits, published results)

Every payload stays under 2 000 characters (measured max 1 875 on the sealed Round 2 split) and every
parser bound stays under 25 ms on 20 kB adversarial strings (measured max 13.8 ms Python, 6.2 ms JS).

- Round 1 (`n = 68`) was **blocked by our own gates**: S4 certificates scored 4/8 and the release was frozen.
- Round 2 after class-level generalisation (`n = 100`, single blind run, sealed SHA-256 `3875b253…`):
  S1 48/50 (96 %) Python and 49/50 (98 %) JS, S2 20/20 (100 %), S3 14/14 (100 %), S4 16/16 (100 %),
  0 crashes, 0 verdict divergences between the Python and JavaScript engines.
- Version 2.2.1 corrects the magnesium L-threonate authorising regulation to (EU) 2024/2694 and recognises
  European laboratory dates DD.MM.YYYY and DD/MM/YYYY in the certificate analysis-date signal (58 canonical vectors).
- Version 2.2.0 adds the `evaluate_evidence_readiness` evidence gate (states E0 to E3, `raw_submission` verbatim
  input, 56 canonical vectors, 0 divergence Python to JavaScript), the Regulation (EC) No 1924/2006 Article 12(c)
  practitioner endorsement detector with its `authority_halo_unverified` advisory, worst-case-wins heavy metals,
  the elemental-in-salt capsule deduplication and the ReDoS hardening below 13 ms. Earlier release notes live in
  `CHANGELOG.md`.

## Resources

| URI | Content |
| --- | --- |
| `actaprobata://taxonomy/ap-m` | The 42 published specifications with canonical URLs, 42 published and 0 scheduled |
| `actaprobata://standards/opencoa` | OpenCOA v1.0.0 (DOI 10.5281/zenodo.25690121), the v1.0.1 validator patch and the planned v1.1.0 |

## Agent skill

`skills/acta-probata-forensics/SKILL.md` is a portable skill that tells an agent when to call which
tool, how to read a status, and how to keep the four guardrails: by input versus assay, ingredient
evidence versus finished product, jurisdiction, and announced-and-cancellable cycles.

## Development

```bash
pip install -e ".[dev]"
pytest
```

The suite covers the eleven tools and their anti-false-positive traps (di-magnesium malate never
flagged, a censored result is not a zero, a softgel never raises a capsule warning, a high
percentage of the daily value is not a violation), a real protocol exchange over the server
(`list_tools`, `call_tool`, `list_resources`, `read_resource`), a lexical audit and the numeric
parity with `nutra-forensics-bench`.

## Licence and citation

MIT. Citation metadata in `CITATION.cff`. Initiated and funded by Maison XIX through Acta Probata.

## Listings and preprint

- Glama: https://glama.ai/mcp/servers/oqdsw7ye6d
- Official Model Context Protocol registry: `io.github.Acta-Probata/acta-probata-mcp` (https://registry.modelcontextprotocol.io/v0/servers?search=io.github.Acta-Probata/acta-probata-mcp), manifest in `server.json`
- PyPI: https://pypi.org/project/acta-probata-mcp/
- Preprint submitted to MetaArXiv (h8tbq_v1): https://osf.io/preprints/metaarxiv/h8tbq_v1
- Benchmark dataset: https://huggingface.co/datasets/Acta-Probata/nutra-forensics-bench
