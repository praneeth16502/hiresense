"""Train the evidence scorer on the TUNE split only and report held-out results.

python scripts/train_scorer.py            -> writes models/evidence_lr.json and reports/scorer_eval.md
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402

from hiresense import scoring  # noqa: E402
from hiresense.config import PROFILES_PATH  # noqa: E402
from hiresense.gold import GOLD, load_labels  # noqa: E402
from hiresense.profiles import ProfileStore  # noqa: E402


def macro_f1(y, p, classes=scoring.CLASSES):
    f1s = []
    for c in classes:
        tp = sum(1 for a, b in zip(y, p) if a == c and b == c)
        fp = sum(1 for a, b in zip(y, p) if a != c and b == c)
        fn = sum(1 for a, b in zip(y, p) if a == c and b != c)
        if tp + fp + fn == 0:
            continue
        pr = tp / (tp + fp) if tp + fp else 0
        rc = tp / (tp + fn) if tp + fn else 0
        f1s.append(2 * pr * rc / (pr + rc) if pr + rc else 0)
    return sum(f1s) / len(f1s)


def dataset(store, rows, split):
    X, y, meta = [], [], []
    for r in rows:
        if r["split"] != split:
            continue
        req = GOLD[r["brief_id"]][r["requirement"]]
        if req.kind != "skill":
            continue
        f, _ = scoring.extract(store.get(r["profile_id"]), req)
        X.append([f[k] for k in scoring.FEATURES])
        y.append(r["verdict"])
        meta.append(r)
    return np.array(X), y, meta


def evaluate(store, rows, split, fn, skill_only=True):
    y, p = [], []
    for r in rows:
        if r["split"] != split:
            continue
        req = GOLD[r["brief_id"]][r["requirement"]]
        if skill_only and req.kind != "skill":
            continue
        v = fn(store.get(r["profile_id"]), req)
        y.append(r["verdict"])
        p.append(v.verdict)
    acc = sum(a == b for a, b in zip(y, p)) / len(y)
    return acc, macro_f1(y, p), len(y), y, p


def main():
    store = ProfileStore.from_file(PROFILES_PATH)
    scoring.set_corpus(list(store.profiles.values()))
    rows, _ = load_labels()
    X, y, meta = dataset(store, rows, "tune")
    # choose regularisation by 5-fold CV on the TUNE split only (folds grouped by profile)
    from sklearn.model_selection import GroupKFold
    groups = [m["profile_id"] for m in meta]
    cv = {}
    for C in (0.3, 1.0, 3.0, 10.0, 30.0):
        preds = [None] * len(y)
        for tr, te in GroupKFold(n_splits=5).split(X, y, groups):
            m = LogisticRegression(C=C, class_weight="balanced", max_iter=5000, fit_intercept=False).fit(X[tr], [y[i] for i in tr])
            for i, pr in zip(te, m.predict(X[te])):
                preds[i] = pr
        cv[C] = macro_f1(y, preds)
    best_C = max(cv, key=lambda c: (round(cv[c], 3), -c))
    print("CV macro-F1 by C:", {c: round(v, 3) for c, v in cv.items()}, "-> C =", best_C)
    clf = LogisticRegression(C=best_C, class_weight="balanced", max_iter=5000, fit_intercept=False)
    clf.fit(X, y)
    coef = [clf.coef_[list(clf.classes_).index(c)].tolist() for c in scoring.CLASSES]
    out = ROOT / "models" / "evidence_lr.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"features": scoring.FEATURES, "classes": scoring.CLASSES, "coef": coef,
                               "ambiguous_below": 0.6, "C": best_C, "trained_on": "labels.csv split=tune, skill requirements only",
                               "n_train": len(y), "train_class_counts": Counter(y)}, indent=1))
    scoring._MODEL = None  # reload

    lines = ["# Evidence scorer evaluation", "",
             f"Trained on {len(y)} tune verdicts (skill requirements). Class counts: {dict(Counter(y))}.", "",
             f"Regularisation chosen by 5-fold grouped CV on the tune split: C={best_C} (CV macro-F1 by C: { {c: round(v, 3) for c, v in cv.items()} }).", "",
             "Skill must-haves only (years/location are deterministic rules and are 100% consistent with the rubric).", "", "| Split | Method | Verdicts | Accuracy | Macro-F1 |", "|---|---|---|---|---|"]
    res = {}
    for split in ("tune", "heldout"):
        for name, fn in (("keyword baseline", scoring.baseline_assess),
                         ("rubric heuristic (hand rules)", lambda p, r: scoring.heuristic_verdict(p, r, *scoring.extract(p, r)) if r.kind == "skill" else scoring.assess_structured(p, r)),
                         ("learned scorer (LR)", scoring.assess)):
            acc, f1, n, yy, pp = evaluate(store, rows, split, fn)
            res[(split, name)] = (acc, f1, yy, pp)
            lines.append(f"| {split} | {name} | {n} | {acc:.3f} | {f1:.3f} |")
    # confusion on held-out for the learned scorer
    _, _, yy, pp = res[("heldout", "learned scorer (LR)")]
    lines += ["", "Held-out confusion matrix, learned scorer (rows = label, cols = prediction):", "",
              "| label \\ pred | " + " | ".join(scoring.CLASSES) + " |", "|---|---|---|---|"]
    for a in scoring.CLASSES:
        lines.append(f"| {a} | " + " | ".join(str(sum(1 for x, z in zip(yy, pp) if x == a and z == b)) for b in scoring.CLASSES) + " |")
    lines += ["", "Feature weights (class 'met'):", ""]
    lines += [f"- {k}: {w:+.2f}" for k, w in sorted(zip(scoring.FEATURES, coef[0]), key=lambda t: -abs(t[1]))]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "scorer_eval.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:14]))


if __name__ == "__main__":
    main()
