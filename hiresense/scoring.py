"""Evidence scoring: the task-specific applied-AI component.

Problem.         For one (must-have, profile) pair decide met / not_met / unknown, quote the exact
                 profile text that supports the decision, and give a confidence.
Representation.  Each profile is split into quotable units (job sentences, job titles, summary,
                 skills entries) carrying dates. A pair becomes a 16-dim feature vector: where the
                 evidence sits (job vs. claim), recency, duration, number of jobs, action-verb depth,
                 weak-verb hedges, adjacency-only, client-side context, contradictory dates, and a
                 TF-IDF semantic similarity between the requirement and the best job text.
Model.           Multinomial logistic regression (3 classes) trained on the tune split of the hand
                 labels (scripts/train_scorer.py). Inference is plain Python (weights in JSON).
Baseline.        Keyword-anywhere: if any alias substring appears anywhere in the profile -> met.
Why not LLM-only. Calls per candidate x must-have are slow and costly. Results drift run to run.
                 Prompt injection gets a direct path to the verdict. And it can't be unit-tested.
                 The LLM is kept only for the ambiguous band (low model confidence).
Years and location are structured fields: they use deterministic rules (rubric rule 5/6).
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .config import AS_OF_IDX, ROOT
from .ontology import get_ontology
from .profiles import Profile, Unit, is_recent
from .requirements import Requirement

CLASSES = ["met", "not_met", "unknown"]
MODEL_PATH = ROOT / "models" / "evidence_lr.json"
CLIENT_RX = re.compile(r"\b(android|ios|mobile app|frontend|front-end|ui\b|interfaces|dashboards|design system|app in)\b", re.I)
MAINT_RX = re.compile(r"^\s*(maintained|supported|assisted|helped)\b", re.I)

FEATURES = [
    "bias", "exact_recent_job", "exact_any_job", "exact_only_invalid_dates", "n_jobs_recent", "months_recent",
    "years_since_last", "claim_only", "adjacent_only_recent", "depth_strong", "depth_weak", "client_ctx",
    "maintenance_only", "no_jobs", "semantic_sim", "title_only",
]


@dataclass
class Verdict:
    req_id: str
    label: str
    verdict: str
    confidence: float
    evidence: list[dict] = field(default_factory=list)   # [{path, quote}]
    reason: str = ""
    method: str = "model"
    features: dict | None = None

    def to_dict(self):
        d = asdict(self)
        d.pop("features", None)
        return d


# ---------------------------------------------------------------- tiny TF-IDF (no deps)
_TOK = re.compile(r"[a-z0-9+#]+")


def _toks(t):
    return _TOK.findall((t or "").lower())


class Tfidf:
    def __init__(self, docs: list[str]):
        df = Counter()
        for d in docs:
            df.update(set(_toks(d)))
        n = max(1, len(docs))
        self.idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}

    def vec(self, text):
        tf = Counter(_toks(text))
        v = {w: c * self.idf.get(w, 1.0) for w, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {w: x / norm for w, x in v.items()}

    def cos(self, a, b):
        va, vb = self.vec(a), self.vec(b)
        return sum(x * vb.get(w, 0.0) for w, x in va.items())


_TFIDF: Tfidf | None = None


def set_corpus(profiles: list[Profile]):
    global _TFIDF
    _TFIDF = Tfidf([" ".join(u.text for u in p.units) for p in profiles])


def _sim(a, b):
    global _TFIDF
    if _TFIDF is None:
        _TFIDF = Tfidf([a, b])
    return _TFIDF.cos(a, b)


# ---------------------------------------------------------------- feature extraction
def _unit_has(onto, text, groups):
    return all(any(onto.has(text, c) for c in g) for g in groups)


def _job_texts(p: Profile) -> dict[int, list[Unit]]:
    jobs: dict[int, list[Unit]] = {}
    for u in p.job_units():
        jobs.setdefault(u.job_idx, []).append(u)
    return jobs


def extract(p: Profile, req: Requirement) -> tuple[dict, list[dict]]:
    """Feature dict + candidate evidence (best first)."""
    onto = get_ontology()
    groups = req.groups or [[]]
    expansion = " ".join(a for g in groups for c in g for a in onto.aliases(c)) + " " + req.label
    jobs = _job_texts(p)
    f = {k: 0.0 for k in FEATURES}
    f["bias"] = 1.0
    f["no_jobs"] = 0.0 if jobs else 1.0
    exact_jobs, ev = [], []
    for j, units in jobs.items():
        text = " ".join(u.text for u in units)
        if _unit_has(onto, text, groups):
            exact_jobs.append((j, units))
    recent_valid = [(j, us) for j, us in exact_jobs if us[0].dates_valid and is_recent(us[0])]
    f["exact_recent_job"] = 1.0 if recent_valid else 0.0
    f["exact_any_job"] = 1.0 if exact_jobs else 0.0
    f["exact_only_invalid_dates"] = 1.0 if exact_jobs and all(not us[0].dates_valid for _, us in exact_jobs) else 0.0
    f["n_jobs_recent"] = min(len(recent_valid), 3) / 3
    f["months_recent"] = min(sum(us[0].months for _, us in recent_valid), 60) / 60
    ends = [us[0].end_idx for _, us in exact_jobs if us[0].end_idx is not None]
    f["years_since_last"] = min(max((AS_OF_IDX - max(ends)) / 12, 0), 15) / 15 if ends else 1.0
    # sentences inside matching jobs that actually mention a skill of the requirement
    best_sents: list[Unit] = []
    for j, us in (recent_valid or exact_jobs):
        for u in us:
            if any(onto.has(u.text, c) for g in groups for c in g):
                best_sents.append(u)
    if best_sents:
        depths = [onto.depth(u.text) for u in best_sents]
        f["depth_strong"] = min(max(d[0] for d in depths), 2) / 2
        f["depth_weak"] = 1.0 if all(d[1] > 0 for d in depths) else 0.0
        titles = {u.job_idx: u.text for us in jobs.values() for u in us if u.source == "job_title"}
        f["client_ctx"] = 1.0 if all(CLIENT_RX.search(u.text) or CLIENT_RX.search(titles.get(u.job_idx, "")) or re.search(r"android|ios|mobile|frontend|ui engineer", titles.get(u.job_idx, ""), re.I)
                                     for u in best_sents if u.source == "job_desc") and any(u.source == "job_desc" for u in best_sents) else 0.0
        f["maintenance_only"] = 1.0 if all(MAINT_RX.search(u.text) for u in best_sents if u.source == "job_desc") and any(u.source == "job_desc" for u in best_sents) else 0.0
        f["title_only"] = 1.0 if all(u.source == "job_title" for u in best_sents) else 0.0
        best_sents.sort(key=lambda u: (u.source != "job_desc", -(u.end_idx or 0), -onto.depth(u.text)[0]))
        ev = [{"path": u.path, "quote": u.text} for u in best_sents[:2]]
    claims = [u for u in p.units if u.source in ("skills", "summary", "title") and any(onto.has(u.text, c) for g in groups for c in g)]
    # FIX (failure story): a multi-part requirement (e.g. low-latency AND trading) is only "claimed"
    # if EVERY part is mentioned somewhere and at least one part appears only in claims. Before the
    # fix, any single part in the skills list made the whole requirement "unknown".
    claim_text = " ".join(u.text for u in claims)
    job_text_all = " ".join(u.text for us in jobs.values() for u in us)
    covered = all(any(onto.has(claim_text, c) or onto.has(job_text_all, c) for c in g) for g in groups)
    f["claim_only"] = 1.0 if claims and covered and not exact_jobs else 0.0
    if not ev and claims:
        ev = [{"path": u.path, "quote": u.text, "kind": "claim_only"} for u in claims[:2]]
    if not exact_jobs:
        adj = {a for g in groups for c in g for a in onto.adjacent(c)}
        adj_units = [u for us in jobs.values() for u in us if is_recent(u) and any(onto.has(u.text, a) for a in adj)]
        if adj_units:
            f["adjacent_only_recent"] = 1.0
            if not ev:
                ev = [{"path": u.path, "quote": u.text, "kind": "adjacent_only"} for u in adj_units[:1]]
    recent_text = " ".join(u.text for us in jobs.values() for u in us if is_recent(u))
    f["semantic_sim"] = _sim(expansion, recent_text) if recent_text else 0.0
    return f, ev


# ---------------------------------------------------------------- deterministic rules
def assess_structured(p: Profile, req: Requirement) -> Verdict:
    if req.kind == "years":
        if p.years is None:
            why = "job dates are contradictory" if p.years_status == "contradictory" else "no years field and no datable jobs"
            return Verdict(req.id, req.label, "unknown", 0.9, [], f"Years unknown: {why}.", "rule")
        src = {"path": "years_experience", "quote": str(p.raw.get("years_experience"))} if p.years_status in ("ok", "from_field") \
            else {"path": "jobs[*].start/end", "quote": f"{p.years_jobs} years from merged job dates", "kind": "computed"}
        ok = p.years >= (req.min_years or 0)
        note = f"{p.years} yrs"
        if ok and req.hard_cap and req.max_years and p.years > req.max_years:
            return Verdict(req.id, req.label, "not_met", 0.95, [src], f"{p.years} yrs exceeds the approved hard cap of {req.max_years:g}", "rule")
        if ok and req.max_years and p.years > req.max_years:
            note += f" (above the soft cap of {req.max_years:g})"
        if p.years_status == "from_jobs" and p.years_field is not None:
            note += f"; profile claims {p.years_field:g}, job history used"
        return Verdict(req.id, req.label, "met" if ok else "not_met", 0.95, [src], note, "rule")
    if req.kind == "location":
        if not p.city:
            return Verdict(req.id, req.label, "unknown", 0.9, [], "City missing.", "rule")
        ok = p.city in req.cities
        return Verdict(req.id, req.label, "met" if ok else "not_met", 0.95, [{"path": "city", "quote": str(p.raw.get("city"))}],
                       f"City {p.city}" + ("" if ok else f" not in {req.cities}"), "rule")
    if req.kind == "company_kind":
        hits = []
        for i, j in enumerate(p.raw.get("jobs") or []):
            comp = str((j or {}).get("company", "")) if isinstance(j, dict) else ""
            desc = str((j or {}).get("description", "")) if isinstance(j, dict) else ""
            if req.company_kind == "startup" and re.search(r"start-?up|from scratch|founding", comp + " " + desc, re.I):
                hits.append({"path": f"jobs[{i}].company", "quote": comp})
            if req.company_kind == "product" and comp and not re.search(r"consult|services|solutions|global|infotech|outsourc", comp, re.I):
                hits.append({"path": f"jobs[{i}].company", "quote": comp})
        return Verdict(req.id, req.label, "met" if hits else "not_met", 0.6, hits[:2], "company-name heuristic", "rule")
    return Verdict(req.id, req.label, "unknown", 0.3, [], "free-text requirement: no reliable signal", "rule")


# ---------------------------------------------------------------- model
def _softmax(z):
    m = max(z)
    e = [math.exp(x - m) for x in z]
    s = sum(e)
    return [x / s for x in e]


class EvidenceModel:
    def __init__(self, path: Path = MODEL_PATH):
        self.w = None
        if path.exists():
            d = json.loads(path.read_text())
            assert d["features"] == FEATURES, "model features out of date; run scripts/train_scorer.py"
            self.w = d["coef"]          # [class][feature]
            self.ambiguous_below = d.get("ambiguous_below", 0.6)

    def proba(self, f: dict) -> list[float]:
        x = [f[k] for k in FEATURES]
        return _softmax([sum(wi * xi for wi, xi in zip(row, x)) for row in self.w])


_MODEL: EvidenceModel | None = None


def get_model() -> EvidenceModel:
    global _MODEL
    if _MODEL is None:
        _MODEL = EvidenceModel()
    return _MODEL


def assess_skill(p: Profile, req: Requirement) -> Verdict:
    f, ev = extract(p, req)
    m = get_model()
    if m.w is None:
        return heuristic_verdict(p, req, f, ev)
    pr = m.proba(f)
    k = max(range(3), key=lambda i: pr[i])
    verdict = CLASSES[k]
    reason = _explain(f, verdict)
    if req.context == "backend" and f["client_ctx"] and verdict == "met":
        # hard constraint from the brief: client-side evidence cannot satisfy a backend requirement
        return Verdict(req.id, req.label, "not_met", 0.9, ev, "not_met: evidence is client-side/mobile but the brief asks for backend", "rule-overlay", f)
    return Verdict(req.id, req.label, verdict, round(pr[k], 3), ev if verdict != "not_met" or ev else [], reason, "model", f)


def heuristic_verdict(p, req, f, ev) -> Verdict:
    """Hand rules that mirror the rubric. Used only if no trained model exists."""
    if f["no_jobs"]:
        v = "unknown"
    elif f["exact_recent_job"] and not f["depth_weak"] and not (f["client_ctx"] and req.context == "backend"):
        v = "met"
    elif f["exact_only_invalid_dates"] or f["claim_only"]:
        v = "unknown"
    else:
        v = "not_met"
    return Verdict(req.id, req.label, v, 0.6, ev, _explain(f, v), "heuristic", f)


def _explain(f, v):
    bits = []
    if f["exact_recent_job"]:
        bits.append("used in a recent job")
    elif f["exact_any_job"]:
        bits.append("only in older jobs" if not f["exact_only_invalid_dates"] else "only in a job with contradictory dates")
    if f["claim_only"]:
        bits.append("only claimed in skills/summary, not shown in any job")
    if f["adjacent_only_recent"]:
        bits.append("only an adjacent skill is present")
    if f["depth_weak"]:
        bits.append("hedged wording (familiar/exposure/-like)")
    if f["client_ctx"]:
        bits.append("client-side/mobile context")
    if f["maintenance_only"]:
        bits.append("maintenance work only")
    if f["no_jobs"]:
        bits.append("no job history")
    return f"{v}: " + ("; ".join(bits) if bits else "no supporting evidence in job history")


def assess(p: Profile, req: Requirement) -> Verdict:
    if req.kind == "skill":
        return assess_skill(p, req)
    return assess_structured(p, req)


# ---------------------------------------------------------------- baseline
def baseline_assess(p: Profile, req: Requirement) -> Verdict:
    """Keyword-anywhere baseline: naive substring search over the whole raw profile."""
    if req.kind != "skill":
        return assess_structured(p, req)
    raw = json.dumps(p.raw).lower()
    onto = get_ontology()
    if len(raw) < 40:
        return Verdict(req.id, req.label, "unknown", 0.5, [], "empty profile", "baseline")
    ok = all(any(any(a in raw for a in onto.aliases(c)) for c in g) for g in req.groups)
    return Verdict(req.id, req.label, "met" if ok else "not_met", 0.5, [], "keyword anywhere", "baseline")
