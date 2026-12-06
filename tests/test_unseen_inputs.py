"""Unseen briefs and profiles: skills the ontology has never heard of must still be required, searched and judged."""
import json

from hiresense import scoring
from hiresense.agent import HireSenseService
from hiresense.config import Budget
from hiresense.llm import MockLLM
from hiresense.profiles import normalise
from hiresense.requirements import rule_parse
from hiresense.state import StateStore
from hiresense.tools import InProcessGateway, Tools

SF = "Salesforce developer with Apex and LWC, 3+ years, Mumbai."
POOL = [
    {"id": "S1", "name": "A", "city": "Mumbai", "years_experience": 5, "skills": ["Salesforce", "Apex", "LWC"],
     "jobs": [{"company": "Cloudco", "title": "Salesforce Developer", "start": "2021-01", "end": None,
               "description": "Built Apex triggers and LWC components for the Salesforce sales cloud; owned the CPQ rollout."}]},
    {"id": "S2", "name": "B", "city": "Mumbai", "years_experience": 6, "skills": ["Salesforce", "Apex", "LWC"],
     "jobs": [{"company": "Shopco", "title": "Java Developer", "start": "2019-01", "end": None, "description": "Built Java microservices for checkout."}]},
    {"id": "S3", "name": "C", "city": "Mumbai", "years_experience": 7,
     "jobs": [{"company": "Bankco", "title": "Backend Engineer", "start": "2018-01", "end": None, "description": "Built Kafka pipelines in Java."}]},
    {"id": "S4", "name": "D", "city": "Pune", "years_experience": 4,
     "jobs": [{"company": "Cloudco", "title": "Salesforce Developer", "start": "2020-01", "end": None,
               "description": "Developed Apex classes and LWC screens on Salesforce."}]},
]


def test_unknown_skills_become_must_haves():
    ids = {r.id for r in rule_parse(SF).must_haves}
    assert {"skill:term:salesforce", "skill:term:apex", "skill:term:lwc", "years", "location"} <= ids
    sap = {r.id for r in rule_parse("Senior SAP ABAP consultant, 6+ years, S/4HANA migration experience required.").must_haves}
    assert {"skill:term:sap", "skill:term:abap", "skill:term:s/4hana"} <= sap
    assert not any(r.id.startswith("skill:term:") for r in rule_parse(
        "Principal engineer for a low-latency trading platform, on-site in Pune. Kernel bypass or FPGA exposure is a bonus.").preferences)


def test_scorer_judges_unknown_skills_from_work_evidence():
    req = next(r for r in rule_parse(SF).must_haves if r.id == "skill:term:apex")
    assert scoring.assess(normalise(POOL[0]), req).verdict == "met"          # in a recent job
    assert scoring.assess(normalise(POOL[1]), req).verdict == "unknown"      # only claimed in skills
    assert scoring.assess(normalise(POOL[2]), req).verdict == "not_met"      # job history, never mentioned


def test_end_to_end_on_unseen_pool(tmp_path):
    f = tmp_path / "profiles.json"
    f.write_text(json.dumps(POOL))
    st = StateStore(tmp_path / "s.db")
    tools = Tools(profiles_path=f, state=st)
    scoring.set_corpus(list(tools.store.profiles.values()))
    b = Budget()
    svc = HireSenseService(InProcessGateway(tools), st, llm_factory=lambda: MockLLM(budget=b), budget=b)
    v = svc.start(SF)
    v = svc.clarify(v["session_id"], {})
    if v["status"] == "AWAITING_RECRUITER":
        v = svc.answer(v["session_id"], "keep")
    assert v["shortlist"] == ["S1"]                 # only the real Salesforce dev in Mumbai
    assert "S2" in v["provisional"]                 # claims Salesforce, no job evidence
    assert "S3" not in v["shortlist"] + v["provisional"] and "S4" not in v["shortlist"]
    scoring.set_corpus(list(Tools().store.profiles.values()))   # restore the default corpus for other tests
