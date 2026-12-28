"""Single source of chemical and legal constants.

Every value mirrors actaprobata.org release v1.1.1 (AP-M01 to AP-M42) and the
constants of nutra-forensics-bench: mineral stoichiometry (AP-M03, AP-M08), capsule
volumes and density bands (AP-M02), exposure benchmarks (AP-M05), EU concentration
caps and MOAH (AP-M13), novel foods (Regulation (EU) 2015/2283 and the Union list of
Implementing Regulation (EU) 2017/2470), Annex III of Regulation (EC) No 1925/2006,
EFSA tolerable upper intake levels (summary report v11, August 2025) and the national
tables of France, Germany, Luxembourg and Switzerland.
"""

from __future__ import annotations

from . import core as _core

SITE = "https://actaprobata.org"

# ---------------------------------------------------------------------------
# Mineral salts: anhydrous elemental share (AP-M08)
# ---------------------------------------------------------------------------

MINERAL_SALTS = _core.mineral_salts()

SALT_ALIASES = _core.salt_aliases()

DIMAGNESIUM_MALATE_CEILING = 23.0
ROUNDING_TOLERANCE = 1.15

# Generic salt names that do not name one stoichiometric form. The same printed name can denote an
# anhydrous salt, a hydrate or a different element-to-salt ratio (for example 'magnesium malate'
# covers monomagnesium malate, its trihydrate and di-magnesium malate). When the observed elemental
# share exceeds the resolved form but remains compatible with another commercial form of the same
# family, the answer is INSUFFICIENT_DATA (human review) instead of a false WARN.
AMBIGUOUS_SALT_ALIASES = _core.ambiguous_aliases()

# ---------------------------------------------------------------------------
# Capsule fill physics (AP-M02, v1.1.1)
# ---------------------------------------------------------------------------

CAPSULE_SIZES = {
    "0": {"label": "Size 0", "volume_ml": 0.68},
    "00": {"label": "Size 00", "volume_ml": 0.95},
    "000": {"label": "Size 000", "volume_ml": 1.37},
}

DENSITY_PROFILES = {
    "standard": {"label": "Standard / botanical", "min": 0.55, "max": 0.80},
    "dense_mineral": {"label": "High-density mineral", "min": 0.85, "max": 1.00},
}

CAPSULE_FORMS = {"hard_capsule", "soft_capsule", "tablet", "powder", "gummy", "liquid"}

# ---------------------------------------------------------------------------
# Exposure benchmarks (AP-M05) and EU caps (AP-M13)
# ---------------------------------------------------------------------------

EXPOSURE_UG_PER_DAY = {
    "prop65_lead": 0.5,
    "usp_lead": 5.0,
    "usp_cadmium": 5.0,
    "usp_inorganic_arsenic": 15.0,
    "usp_total_mercury": 15.0,
    "methylmercury": 2.0,
}

BENCHMARK_BY_METAL = {
    "lead": [("prop65_lead", "California Proposition 65 MADL for lead (warning threshold, not a federal prohibition)"), ("usp_lead", "USP <2232> permitted daily exposure for lead")],
    "cadmium": [("usp_cadmium", "USP <2232> permitted daily exposure for cadmium")],
    "mercury": [("usp_total_mercury", "USP <2232> permitted daily exposure for total mercury")],
    "methylmercury": [("methylmercury", "reference for methylmercury")],
    "arsenic": [("usp_inorganic_arsenic", "USP <2232> permitted daily exposure for inorganic arsenic")],
}

EU_CONCENTRATION_CAPS_MG_KG = {"lead": 3.0, "cadmium": 1.0, "cadmium_algae": 3.0, "mercury": 0.10}
MOAH_CAPS = {"2027-01-01": 10.0, "2030-01-01": 5.0}

# ---------------------------------------------------------------------------
# Upper levels (EFSA v11, US NAM/IOM) and national tables
# ---------------------------------------------------------------------------

EFSA_UL = _core.efsa_ul()

US_NAM_UL = _core.us_nam_ul()

NUTRIENT_ALIASES = {
    "vitamin b6": "vitamin_b6",
    "pyridoxine": "vitamin_b6",
    "zinc": "zinc",
    "vitamin d": "vitamin_d",
    "vitamin d3": "vitamin_d",
    "cholecalciferol": "vitamin_d",
    "selenium": "selenium",
    "iron": "iron",
    "folate": "folate",
    "folic acid": "folate",
    "5-mthf": "folate",
    "magnesium": "magnesium",
    "vitamin c": "vitamin_c",
    "ascorbic acid": "vitamin_c",
    "vitamin b12": "vitamin_b12",
    "methylcobalamin": "vitamin_b12",
    "vitamin a": "vitamin_a",
    "retinol": "vitamin_a",
    "retinyl": "vitamin_a",
    "retinyl palmitate": "vitamin_a",
    "beta-carotene": "beta_carotene",
    "beta carotene": "beta_carotene",
    "betacarotene": "beta_carotene",
    "provitamin a": "beta_carotene",
}

NATIONAL_LIMITS = _core.national_limits()

IU_PER_UG_VITAMIN_D = 40.0
UG_RE_PER_IU_RETINOL = 0.3

# Vitamin A / provitamin A: beta-carotene is NOT preformed retinol. It is excluded from the EFSA retinol UL
# and accepts only mass units (mg / µg), never IU (RE and RAE factors vary by matrix).
GENERIC_VITAMIN_A_IU_NOTE = (
    "Generic 'Vitamin A' in IU assumed as preformed retinol (1 IU = 0.3 µg RE). Provitamin A carotenoids (beta-carotene) "
    "are excluded from the EFSA 3,000 µg RE retinol UL — enter beta-carotene separately in mg or µg."
)

# ---------------------------------------------------------------------------
# Novel foods (Union list) and Annex III
# ---------------------------------------------------------------------------

NOVEL_FOODS = _core.novel_foods()

NOVEL_FOOD_ALIASES = {
    "beta-nmn": "beta_nmn",
    "beta nmn": "beta_nmn",
    "nmn": "beta_nmn",
    "nicotinamide mononucleotide": "beta_nmn",
    "nr": "nr_cl",
    "nr-cl": "nr_cl",
    "nicotinamide riboside chloride": "nr_cl",
    "nicotinamide riboside": "nr_cl",
    "pqq": "pqq",
    "pyrroloquinoline quinone": "pqq",
    "l-ergothioneine": "l_ergothioneine",
    "ergothioneine": "l_ergothioneine",
    "astaxanthin": "astaxanthin",
    "trans-resveratrol": "trans_resveratrol",
    "resveratrol": "trans_resveratrol",
    "citicoline": "citicoline",
    "spermidine": "spermidine",
    "magnesium l-threonate": "mg_l_threonate",
}

NOT_AUTHORISED_EU = ["urolithin a", "fisetin", "pterostilbene", "nicotinamide riboside hydrogen malate", "nr hydrogen malate"]

MONACOLIN_PROHIBITION_DATE = "2026-12-29"
MONACOLIN_PRIOR_CAP_MG = 3.0
EGCG_CAP_MG = 800.0

NATIONAL_VIGILANCES = {
    "ashwagandha": "national vigilance notices (France, Denmark); hepatotoxicity signal; not a Union prohibition",
    "berberine": "national vigilance notices; interaction risk with CYP substrates",
    "curcumin": "curcumin with piperine: national vigilance notices on hepatotoxicity",
}

# ---------------------------------------------------------------------------
# Analytical constants (AP-M12, AP-M17, AP-M30)
# ---------------------------------------------------------------------------

FUNGAL_METHOD = "K-YBGL"
CEREAL_METHOD = "AOAC 995.16"
PAV_INVALID_MARKERS = ("flavour", "flavor", "krill", "astaxanthin", "salmon", "rosemary", "lemon", "orange")
SIMPLE_MOLECULES = ("ascorbic acid", "vitamin c", "caffeine", "creatine", "nicotinamide", "thiamine", "riboflavin", "biotin")

OPENCOA_RULES = [
    "required",
    "scope",
    "assay",
    "loq",
    "censored",
    "exposure",
    "accreditation",
    "sha256",
]

SPEC_URL = {f"AP-M{index:02d}": f"{SITE}/specs/ap-m{index:02d}/" for index in range(1, 43)}
