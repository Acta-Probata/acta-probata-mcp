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

SITE = "https://actaprobata.org"

# ---------------------------------------------------------------------------
# Mineral salts: anhydrous elemental share (AP-M08)
# ---------------------------------------------------------------------------

MINERAL_SALTS = {
    "magnesium_bisglycinate": {
        "name": "Magnesium bisglycinate",
        "formula": "C4H8MgN2O4",
        "mw": 172.42,
        "element": "magnesium",
        "percent": 14.10,
        "hydration": "anhydrous",
    },
    "magnesium_oxide": {"name": "Magnesium oxide", "formula": "MgO", "mw": 40.30, "element": "magnesium", "percent": 60.30, "hydration": "anhydrous"},
    "magnesium_citrate_3_2": {
        "name": "Trimagnesium dicitrate (3:2)",
        "formula": "Mg3(C6H5O7)2",
        "mw": 451.11,
        "element": "magnesium",
        "percent": 16.16,
        "hydration": "anhydrous",
    },
    "magnesium_citrate_3_2_nonahydrate": {
        "name": "Trimagnesium dicitrate nonahydrate",
        "formula": "Mg3(C6H5O7)2*9H2O",
        "mw": 613.25,
        "element": "magnesium",
        "percent": 11.89,
        "hydration": "nonahydrate",
    },
    "magnesium_hydrogen_citrate": {
        "name": "Magnesium hydrogen citrate",
        "formula": "MgC6H6O7",
        "mw": 214.41,
        "element": "magnesium",
        "percent": 11.34,
        "hydration": "anhydrous",
    },
    "magnesium_malate_1_1": {
        "name": "Monomagnesium malate (1:1)",
        "formula": "C4H4MgO5",
        "mw": 156.38,
        "element": "magnesium",
        "percent": 15.54,
        "hydration": "anhydrous",
    },
    "magnesium_malate_1_1_trihydrate": {
        "name": "Monomagnesium malate trihydrate",
        "formula": "C4H4MgO5*3H2O",
        "mw": 210.42,
        "element": "magnesium",
        "percent": 11.55,
        "hydration": "trihydrate",
    },
    "magnesium_dimagnesium_malate": {
        "name": "Di-magnesium malate",
        "formula": "C4H4Mg2O5",
        "mw": 180.68,
        "element": "magnesium",
        "percent": 22.05,
        "hydration": "anhydrous",
        "note": "EFSA specification >= 20% magnesium, average 22.05%; legitimate compound, accepted to 23% Mg",
    },
    "zinc_bisglycinate": {"name": "Zinc bisglycinate", "formula": "C4H8N2O4Zn", "mw": 213.50, "element": "zinc", "percent": 30.62, "hydration": "anhydrous"},
    "zinc_bisglycinate_monohydrate": {
        "name": "Zinc bisglycinate monohydrate",
        "formula": "C4H8N2O4Zn*H2O",
        "mw": 231.51,
        "element": "zinc",
        "percent": 28.24,
        "hydration": "monohydrate",
    },
    "zinc_gluconate": {"name": "Zinc gluconate", "formula": "C12H22O14Zn", "mw": 455.67, "element": "zinc", "percent": 14.35, "hydration": "anhydrous"},
    "zinc_gluconate_trihydrate": {"name": "Zinc gluconate trihydrate", "formula": "C12H22O14Zn*3H2O", "mw": 509.72, "element": "zinc", "percent": 12.83, "hydration": "trihydrate"},
    "zinc_picolinate": {"name": "Zinc picolinate", "formula": "C12H8N2O4Zn", "mw": 309.59, "element": "zinc", "percent": 21.12, "hydration": "anhydrous"},
    "calcium_carbonate": {"name": "Calcium carbonate", "formula": "CaCO3", "mw": 100.09, "element": "calcium", "percent": 40.04, "hydration": "anhydrous"},
    "calcium_citrate": {"name": "Tricalcium dicitrate", "formula": "Ca3(C6H5O7)2", "mw": 498.43, "element": "calcium", "percent": 24.12, "hydration": "anhydrous"},
    "calcium_citrate_tetrahydrate": {
        "name": "Tricalcium dicitrate tetrahydrate",
        "formula": "Ca3(C6H5O7)2*4H2O",
        "mw": 570.49,
        "element": "calcium",
        "percent": 21.08,
        "hydration": "tetrahydrate",
    },
}

SALT_ALIASES = {
    "magnesium bisglycinate": "magnesium_bisglycinate",
    "magnesium glycinate": "magnesium_bisglycinate",
    "mg bisglycinate": "magnesium_bisglycinate",
    "magnesium oxide": "magnesium_oxide",
    "magnesium citrate": "magnesium_citrate_3_2",
    "trimagnesium dicitrate": "magnesium_citrate_3_2",
    "magnesium citrate nonahydrate": "magnesium_citrate_3_2_nonahydrate",
    "trimagnesium dicitrate nonahydrate": "magnesium_citrate_3_2_nonahydrate",
    "magnesium hydrogen citrate": "magnesium_hydrogen_citrate",
    "magnesium malate": "magnesium_malate_1_1",
    "monomagnesium malate": "magnesium_malate_1_1",
    "monomagnesium malate trihydrate": "magnesium_malate_1_1_trihydrate",
    "magnesium malate trihydrate": "magnesium_malate_1_1_trihydrate",
    "dimagnesium malate": "magnesium_dimagnesium_malate",
    "di-magnesium malate": "magnesium_dimagnesium_malate",
    "zinc bisglycinate monohydrate": "zinc_bisglycinate_monohydrate",
    "zinc bisglycinate": "zinc_bisglycinate",
    "zinc glycinate": "zinc_bisglycinate",
    "zinc gluconate": "zinc_gluconate",
    "zinc picolinate": "zinc_picolinate",
    "zinc gluconate trihydrate": "zinc_gluconate_trihydrate",
    "calcium citrate tetrahydrate": "calcium_citrate_tetrahydrate",
    "tricalcium dicitrate tetrahydrate": "calcium_citrate_tetrahydrate",
    "calcium citrate": "calcium_citrate_tetrahydrate",
    "tricalcium dicitrate": "calcium_citrate",
    "calcium carbonate": "calcium_carbonate",
}

DIMAGNESIUM_MALATE_CEILING = 23.0
ROUNDING_TOLERANCE = 1.15

# Generic salt names that do not name one stoichiometric form. The same printed name can denote an
# anhydrous salt, a hydrate or a different element-to-salt ratio (for example 'magnesium malate'
# covers monomagnesium malate, its trihydrate and di-magnesium malate). When the observed elemental
# share exceeds the resolved form but remains compatible with another commercial form of the same
# family, the answer is INSUFFICIENT_DATA (human review) instead of a false WARN.
AMBIGUOUS_SALT_ALIASES = {
    "magnesium malate": ["magnesium_malate_1_1", "magnesium_malate_1_1_trihydrate", "magnesium_dimagnesium_malate"],
    "magnesium citrate": ["magnesium_citrate_3_2", "magnesium_citrate_3_2_nonahydrate", "magnesium_hydrogen_citrate"],
    "calcium citrate": ["calcium_citrate", "calcium_citrate_tetrahydrate"],
    "zinc gluconate": ["zinc_gluconate", "zinc_gluconate_trihydrate"],
    "zinc bisglycinate": ["zinc_bisglycinate", "zinc_bisglycinate_monohydrate"],
}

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

EFSA_UL = {
    "vitamin_b6": {"ul": 12.0, "unit": "mg", "label": "Vitamin B6"},
    "zinc": {"ul": 25.0, "unit": "mg", "label": "Zinc"},
    "vitamin_d": {"ul": 100.0, "unit": "ug", "label": "Vitamin D3"},
    "selenium": {"ul": 255.0, "unit": "ug", "label": "Selenium"},
    "iron": {"ul": 40.0, "unit": "mg", "label": "Iron"},
    "folate": {"ul": 1000.0, "unit": "ug", "label": "Folate (added folic acid)"},
    "magnesium": {"ul": 250.0, "unit": "mg", "label": "Magnesium (supplemental)"},
    "vitamin_a": {"ul": 3000.0, "unit": "ug", "label": "Vitamin A (preformed retinol)"},
    "beta_carotene": {"ul": None, "unit": "mg", "label": "Beta-carotene (provitamin A)"},
    "vitamin_c": {"ul": None, "unit": "mg", "label": "Vitamin C"},
    "vitamin_b12": {"ul": None, "unit": "ug", "label": "Vitamin B12"},
}

US_NAM_UL = {
    "vitamin_b6": {"ul": 100.0, "unit": "mg"},
    "zinc": {"ul": 40.0, "unit": "mg"},
    "vitamin_d": {"ul": 100.0, "unit": "ug"},
    "selenium": {"ul": 400.0, "unit": "ug"},
    "iron": {"ul": 45.0, "unit": "mg"},
    "folate": {"ul": 1000.0, "unit": "ug"},
    "magnesium": {"ul": 350.0, "unit": "mg"},
}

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

NATIONAL_LIMITS = {
    "lu": {
        "label": "Luxembourg binding statutory maximum (August 2026)",
        "binding": True,
        "values": {"vitamin_b6": 4.2, "zinc": 15.0, "vitamin_d": 50.0, "selenium": 82.5, "iron": 28.0, "folate": 400.0, "magnesium": 562.5, "vitamin_a": 1200.0},
    },
    "ch": {
        "label": "Switzerland binding statutory maximum (VNem RS 817.022.14); provitamin A cap 1 360 ug RE = 8.16 mg beta-carotene with the European factor 1 ug RE = 6 ug (Directive 2008/100/EC)",
        "binding": True,
        "values": {"vitamin_b6": 15.0, "zinc": 5.3, "vitamin_d": 70.0, "selenium": 165.0, "iron": 21.0, "folate": 750.0, "magnesium": 375.0, "vitamin_a": 0.0, "beta_carotene": 8.16},
    },
    "de": {
        "label": "Germany BfR 006/2024 recommendation (non-binding)",
        "binding": False,
        "values": {"vitamin_b6": 0.9, "zinc": 6.5, "vitamin_d": 20.0, "selenium": 40.0, "iron": 6.0, "folate": 200.0, "magnesium": 250.0, "vitamin_a": 200.0},
    },
    "fr": {
        "label": (
            "France DGCCRF sanitary recommendations CA_Internet_RS_Nutriments.pdf (non-binding; the Arrêté du 9 mai 2006 "
            "is partially annulled by Conseil d'État n° 295235 of 27 April 2011; the ANSES consultative work on the "
            "draft nutrient order is not a ceiling in force)"
        ),
        "binding": False,
        "values": {"vitamin_b6": 12.5, "zinc": 15.0, "vitamin_d": 50.0, "selenium": 150.0, "iron": 14.0, "folate": 500.0, "magnesium": 360.0, "vitamin_a": 1000.0, "beta_carotene": 7.0},
    },
}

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

NOVEL_FOODS = {
    "beta_nmn": {"label": "beta-Nicotinamide mononucleotide", "max_per_day": 300.0, "unit": "mg", "authorising": "(EU) 2026/2732", "effective": "2027-01-04", "data_protection_until": "2032-01-04"},
    "nr_cl": {"label": "Nicotinamide riboside chloride", "max_per_day": 300.0, "pregnancy_max_per_day": 230.0, "unit": "mg", "authorising": "(EU) 2021/1283"},
    "pqq": {"label": "Pyrroloquinoline quinone disodium salt", "max_per_day": 20.0, "unit": "mg", "authorising": "(EU) 2018/1122"},
    "l_ergothioneine": {"label": "L-ergothioneine (synthetic)", "max_per_day": 30.0, "unit": "mg", "authorising": "(EU) 2017/1281"},
    "astaxanthin": {"label": "Astaxanthin", "max_per_day": 8.0, "unit": "mg", "authorising": "(EU) 2023/1581"},
    "trans_resveratrol": {"label": "Trans-resveratrol", "max_per_day": 150.0, "unit": "mg", "authorising": "(EU) 2023/2608"},
    "citicoline": {"label": "Citicoline", "max_per_day": 500.0, "unit": "mg", "authorising": "(EU) 2023/2634"},
    "spermidine": {"label": "Spermidine", "max_per_day": 6.0, "unit": "mg", "authorising": "(EU) 2024/2623"},
    "mg_l_threonate": {"label": "Magnesium L-threonate", "max_per_day": 250.0, "unit": "mg elemental magnesium", "authorising": "(EU) 2024/2630"},
}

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
