"""Requirement model + brief understanding.

A brief becomes:  must_haves, preferences, inferred (assumptions we made), unknowns, questions.
Two parsers produce the same schema:
  * rule_parse  - deterministic, uses the ontology (works offline, used as fallback)
  * llm_parse   - asks the LLM for JSON, then validates + normalises every skill via the ontology
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from .ontology import get_ontology


@dataclass
class Requirement:
    id: str
    kind: str                       # skill | years | location | company_kind | text
    label: str
    must: bool = True
    groups: list[list[str]] = field(default_factory=list)   # skill: every group satisfied, any skill within a group
    min_years: float | None = None
    max_years: float | None = None  # soft upper bound (ranking penalty, never exclusion)
    cities: list[str] = field(default_factory=list)
    company_kind: str | None = None # product | startup
    hard_cap: bool = False          # years: upper bound becomes hard after recruiter approval
    context: str | None = None      # e.g. "backend": client-side (mobile/UI) evidence does not count
    inferred: bool = False
    source: str = ""                # the brief text that produced it

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class ParsedBrief:
    text: str
    must_haves: list[Requirement]
    preferences: list[Requirement]
    inferred: list[str]
    unknowns: list[str]
    questions: list[dict]
    parser: str = "rules"

    def to_dict(self):
        return {"text": self.text, "parser": self.parser,
                "must_haves": [r.to_dict() for r in self.must_haves],
                "preferences": [r.to_dict() for r in self.preferences],
                "inferred": self.inferred, "unknowns": self.unknowns, "questions": self.questions}

    @classmethod
    def from_dict(cls, d):
        return cls(text=d["text"], parser=d.get("parser", "rules"),
                   must_haves=[Requirement.from_dict(r) for r in d["must_haves"]],
                   preferences=[Requirement.from_dict(r) for r in d["preferences"]],
                   inferred=d.get("inferred", []), unknowns=d.get("unknowns", []), questions=d.get("questions", []))


PREF_RX = re.compile(r"\b(prefer|preferably|preferred|nice to have|nice-to-have|a plus|is a plus|bonus|ideally|good to have)\b", re.I)
MUST_RX = re.compile(r"\b(must|required|requires|need|needs|mandatory|strong|hands-on|essential)\b", re.I)
TRANSFER_RX = re.compile(r"\b(can switch|switch to|transferable|willing to learn|can learn|are welcome|open to)\b", re.I)
VAGUE_RX = re.compile(r"\b(strong|senior|rockstar|ninja|great|good|solid|person|someone)\b", re.I)
ONSITE_RX = re.compile(r"\b(on-?site|in office|in-office)\b", re.I)


GENERIC = set("""senior junior lead staff principal head chief backend back-end frontend front-end full stack fullstack full-stack
engineer engineers developer developers consultant consultants architect architects manager managers analyst analysts scientist
scientists designer designers intern interns specialist administrator admin sre devops must need needs we our the a an and or with
strong hands hands-on nice bonus required preferred remote hybrid onsite on-site india years year experience experienced platform
platforms team teams product products startup startups role looking seeking hiring good great excellent plus ideally is are for in
of to at who can will be have has knowledge skills skill expert expertise proficient proficiency person someone engineering
development software systems system services service applications application web migration migrations consulting company
companies client clients domain within india's must-have nice-to-have also only not no any some this that these those you your
january february march april may june july august september october november december it its as by from via using use work
working build building built design designing owner ownership candidate candidates ideal mid-level mid entry-level level""".split())
_TERM_RX = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#./-]*[A-Za-z0-9+#]|[A-Z]")


def unknown_terms(clause: str, onto) -> dict[str, str]:
    """Tech terms the ontology doesn't know (Salesforce, Apex, LWC, S/4HANA ...), as {'term:x': 'X'}.
    Heuristic: capitalised words, acronyms or tokens with digits/+/#/slash, minus generic role words,
    cities, years and anything the ontology already matched."""
    t = clause
    for canon in onto.find(clause):
        for alias in sorted(onto.aliases(canon), key=len, reverse=True):
            t = re.sub(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9+#])", " ", t, flags=re.I)
    for city, als in onto.cities.items():
        for a in als:
            t = re.sub(r"\b" + re.escape(a) + r"\b", " ", t, flags=re.I)
    t = re.sub(r"\d+\s*(?:-|–|to)?\s*\d*\s*\+?\s*years?", " ", t, flags=re.I)
    out = {}
    for tok in _TERM_RX.findall(t):
        low = tok.lower().strip(".-/")
        if len(low) < 2 or low in GENERIC or low.isdigit():
            continue
        looks_tech = tok[0].isupper() or tok.isupper() or re.search(r"[\d+#/]", tok)
        if looks_tech:
            out[f"term:{low}"] = tok.strip(".")
    return out


def display(canon: str, raw: dict | None = None) -> str:
    return (raw or {}).get(canon) or (canon[5:] if canon.startswith("term:") else canon)


def _req_id(groups):
    return "skill:" + "+".join("|".join(g) for g in groups)


def rule_parse(text: str) -> ParsedBrief:
    onto = get_ontology()
    musts: dict[str, Requirement] = {}
    prefs: dict[str, Requirement] = {}
    inferred, unknowns, questions = [], [], []
    low = text.lower()

    # --- years ---------------------------------------------------------------------------
    m = re.search(r"(\d+)\s*(?:-|–|to)\s*(\d+)\s*(?:\+\s*)?years?", low)
    m2 = re.search(r"(\d+)\s*\+\s*years?|(?:at least|minimum of|min\.?)\s*(\d+)\s*years?", low)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        musts["years"] = Requirement(id="years", kind="years", label=f"{int(lo)}+ years (soft cap {int(hi)})", min_years=lo, max_years=hi, source=m.group(0))
        questions.append({"id": "q_years_cap", "question": f"Is {int(hi)} years a hard upper limit, or can strong people with more experience be considered?",
                          "affects": "years", "why": "Brief gives a range; we treat the upper bound as soft so experienced people aren't silently dropped."})
    elif m2:
        lo = float(m2.group(1) or m2.group(2))
        musts["years"] = Requirement(id="years", kind="years", label=f"{int(lo)}+ years", min_years=lo, source=m2.group(0))

    # --- location ------------------------------------------------------------------------
    cities = onto.find_cities(text)
    if cities:
        loc_pref = False
        for sent in re.split(r"(?<=[.;])\s+", text):
            for cl in re.split(r",\s*", sent):
                if onto.find_cities(cl) and PREF_RX.search(cl):
                    loc_pref = True
        r = Requirement(id="location", kind="location", label="location: " + " or ".join(cities), cities=cities, must=not loc_pref, source=", ".join(cities))
        (prefs if loc_pref else musts)["location"] = r
        if "remote" not in cities:
            questions.append({"id": "q_relocation", "question": f"Should candidates outside {', '.join(c.title() for c in cities)} who are willing to relocate be considered?",
                              "affects": "location", "why": "Location is treated as a must-have; people elsewhere are excluded."})

    # --- skills, clause by clause --------------------------------------------------------
    term_names: dict[str, str] = {}
    sentences = [s for s in re.split(r"(?<=[.;])\s+", text) if s.strip()]
    for si, sent in enumerate(sentences):
        sent_marker = "pref" if re.match(r"\s*(nice to have|bonus|good to have|preferred|ideally)", sent, re.I) else \
                      ("must" if re.match(r"\s*(must|required|need)", sent, re.I) else None)
        transfer = bool(TRANSFER_RX.search(sent))
        clauses = re.split(r",\s*(?![^()]*\))", sent)
        sent_skill_groups: list[list[str]] = []
        pref_in_sent: list[str] = []
        for cl in clauses:
            found = onto.find(cl)
            found.pop("leadership", None) if not re.search(r"\b(lead|led|leader|manag|mentor)", cl, re.I) else None
            extra = unknown_terms(cl, onto)
            for k, v in extra.items():
                found[k] = v
                term_names[k] = v
            if not found:
                continue
            strength = "pref" if PREF_RX.search(cl) else ("must" if MUST_RX.search(cl) else (sent_marker or "default"))
            # 'X or Y' -> one any-of group, otherwise one requirement per skill
            order = sorted(found, key=lambda c: cl.lower().find(found[c].lower()))
            groups, cur = [], [order[0]]
            for a, b in zip(order, order[1:]):
                between = cl.lower()[cl.lower().find(found[a].lower()) + len(found[a]): cl.lower().find(found[b].lower())]
                if re.search(r"\bor\b", between):
                    cur.append(b)
                else:
                    groups.append(cur)
                    cur = [b]
            groups.append(cur)
            for g in groups:
                g = list(dict.fromkeys(g))
                if strength == "pref":
                    pref_in_sent += g
                    for c in g:
                        prefs.setdefault(f"skill:{c}", Requirement(id=f"skill:{c}", kind="skill", label=display(c, term_names), must=False, groups=[[c]], source=cl.strip()))
                else:
                    sent_skill_groups.append(g)
                    rid = _req_id([g])
                    if rid not in musts:
                        musts[rid] = Requirement(id=rid, kind="skill", label=" or ".join(display(c, term_names) for c in g), groups=[g], source=cl.strip(),
                                                 inferred=(strength == "default" and si > 0))
        if transfer and pref_in_sent:
            # "Go is preferred, but Java/Kotlin engineers who can switch are welcome" -> must: Go|Java|Kotlin
            welcome = [c for g in sent_skill_groups for c in g if c not in pref_in_sent]
            allg = list(dict.fromkeys(pref_in_sent + welcome))
            for g in sent_skill_groups:
                musts.pop(_req_id([g]), None)
            for c in pref_in_sent:
                musts.pop(f"skill:{c}", None)
            rid = _req_id([allg])
            ctx = "backend" if re.search(r"\bback-?end\b", sent, re.I) else None
            musts[rid] = Requirement(id=rid, kind="skill", label=" or ".join(allg) + (" backend" if ctx else "") + " (transferable)", groups=[allg], source=sent.strip(), context=ctx)
            inferred.append(f"Treating {', '.join(welcome)} as acceptable substitutes for {', '.join(pref_in_sent)} (brief says they are welcome); {', '.join(pref_in_sent)} kept as a preference.")
            questions.append({"id": "q_transfer", "question": f"Should engineers with {'/'.join(welcome)} but no {'/'.join(pref_in_sent)} rank below those who already have it, or equally?",
                              "affects": rid, "why": "Transferable skills are accepted; ranking weight is a judgement call."})

    # a skill that is both must and pref (mentioned twice) stays a must
    for rid in list(prefs):
        if rid in musts:
            prefs.pop(rid)

    # --- company kind preferences ------------------------------------------------------
    if re.search(r"product (engineering|company|companies|experience)", low):
        prefs["company:product"] = Requirement(id="company:product", kind="company_kind", label="product-company experience", must=False, company_kind="product", source="product engineering")
    if re.search(r"start-?up", low):
        prefs["company:startup"] = Requirement(id="company:startup", kind="company_kind", label="startup experience", must=False, company_kind="startup", source="startup")

    # --- negative constraints / vagueness --------------------------------------------
    if re.search(r"not looking for (pure )?research", low):
        inferred.append("'Not pure research' -> must show production/serving work, not only papers or prototypes (enforced through the production-skill must-haves).")
    if term_names:
        unknowns.append("Not in the skill list, matched literally (no synonyms or adjacent skills): " + ", ".join(sorted(set(term_names.values()))) + ".")
    skill_musts = [r for r in musts.values() if r.kind == "skill"]
    if VAGUE_RX.search(text) and "years" not in musts:
        musts["years"] = Requirement(id="years", kind="years", label="3+ years (inferred from 'strong')", min_years=3, inferred=True, source="strong")
        inferred.append("'Strong' with no number -> assumed at least 3 years of relevant experience.")
        questions.append({"id": "q_seniority", "question": "What does 'strong' mean here: minimum years of experience, or specific tools (e.g. Spark, Airflow, Kafka)?",
                          "affects": "years", "why": "The brief gives no experience level."})
    if len(skill_musts) <= 1:
        unknowns.append("Tech stack is not specified; any tool counts as evidence for the capability.")
        questions.append({"id": "q_stack", "question": "Which tools or stack should count (e.g. Spark, Airflow, Kafka, dbt), and is cloud experience needed?",
                          "affects": "skills", "why": "Only one concrete capability was named."})
    if not cities:
        unknowns.append("Location not given; location is not used to filter.")
        questions.append({"id": "q_location", "question": "Is there a location or remote constraint?", "affects": "location", "why": "No location in brief."})
    if ONSITE_RX.search(text):
        inferred.append("On-site requirement: 'remote' does not satisfy location.")
    must_list = list(musts.values())
    return ParsedBrief(text=text, must_haves=must_list, preferences=list(prefs.values()),
                       inferred=inferred, unknowns=unknowns, questions=questions[:4], parser="rules")


def requirement_from_llm(d: dict, must: bool) -> Requirement | None:
    """Validate one LLM-proposed requirement and normalise it through the ontology."""
    onto = get_ontology()
    kind = str(d.get("kind", "skill")).lower()
    if kind == "years":
        try:
            lo = float(d.get("min_years"))
        except (TypeError, ValueError):
            return None
        hi = d.get("max_years")
        return Requirement(id="years", kind="years", label=f"{int(lo)}+ years", must=must, min_years=lo,
                           max_years=float(hi) if isinstance(hi, (int, float)) else None, source=str(d.get("source", ""))[:120])
    if kind == "location":
        cities = [c for c in (onto.city(str(x)) for x in d.get("cities", [])) if c in onto.cities]
        return Requirement(id="location", kind="location", label="location: " + " or ".join(cities), cities=cities, must=must) if cities else None
    if kind == "company_kind":
        ck = str(d.get("company_kind", "")).lower()
        return Requirement(id=f"company:{ck}", kind="company_kind", label=f"{ck} experience", must=False, company_kind=ck) if ck in ("product", "startup") else None
    terms = d.get("any_of") or d.get("skills") or []
    canon = [c for c in (onto.canonical(str(t)) for t in terms) if c]
    canon = list(dict.fromkeys(canon))
    if not canon:
        lits = [str(t).strip() for t in terms if str(t).strip()][:4]
        if not lits:
            return None
        canon = [f"term:{t.lower()}" for t in lits]
        return Requirement(id=_req_id([canon]), kind="skill", label=" or ".join(lits), must=must, groups=[canon],
                           source=str(d.get("label", ""))[:120])
    return Requirement(id=_req_id([canon]), kind="skill", label=" or ".join(canon), must=must, groups=[canon], source=str(d.get("label", ""))[:120])
