"""Skill ontology: canonical skills, aliases (= same skill) and adjacency (= related, may transfer)."""
from __future__ import annotations

import json
import re
from functools import lru_cache

from .config import DATA_DIR


def _alias_pattern(alias: str) -> re.Pattern:
    # Boundaries that work for "c++", "c#", ".net", "node.js", "k8s"
    return re.compile(r"(?<![a-z0-9])" + re.escape(alias.lower()) + r"(?![a-z0-9+#])")


class Ontology:
    def __init__(self, raw: dict):
        self.raw = raw
        self.skills: dict[str, dict] = raw["skills"]
        self.cities: dict[str, list[str]] = raw["cities"]
        self.depth_strong = [w.lower() for w in raw.get("depth_strong", [])]
        self.depth_weak = [w.lower() for w in raw.get("depth_weak", [])]
        self._pats = {
            canon: [(_alias_pattern(a), a) for a in sorted(set(spec["aliases"]), key=len, reverse=True)]
            for canon, spec in self.skills.items()
        }
        self._not = {canon: [_alias_pattern(a) for a in spec.get("not", [])] for canon, spec in self.skills.items()}
        self._city_pats = {c: [_alias_pattern(a) for a in al] for c, al in self.cities.items()}

    # --- skills -------------------------------------------------------------------------
    def find(self, text: str) -> dict[str, str]:
        """Return {canonical_skill: matched_alias} for every skill mentioned in text (exact/alias only)."""
        out = {}
        for canon in self._pats:
            a = self.has(text, canon)
            if a:
                out[canon] = a
        return out

    def has(self, text: str, canon: str) -> str | None:
        t = (text or "").lower()
        if canon.startswith("term:"):            # a skill the ontology doesn't know: match it literally
            term = canon[5:]
            for m in _alias_pattern(term).finditer(t):
                if re.match(r"\s*-?\s*like\b", t[m.end(): m.end() + 6]):
                    continue
                return term
            return None
        for np in self._not.get(canon, []):
            t = np.sub(" ", t)
        for pat, alias in self._pats.get(canon, []):
            for m in pat.finditer(t):
                # "Kafka-like event bus" is not Kafka
                if re.match(r"\s*-?\s*like\b", t[m.end(): m.end() + 6]):
                    continue
                return alias
        return None

    def aliases(self, canon: str) -> list[str]:
        if canon.startswith("term:"):
            return [canon[5:]]
        spec = self.skills.get(canon, {})
        return list(dict.fromkeys(spec.get("aliases", [])))

    def adjacent(self, canon: str) -> list[str]:
        if canon.startswith("term:"):
            return []
        return list(self.skills.get(canon, {}).get("adjacent", []))

    def canonical(self, term: str) -> str | None:
        term = (term or "").strip().lower()
        if term in self.skills:
            return term
        f = self.find(term)
        return next(iter(f)) if len(f) == 1 else (next(iter(f)) if f else None)

    # --- cities -------------------------------------------------------------------------
    def city(self, text: str | None) -> str | None:
        if not text:
            return None
        t = text.lower()
        for c, pats in self._city_pats.items():
            if any(p.search(t) for p in pats):
                return c
        return t.strip() or None

    def find_cities(self, text: str) -> list[str]:
        t = (text or "").lower()
        return [c for c, pats in self._city_pats.items() if any(p.search(t) for p in pats)]

    # --- depth --------------------------------------------------------------------------
    def depth(self, sentence: str) -> tuple[int, int]:
        s = (sentence or "").lower()
        strong = sum(1 for w in self.depth_strong if re.search(r"\b" + re.escape(w) + r"\b", s))
        weak = sum(1 for w in self.depth_weak if w in s)
        return strong, weak


@lru_cache(maxsize=1)
def get_ontology() -> Ontology:
    return Ontology(json.loads((DATA_DIR / "skills_ontology.json").read_text()))
