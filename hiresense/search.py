"""BM25 retrieval over profiles, with three query modes the agent can switch between:

  literal   - the words of the brief, as written (cheap, misses k8s / golang / C++ / feature store)
  synonyms  - ontology-normalised skill tokens (k8s == kubernetes, golang == go ...)
  adjacent  - synonyms + adjacent skills at half weight (RabbitMQ for Kafka, Kotlin for Java ...)

`order` = staged retrieval: only profiles that mention the first skill group are ranked (used by the
agent for rarest-must-have-first search). Filters are soft: unknown city/years always pass.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .ontology import get_ontology
from .profiles import Profile, ProfileStore

_TOK = re.compile(r"[a-z0-9]+")


class Index:
    def __init__(self, store: ProfileStore):
        self.store = store
        onto = get_ontology()
        self.raw: dict[str, Counter] = {}
        self.text: dict[str, str] = {}
        self.canon: dict[str, Counter] = {}
        for pid, p in store.profiles.items():
            text = " ".join(u.text for u in p.units)
            self.raw[pid] = Counter(_TOK.findall(text.lower()))
            self.text[pid] = " ".join(u.text for u in p.units if u.source in ("job_desc", "job_title")).lower() + " || " + \
                " ".join(u.text for u in p.units if u.source not in ("job_desc", "job_title")).lower()
            c = Counter()
            for u in p.units:
                w = 1.0 if u.source in ("job_desc", "job_title") else 0.5   # claims count less
                for s in onto.find(u.text):
                    c[s] += w
            self.canon[pid] = c
        self.N = len(store.profiles) or 1
        self.df_raw = Counter(t for c in self.raw.values() for t in c)
        self.df_canon = Counter(t for c in self.canon.values() for t in c)
        self.avg_raw = sum(sum(c.values()) for c in self.raw.values()) / self.N
        self.avg_canon = sum(sum(c.values()) for c in self.canon.values()) / self.N or 1.0

    def _bm25(self, tf: Counter, df: Counter, avg: float, terms: dict[str, float], k1=1.2, b=0.75):
        dl = sum(tf.values()) or 1.0
        s = 0.0
        for t, w in terms.items():
            f = tf.get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (self.N - df[t] + 0.5) / (df[t] + 0.5))
            s += w * idf * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / avg))
        return s

    def _term_tf(self, pid, term):
        onto = get_ontology()
        jobs, _, claims = self.text[pid].partition(" || ")
        return (1.0 if onto.has(jobs, term) else 0.0) + (0.5 if onto.has(claims, term) else 0.0)

    def skill_doc_freq(self, skills: list[str]) -> dict[str, int]:
        return {s: (sum(1 for pid in self.text if self._term_tf(pid, s)) if s.startswith("term:") else self.df_canon.get(s, 0)) for s in skills}

    def search(self, skill_groups: list[list[str]], mode: str = "synonyms", order: list[str] | None = None,
               cities: list[str] | None = None, min_years: float | None = None, limit: int = 15,
               exclude: list[str] | None = None) -> dict:
        onto = get_ontology()
        skills = [s for g in skill_groups for s in g]
        terms_lit = [s for s in skills if s.startswith("term:")]
        skills_onto = [s for s in skills if not s.startswith("term:")]
        tdf = {t: max(1, self.skill_doc_freq([t])[t]) for t in terms_lit}

        def term_score(pid):
            return sum(math.log(1 + self.N / tdf[t]) * self._term_tf(pid, t) for t in terms_lit)
        if mode == "literal":
            terms = {}
            for s in skills_onto:
                for w in _TOK.findall(s.replace("_", " ")):
                    terms[w] = 1.0
            scorer = lambda pid: self._bm25(self.raw[pid], self.df_raw, self.avg_raw, terms) + term_score(pid)  # noqa: E731
        else:
            terms = {s: 1.0 for s in skills_onto}
            if mode == "adjacent":
                for s in skills_onto:
                    for a in onto.adjacent(s):
                        terms.setdefault(a, 0.5)
            scorer = lambda pid: self._bm25(self.canon[pid], self.df_canon, self.avg_canon, terms) + term_score(pid)  # noqa: E731
        pool = list(self.store.profiles)
        exclude = set(exclude or [])
        if order:
            first = [order[0]] + ([a for a in onto.adjacent(order[0])] if mode == "adjacent" else [])
            pool = [pid for pid in pool if any((self._term_tf(pid, s) if s.startswith("term:") else self.canon[pid].get(s)) for s in first)]
        filtered_out = 0
        res = []
        for pid in pool:
            p: Profile = self.store.profiles[pid]
            if pid in exclude or p.dup_of:
                continue
            if cities and p.city and p.city not in cities:
                filtered_out += 1
                continue
            if min_years and p.years is not None and p.years < min_years:
                filtered_out += 1
                continue
            sc = scorer(pid)
            if sc <= 0 and (p.units or not skills):
                continue
            res.append((sc, pid))
        res.sort(key=lambda t: (-t[0], t[1]))
        out = []
        for sc, pid in res[:limit]:
            p = self.store.profiles[pid]
            matched = sorted(s for s in skills if (self._term_tf(pid, s) if s.startswith("term:") else self.canon[pid].get(s)))
            out.append({"id": pid, "title": p.title, "city": p.city, "years": p.years, "score": round(sc, 3),
                        "matched_skills": matched, "flags": p.flags[:3]})
        return {"results": out, "total_matches": len(res), "filtered_out": filtered_out, "mode": mode,
                "order": order or [], "skill_doc_freq": self.skill_doc_freq(skills)}
