"""Tolerant profile loader + normaliser.

Only `id` is guaranteed. Every other field may be missing or malformed. Missing data becomes
"unknown" downstream, never "not met".
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import AS_OF_IDX, RECENT_CUTOFF_IDX, ym_index
from .ontology import get_ontology
from .sanitize import clean_text, split_sentences


@dataclass
class Unit:
    """One piece of quotable evidence."""
    source: str            # 'job_desc' | 'job_title' | 'summary' | 'skills' | 'title'
    path: str              # JSON path in the original profile, e.g. jobs[0].description
    text: str              # exact text (a sentence) from the profile
    job_idx: int | None = None
    end_idx: int | None = None
    months: int = 0
    dates_valid: bool = True
    company: str = ""


@dataclass
class Profile:
    id: str
    raw: dict
    name: str | None
    title: str | None
    city: str | None          # canonical city or None
    years_field: float | None
    years_jobs: float | None
    years: float | None       # effective years (see rubric rule 5)
    years_status: str         # ok | from_field | from_jobs | contradictory | missing
    has_jobs: bool
    units: list[Unit]
    flags: list[str] = field(default_factory=list)
    injected: list[str] = field(default_factory=list)
    dup_of: str | None = None

    def job_units(self) -> list[Unit]:
        return [u for u in self.units if u.source in ("job_desc", "job_title")]

    def compact(self, max_chars: int = 1400) -> str:
        """Trimmed, injection-free text for LLM context."""
        parts = [f"id={self.id}; title={self.title}; city={self.city}; years={self.years}"]
        for u in self.units:
            if u.source in ("job_desc", "job_title"):
                parts.append(f"[{u.path}] {u.text}")
        s = "\n".join(parts)
        return s[:max_chars]


def _merge_months(intervals: list[tuple[int, int]]) -> int:
    total, cur = 0, None
    for s, e in sorted(intervals):
        if cur and s <= cur[1]:
            cur = (cur[0], max(cur[1], e))
        else:
            if cur:
                total += cur[1] - cur[0]
            cur = (s, e)
    if cur:
        total += cur[1] - cur[0]
    return total


def _num(x: Any) -> float | None:
    try:
        v = float(x)
        return v if 0 <= v <= 60 else None
    except (TypeError, ValueError):
        return None


def normalise(raw: dict) -> Profile:
    onto = get_ontology()
    pid = str(raw.get("id"))
    flags: list[str] = []
    injected: list[str] = []
    units: list[Unit] = []

    def add_text(source, path, text, **kw):
        if not isinstance(text, str) or not text.strip():
            return
        clean, removed = clean_text(text)
        injected.extend(removed)
        for s in split_sentences(clean):
            units.append(Unit(source=source, path=path, text=s, **kw))

    jobs = raw.get("jobs") if isinstance(raw.get("jobs"), list) else []
    intervals, any_invalid = [], False
    for i, j in enumerate(jobs):
        if not isinstance(j, dict):
            flags.append(f"jobs[{i}] malformed")
            continue
        s, e = ym_index(j.get("start")), (AS_OF_IDX if j.get("end") in (None, "", "present") else ym_index(j.get("end")))
        valid = s is not None and e is not None and e >= s and s <= AS_OF_IDX
        if not valid:
            any_invalid = True
            flags.append(f"jobs[{i}] contradictory or missing dates ({j.get('start')} -> {j.get('end')})")
        else:
            intervals.append((s, e))
        months = (e - s) if valid else 0
        kw = dict(job_idx=i, end_idx=e if valid else None, months=months, dates_valid=valid, company=str(j.get("company") or ""))
        if isinstance(j.get("title"), str):
            units.append(Unit(source="job_title", path=f"jobs[{i}].title", text=j["title"], **kw))
        add_text("job_desc", f"jobs[{i}].description", j.get("description"), **kw)

    # overlapping jobs (two full-time roles at once) are worth flagging
    iv = sorted(intervals)
    for a, b in zip(iv, iv[1:]):
        if b[0] < a[1] - 1:
            flags.append("overlapping jobs")
            break

    add_text("summary", "summary", raw.get("summary"))
    if isinstance(raw.get("title"), str):
        units.append(Unit(source="title", path="title", text=raw["title"]))
    skills = raw.get("skills") if isinstance(raw.get("skills"), list) else []
    for k, sk in enumerate(skills):
        if isinstance(sk, str) and sk.strip():
            units.append(Unit(source="skills", path=f"skills[{k}]", text=sk.strip()))

    years_field = _num(raw.get("years_experience"))
    years_jobs = round(_merge_months(intervals) / 12, 1) if intervals else None
    if any_invalid and intervals:
        status, years = "contradictory", None
    elif years_jobs is not None and years_field is not None:
        status, years = ("ok" if abs(years_jobs - years_field) <= 2 else "from_jobs"), years_jobs
        if status == "from_jobs":
            flags.append(f"years_experience={years_field} disagrees with job history ({years_jobs})")
    elif years_jobs is not None:
        status, years = "from_jobs", years_jobs
    elif years_field is not None and not jobs:
        status, years = "from_field", years_field
    elif any_invalid:
        status, years = "contradictory", None
    else:
        status, years = "missing", None

    city_raw = raw.get("city") if isinstance(raw.get("city"), str) else None
    if injected:
        flags.append("prompt-injection text removed")
    for fld in ("name", "title", "city", "years_experience", "skills", "summary", "jobs"):
        if raw.get(fld) in (None, "", []):
            flags.append(f"missing {fld}")
    return Profile(
        id=pid, raw=raw, name=raw.get("name") if isinstance(raw.get("name"), str) else None,
        title=raw.get("title") if isinstance(raw.get("title"), str) else None,
        city=onto.city(city_raw), years_field=years_field, years_jobs=years_jobs, years=years,
        years_status=status, has_jobs=bool(jobs), units=units, flags=flags, injected=injected,
    )


def _signature(p: Profile) -> str | None:
    if not p.name or not p.has_jobs:
        return None
    j0 = p.raw["jobs"][0] if p.raw.get("jobs") else {}
    key = f"{p.name.lower().strip()}|{str(j0.get('company','')).lower()}|{j0.get('start')}"
    return hashlib.sha1(key.encode()).hexdigest()


class ProfileStore:
    def __init__(self, raw_profiles: list[dict]):
        self.profiles: dict[str, Profile] = {}
        self.load_errors: list[str] = []
        seen: dict[str, str] = {}
        for i, r in enumerate(raw_profiles):
            if not isinstance(r, dict) or r.get("id") in (None, ""):
                self.load_errors.append(f"record {i} skipped: no id")
                continue
            if str(r["id"]) in self.profiles:
                self.load_errors.append(f"duplicate id {r['id']} skipped")
                continue
            p = normalise(r)
            sig = _signature(p)
            if sig and sig in seen:
                p.dup_of = seen[sig]
                p.flags.append(f"duplicate of {seen[sig]}")
            elif sig:
                seen[sig] = p.id
            self.profiles[p.id] = p

    @classmethod
    def from_file(cls, path: str | Path) -> "ProfileStore":
        data = json.loads(Path(path).read_text())
        if isinstance(data, dict):  # tolerate {"profiles": [...]}
            data = data.get("profiles", [])
        return cls(data)

    def get(self, pid: str) -> Profile | None:
        return self.profiles.get(str(pid))

    def __len__(self):
        return len(self.profiles)


def is_recent(u: Unit) -> bool:
    return u.end_idx is not None and u.end_idx >= RECENT_CUTOFF_IDX
