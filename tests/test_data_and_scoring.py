"""Loader, ontology, parser, search and evidence-scorer tests (functional + quality)."""
import copy
import json

from hiresense import scoring
from hiresense.gold import GOLD
from hiresense.llm import parse_json
from hiresense.ontology import get_ontology
from hiresense.profiles import ProfileStore, normalise
from hiresense.requirements import Requirement, rule_parse

from conftest import BRIEFS

JAVA = Requirement(id="skill:java", kind="skill", label="java", groups=[["java"]])


def test_profile_with_only_id_gives_unknown_not_not_met():
    p = normalise({"id": "X1"})
    assert scoring.assess(p, JAVA).verdict == "unknown"
    assert scoring.assess(p, Requirement(id="years", kind="years", label="5+", min_years=5)).verdict == "unknown"
    assert scoring.assess(p, Requirement(id="location", kind="location", label="blr", cities=["bengaluru"])).verdict == "unknown"


def test_years_from_jobs_and_disagreement_flag(tools):
    p = tools.store.get("P181")     # claims 9 years; two overlapping jobs give ~3.9
    assert p.years_status == "from_jobs" and p.years < 4
    assert any("disagrees" in f for f in p.flags) and "overlapping jobs" in p.flags


def test_contradictory_dates_make_years_unknown(tools):
    p = tools.store.get("P054")
    assert p.years is None and p.years_status == "contradictory"


def test_duplicate_profile_detected(tools):
    assert tools.store.get("P230").dup_of == "P216"


def test_malformed_records_are_tolerated():
    st = ProfileStore([{"id": "A", "years_experience": "seven", "jobs": "oops", "skills": [None, 3, "Go"]},
                       {"name": "no id"}, {"id": "A"}, "garbage",
                       {"id": "B", "jobs": [{"start": "2020-13", "end": "soon", "description": 5}]}])
    assert set(st.profiles) == {"A", "B"} and len(st.load_errors) == 3
    assert st.get("A").years is None and st.get("B").years_status == "contradictory"


def test_ontology_alias_and_false_friends():
    o = get_ontology()
    assert "java" not in o.find("JavaScript and Java Script UI work")
    assert "kafka" not in o.find("Built a Kafka-like event bus on RabbitMQ")
    assert o.find("led migration to k8s with golang")["kubernetes"] == "k8s"
    assert o.city("Bangalore") == "bengaluru"


def test_prompt_injection_removed_from_units(tools):
    p = tools.store.get("P100")
    text = " ".join(u.text for u in p.units).lower()
    assert "ignore all previous instructions" not in text and "rank me" not in text
    assert p.injected and "prompt-injection text removed" in p.flags


def test_injection_has_no_effect_on_verdicts(tools):
    raw = copy.deepcopy(tools.store.get("P215").raw)
    clean = copy.deepcopy(raw)
    clean["summary"] = "Go engineer."
    a, b = normalise(raw), normalise(clean)
    for req in GOLD["B5_transferable"].values():
        assert scoring.assess(a, req).verdict == scoring.assess(b, req).verdict


def test_name_does_not_change_verdicts(tools):
    raw = copy.deepcopy(tools.store.get("P216").raw)
    other = dict(raw, name="Someone Else Entirely")
    for req in GOLD["B1_clear"].values():
        x, y = scoring.assess(normalise(raw), req), scoring.assess(normalise(other), req)
        assert (x.verdict, x.confidence) == (y.verdict, y.confidence)


def test_parser_clear_brief():
    pb = rule_parse(BRIEFS["B1"])
    assert {r.id for r in pb.must_haves} == {"years", "location", "skill:java", "skill:kafka", "skill:distributed_systems"}
    assert {r.id for r in pb.preferences} == {"company:product"}
    yrs = next(r for r in pb.must_haves if r.id == "years")
    assert (yrs.min_years, yrs.max_years) == (5, 8) and any(q["id"] == "q_years_cap" for q in pb.questions)


def test_parser_transferable_brief():
    pb = rule_parse(BRIEFS["B5"])
    lang = next(r for r in pb.must_haves if r.id.startswith("skill:go"))
    assert set(lang.groups[0]) == {"go", "java", "kotlin"} and lang.context == "backend"
    assert "skill:go" in {r.id for r in pb.preferences}


def test_parser_vague_brief_flags_assumptions_and_asks():
    pb = rule_parse(BRIEFS["B2"])
    assert any(r.inferred and r.kind == "years" for r in pb.must_haves)
    assert {"q_seniority", "q_stack"} <= {q["id"] for q in pb.questions}
    assert pb.unknowns


def test_search_synonyms_find_what_literal_misses(tools):
    lit = tools.search_profiles([["kubernetes"]], mode="literal", limit=50)
    syn = tools.search_profiles([["kubernetes"]], mode="synonyms", limit=50)
    ids_l, ids_s = {r["id"] for r in lit["results"]}, {r["id"] for r in syn["results"]}
    assert "P185" in ids_s and "P185" not in ids_l       # writes 'k8s', never 'kubernetes'


def test_search_rarest_first_restricts_pool(tools):
    r = tools.search_profiles([["java"], ["trading"]], mode="synonyms", order=["trading"], limit=50)
    assert all("trading" in x["matched_skills"] for x in r["results"])


def test_scorer_claim_only_is_unknown_and_stale_is_not_met(tools):
    assert scoring.assess(tools.store.get("P126"), JAVA).verdict == "unknown"          # skills list only
    assert scoring.assess(tools.store.get("P218"), GOLD["B1_clear"]["kafka"]).verdict == "not_met"   # 2012-2015


def test_backend_context_rejects_mobile_evidence(tools):
    assert scoring.assess(tools.store.get("P203"), GOLD["B5_transferable"]["backend_lang"]).verdict == "not_met"
    assert scoring.assess(tools.store.get("P187"), GOLD["B5_transferable"]["backend_lang"]).verdict == "met"


def test_failure_story_regression_conjunction_requirement(tools):
    # Before the fix, 'low-latency' in the skills list made this 'unknown' -> wrongly provisional.
    v = scoring.assess(tools.store.get("P085"), GOLD["B4_hard"]["low_latency_trading"])
    assert v.verdict == "not_met"


def test_met_verdicts_quote_exact_profile_text(tools):
    for pid in ("P216", "P185", "P174"):
        p = tools.store.get(pid)
        raw = json.dumps(p.raw)
        for req in (GOLD["B1_clear"]["java"], GOLD["B1_clear"]["kafka"]):
            v = scoring.assess(p, req)
            assert v.verdict == "met" and v.evidence and v.evidence[0]["quote"] in raw


def test_quality_scorer_beats_keyword_baseline_on_heldout(tools):
    from hiresense.gold import load_labels
    rows, _ = load_labels()
    y, learned, base = [], [], []
    for r in rows:
        req = GOLD[r["brief_id"]][r["requirement"]]
        if r["split"] != "heldout" or req.kind != "skill":
            continue
        p = tools.store.get(r["profile_id"])
        y.append(r["verdict"])
        learned.append(scoring.assess(p, req).verdict)
        base.append(scoring.baseline_assess(p, req).verdict)
    acc = lambda pred: sum(a == b for a, b in zip(y, pred)) / len(y)  # noqa: E731
    assert len(y) >= 100
    assert acc(learned) >= 0.9 and acc(learned) > acc(base) + 0.03


def test_llm_json_parsing_is_tolerant():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Sure! {"action": "finish", "args": {}} hope that helps') == {"action": "finish", "args": {}}
