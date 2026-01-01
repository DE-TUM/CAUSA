"""Runs implementation B and writes one CSV per run.

usage: python run.py fixtures            -> results/fixtures.csv (+ comparison with expected)
       python run.py dir <in_dir> <name> -> results/<name>.csv
"""
import csv
import glob
import os
import sys

from checker import audit, ASSUMPTION
from model import load

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "..", "..", "results", "rq1_audit", "rerun", "py")
COLS = ["input", "rule_id", "element", "status", "reasons", "group", "redundancy",
        "group_rules", "contradiction", "mus", "equivalence_classes", "corpus_issue", "input_note",
        "conditional"]


def rows_for(name, res):
    gl = {tuple(g["base_elements"]): g for g in res["groups"]}
    rows = []
    for rid, r in res["rules"].items():
        g = gl.get(tuple(r["group"])) if r["group"] else None
        rows.append({
            "input": name, "rule_id": rid, "element": r["element"], "status": r["status"],
            "reasons": "+".join(r["reasons"]),
            "group": "+".join(r["group"]) if r["group"] else "",
            "redundancy": r["redundancy"] or "",
            "group_rules": "+".join(g["rules"]) if g else "",
            "contradiction": "" if g is None else str(g["contradiction"]).lower(),
            "mus": "" if g is None else "|".join("+".join(mu) for mu in g["mus"]),
            "equivalence_classes": "" if g is None else "|".join("+".join(c) for c in g["equivalence_classes"]),
            "corpus_issue": str(r["corpus_issue"]).lower(),
            "input_note": r["note"],
            "conditional": "" if r["conditional"] is None else str(r["conditional"]).lower(),
        })
    return rows


def write(name, rows, extra_cols=()):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name + ".csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS + list(extra_cols))
        w.writeheader()
        w.writerows(rows)
    return p


def compare(d, res):
    """Differences between the fixture's expectation and our result."""
    exp, diffs = d["expected"], []
    for rid, e in exp["rules"].items():
        r = res["rules"][rid]
        if r["status"] != e["status"]:
            diffs.append(f"{rid}: status {r['status']} vs expected {e['status']}")
        if sorted(e.get("reasons", [])) != sorted(r["reasons"]):
            diffs.append(f"{rid}: reasons {r['reasons']} vs expected {e.get('reasons', [])}")
        if (e["group"] or None) != (r["group"] or None):
            diffs.append(f"{rid}: group {r['group']} vs expected {e['group']}")
        if e["redundancy"] != r["redundancy"]:
            diffs.append(f"{rid}: redundancy {r['redundancy']} vs expected {e['redundancy']}")
        if "conditional" in e and e["conditional"] != r["conditional"]:
            diffs.append(f"{rid}: conditional {r['conditional']} vs expected {e['conditional']}")
        if "corpus_issue" in e and e["corpus_issue"] != r["corpus_issue"]:
            diffs.append(f"{rid}: corpus_issue {r['corpus_issue']} vs expected {e['corpus_issue']}")
    eg = {tuple(g["base_elements"]): g for g in exp["groups"]}
    rg = {tuple(g["base_elements"]): g for g in res["groups"]}
    for k in sorted(set(eg) | set(rg)):
        if k not in rg or k not in eg:
            diffs.append(f"group {list(k)}: present only in {'expected' if k in eg else 'result'}")
            continue
        for fld in ("rules", "contradiction", "mus", "equivalence_classes"):
            a = eg[k][fld]
            b = rg[k][fld]
            if fld in ("mus", "equivalence_classes"):
                a, b = sorted(map(sorted, a)), sorted(map(sorted, b))
            elif fld == "rules":
                a, b = sorted(a), sorted(b)
            if a != b:
                diffs.append(f"group {list(k)}: {fld} {b} vs expected {a}")
    return diffs


def main():
    if sys.argv[1] == "fixtures":
        rows, allok = [], True
        for p in sorted(glob.glob(os.path.join(HERE, "..", "..", "..", "..", "subjects", "fixtures", "audit", "*.json"))):
            d = load(p)
            res = audit(d)
            diffs = compare(d, res)
            allok &= not diffs
            name = d["id"]
            print(f"{name}: {'PASS' if not diffs else 'FAIL'}")
            for x in diffs:
                print("   ", x)
            for r in rows_for(name, res):
                r["matches_expected"] = str(not diffs).lower()
                rows.append(r)
        print("wrote", write("fixtures", rows, ["matches_expected"]))
        print("ALL PASS" if allok else "SOME FAIL")
        print("note:", ASSUMPTION)
    else:
        in_dir, name = sys.argv[2], sys.argv[3]
        rows = []
        for p in sorted(glob.glob(os.path.join(in_dir, "*.json"))):
            d = load(p)
            res = audit(d)
            rows += rows_for(os.path.splitext(os.path.basename(p))[0], res)
        print("wrote", write(name, rows), len(rows), "rules")
        print("note:", ASSUMPTION)


if __name__ == "__main__":
    main()
