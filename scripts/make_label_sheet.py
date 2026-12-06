"""Pick the 30 profiles per brief to label (see labels/RUBRIC.md, Sampling) and print them compactly.

The sampling deliberately uses only naive keyword overlap, never the evidence scorer, so the
labelled set is not biased toward what the model finds.
Usage: python scripts/make_label_sheet.py > labels/sample.json
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STOP = set("a an and or the in of for with to our we is are be can who us on at as by within not any other must have years year experience nice plus preferred required".split())
# hand-written traps relevant to each brief (by trap 'why' keyword) - chosen before labelling
TRAP_KEYS = {
    "B1_clear": ["B1", "Kafka", "JavaScript", "PHP", "End date", "Kotlin + Pulsar", "instruct", "Technical Staff", "Only id", "Ritika"],
    "B2_vague": ["data engineer", "Data Analyst", "Only id and name"],
    "B3_complex": ["B3", "research", "ML"],
    "B4_hard": ["B4", "Rust", "HFT", "trading"],
    "B5_transferable": ["B5", "payments", "Go", "Kotlin Android", "overlapping", "injection"],
}


def words(t):
    return {w for w in re.findall(r"[a-z+#]+", t.lower()) if w not in STOP and len(w) > 1}


def main():
    profiles = json.load(open(ROOT / "data/profiles.json"))
    briefs = json.load(open(ROOT / "data/briefs.json"))
    traps = json.load(open(ROOT / "data/messy_manifest.json"))["traps"]
    rng = random.Random(7)
    out = {}
    for b in briefs:
        bw = words(b["text"])
        scored = sorted(profiles, key=lambda p: -len(bw & words(json.dumps(p))))
        chosen = [p["id"] for p in scored[:15]]
        for t in traps:
            if any(k.lower() in t["why"].lower() for k in TRAP_KEYS[b["id"]]) and t["id"] not in chosen:
                chosen.append(t["id"])
        chosen = chosen[:24]
        pool = [p["id"] for p in profiles if p["id"] not in chosen]
        chosen += rng.sample(pool, 30 - len(chosen))
        order = chosen[:]
        rng.shuffle(order)
        split = {pid: ("heldout" if i < 10 else "tune") for i, pid in enumerate(order)}
        out[b["id"]] = [{"id": pid, "split": split[pid]} for pid in sorted(chosen)]
    json.dump(out, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
