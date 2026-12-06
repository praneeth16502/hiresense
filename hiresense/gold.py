"""Gold requirement specs = the must-haves in labels/RUBRIC.md, expressed as Requirement objects.

Used to train/evaluate the evidence scorer independently of the brief parser.
"""
from __future__ import annotations

import csv
from collections import defaultdict

from .config import ROOT
from .requirements import Requirement

S = lambda rid, groups: Requirement(id=rid, kind="skill", label=rid, groups=groups)  # noqa: E731

GOLD = {
    "B1_clear": {
        "java": S("skill:java", [["java"]]), "kafka": S("skill:kafka", [["kafka"]]),
        "distributed_systems": S("skill:distributed_systems", [["distributed_systems"]]),
        "years>=5": Requirement(id="years", kind="years", label="5+ years", min_years=5, max_years=8),
        "location": Requirement(id="location", kind="location", label="Bengaluru", cities=["bengaluru"]),
    },
    "B2_vague": {
        "data_pipelines": S("skill:data_pipelines", [["data_pipelines"]]),
        "years>=3": Requirement(id="years", kind="years", label="3+ years", min_years=3),
    },
    "B3_complex": {
        "years>=8": Requirement(id="years", kind="years", label="8+ years", min_years=8),
        "python": S("skill:python", [["python"]]), "kubernetes": S("skill:kubernetes", [["kubernetes"]]),
        "ml_platform": S("skill:ml_platform", [["ml_platform"]]), "leadership": S("skill:leadership", [["leadership"]]),
        "location": Requirement(id="location", kind="location", label="Hyderabad/remote", cities=["hyderabad", "remote"]),
    },
    "B4_hard": {
        "years>=10": Requirement(id="years", kind="years", label="10+ years", min_years=10),
        "cpp_or_rust": S("skill:cpp|rust", [["cpp", "rust"]]),
        "low_latency_trading": S("skill:low_latency+trading", [["low_latency"], ["trading"]]),
        "location": Requirement(id="location", kind="location", label="Pune", cities=["pune"]),
    },
    "B5_transferable": {
        "years>=4": Requirement(id="years", kind="years", label="4+ years", min_years=4),
        "payments": S("skill:payments", [["payments"]]),
        "backend_lang": Requirement(id="skill:go|java|kotlin", kind="skill", label="backend_lang", groups=[["go", "java", "kotlin"]], context="backend"),
        "location": Requirement(id="location", kind="location", label="Bengaluru/remote", cities=["bengaluru", "remote"]),
    },
}

# how parser requirement ids map onto label names (for end-to-end evaluation)
PARSER_TO_LABEL = {
    "B4_hard": {"skill:low_latency": "low_latency_trading", "skill:trading": "low_latency_trading"},
}


def load_labels():
    rows = list(csv.DictReader(open(ROOT / "labels" / "labels.csv")))
    pairs = defaultdict(dict)   # (brief, pid) -> {req: verdict, '_grade': g, '_split': s}
    for r in rows:
        d = pairs[(r["brief_id"], r["profile_id"])]
        d[r["requirement"]] = r["verdict"]
        d["_grade"] = int(r["grade"])
        d["_split"] = r["split"]
    return rows, pairs
