"""Build labels/REVIEW.md + labels/review.csv: a 30-pair sample of the labels for a human to check.

Sample: 6 pairs per brief, stratified over grades (qualified / provisional / excluded) and both splits,
seeded so it is reproducible. Each pair shows the verdicts, the labeller's note and the profile text needed
to judge it. Record your decision in labels/review.csv (agree = y/n, correction, comment), then run
`python scripts/make_review_sheet.py --summary` to print the agreement rate for the engineering note.
"""
import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hiresense.gold import load_labels  # noqa: E402


def sample():
    _, pairs = load_labels()
    rng = random.Random(11)
    by = defaultdict(list)
    for (b, pid), d in pairs.items():
        by[b].append((pid, d))
    out = []
    for b in sorted(by):
        rows = sorted(by[b])
        picks = []
        for g in (2, 1, 0):
            pool = [r for r in rows if r[1]["_grade"] == g]
            rng.shuffle(pool)
            picks += pool[: {2: 2, 1: 1, 0: 3}[g]]
        rest = [r for r in rows if r not in picks]
        rng.shuffle(rest)
        picks += rest[: 6 - len(picks)]
        out += [(b, pid, d) for pid, d in picks[:6]]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    csv_path = ROOT / "labels" / "review.csv"
    if a.summary:
        rows = list(csv.DictReader(open(csv_path)))
        done = [r for r in rows if r["agree"].strip().lower() in ("y", "n")]
        agree = sum(r["agree"].strip().lower() == "y" for r in done)
        print(f"reviewed {len(done)}/{len(rows)} pairs; agreed with {agree}/{len(done)}"
              + (f" ({agree / len(done):.0%})" if done else "") + "; corrections:")
        for r in done:
            if r["agree"].strip().lower() == "n":
                print(f"  {r['brief_id']} {r['profile_id']}: {r['correction']}  {r['comment']}")
        return
    profiles = {p["id"]: p for p in json.load(open(ROOT / "data" / "profiles.json"))}
    briefs = {b["id"]: b["text"] for b in json.load(open(ROOT / "data" / "briefs.json"))}
    rubric = (ROOT / "labels" / "RUBRIC.md").read_text()
    md = ["# Label review: 30 pairs", "",
          "Check each pair against `labels/RUBRIC.md` (as-of 2026-12; evidence counts only if its job ended on or after 2021-12;",
          "skills-list-only = unknown; adjacent or stale = not met). Record your decision in `labels/review.csv`:",
          "`agree` = y or n, and if n, the corrected verdicts in `correction` (e.g. `kafka=unknown`).", ""]
    rows = []
    for i, (b, pid, d) in enumerate(sample(), 1):
        p = profiles[pid]
        verdicts = {k: v for k, v in d.items() if not k.startswith("_")}
        md += [f"## {i}. {b} · {pid} · grade {d['_grade']} · {d['_split']}", "", f"> {briefs[b]}", "",
               "| Must-have | Label |", "|---|---|"] + [f"| {k} | **{v}** |" for k, v in verdicts.items()] + [""]
        md.append(f"**Profile:** {p.get('title')} · {p.get('city')} · years field {p.get('years_experience')} · skills {p.get('skills')}")
        if p.get("summary"):
            md.append(f"\n*Summary:* {p['summary']}")
        md.append("")
        for j in p.get("jobs", []):
            md.append(f"- `{j['start']} → {j['end'] or 'now'}` **{j['title']}** @ {j['company']}: {j['description']}")
        md += ["", "---", ""]
        rows.append({"n": i, "brief_id": b, "profile_id": pid, "labels": "; ".join(f"{k}={v}" for k, v in verdicts.items()),
                     "agree": "", "correction": "", "comment": ""})
    (ROOT / "labels" / "REVIEW.md").write_text("\n".join(md))
    if not csv_path.exists():
        with open(csv_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"wrote labels/REVIEW.md and labels/review.csv ({len(rows)} pairs)")


if __name__ == "__main__":
    main()
