"""Convert labels/labels_raw.txt (hand labels) + labels/sample.json (split) into labels/labels.csv."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V = {"m": "met", "n": "not_met", "u": "unknown"}


def grade(verdicts):
    if any(v == "not_met" for v in verdicts):
        return 0
    return 2 if all(v == "met" for v in verdicts) else 1


def main():
    split = {b: {x["id"]: x["split"] for x in v} for b, v in json.load(open(ROOT / "labels/sample.json")).items()}
    rows, brief, reqs = [], None, []
    for line in open(ROOT / "labels/labels_raw.txt"):
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#"):
            continue
        if line.startswith("@"):
            brief, *reqs = line[1:].split()
            continue
        left, _, note = line.partition("|")
        pid, *vs = left.split()
        assert len(vs) == len(reqs), (brief, pid, vs)
        assert pid in split[brief], (brief, pid)
        verdicts = [V[v] for v in vs]
        g = grade(verdicts)
        for r, v in zip(reqs, verdicts):
            rows.append({"brief_id": brief, "profile_id": pid, "split": split[brief][pid], "requirement": r,
                         "verdict": v, "grade": g, "note": note.strip()})
    for b, ids in split.items():
        got = {r["profile_id"] for r in rows if r["brief_id"] == b}
        assert got == set(ids), (b, set(ids) ^ got)
    with open(ROOT / "labels/labels.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "verdict rows")


if __name__ == "__main__":
    main()
