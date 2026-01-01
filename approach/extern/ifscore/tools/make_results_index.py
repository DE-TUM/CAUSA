#!/usr/bin/env python3
"""Generate INDEX.md for each per-RQ results folder.

The results tree holds ~40 tables. Without signposting it is not obvious what
any given file tests, nor which files are current and which are superseded
leftovers from an earlier run. This script writes a short index per RQ:
what each artifact answers, its headline number, and its status.

Purposes are curated here (a one-line "what is being tested"); the file list,
freshness and headline numbers are read from the artifacts themselves, so the
index cannot drift out of sync with what is actually on disk.

    python tools/make_results_index.py
"""
import os, re, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     "..", "ifs-experiments", "eval", "results"))

TITLE = {
    "RQ1": ("Correctness",
            "Does the sweep decide consistency correctly, and are the refined "
            "per-model sets exact?"),
    "RQ2": ("Baselines & failure modes",
            "Where do cheaper abstractions (nominal point, interval box, "
            "functional maps, SMT) get the answer wrong?"),
    "RQ3": ("External validity",
            "Does the approach fit real external models, and how tight is it "
            "on them?"),
    "RQ4": ("Scalability & cost",
            "How do runtime and representation size grow, and how does that "
            "compare to a monolithic solve?"),
}

# artifact -> (what it answers, status)
#   status: "current" | "superseded:<by>" | "scoped"
P = {
 # ---- RQ1 -------------------------------------------------------------
 "nary_rq1_agreement":       ("Sweep verdict vs the independent H-form oracle on every headline-carrying n-ary instance.", "current"),
 "nary_rq1_exactness":       ("Refined-set exactness: max support deviation from the oracle, per family.", "current"),
 "nary_rq1_excluded":        ("Accounting for the instance files that receive NO headline verdict, and why each is excluded.", "current"),
 "nary_rq1_subchecks":       ("Sub-checks behind the headline: rank-deficient, root/order invariance, exhaustive-Boolean, singleton.", "current"),
 "nary_rq1_branching":       ("Forward-only miss rate as a function of branching fraction (why the second sweep is needed).", "current"),
 "rank_deficiency":          ("Relation-native rank-deficiency sweep (full rank down to 1), replacing the SVD-preimage route.", "current"),
 "rq1b_exactness":           ("Same exactness question on the ORIGINAL corpus: 93 node comparisons over one population.", "current"),
 "rq1b_verdicts_stratified": ("Verdict confusion matrix on the original corpus, stratified by UPR pattern.", "current"),
 "rq1_tilted":               ("Tilted demonstrator: exact at set level, gap at box level - shows what a box abstraction loses.", "current"),
 # ---- RQ2 -------------------------------------------------------------
 "nary_rq2_drift":           ("Nominal-point baseline vs the exact set oracle: false-consistent (2a) and false-inconsistent (2b) cases.", "current"),
 "nary_rq2_interval":        ("Interval/box abstraction fidelity: exact on box-adequate instances, wrong on non-box ones.", "current"),
 "nary_rq2_functional":      ("Whether affine functional maps are an applicable ablation rung (applicability only).", "current"),
"nary_rq2_margin":          ("Axis A: nominal-point failure ONSET as a margin delta is swept - the non-circular drift result (false-alarm band, truth-flip point).", "current"),
 "nary_rq2_rotate":          ("Axis B: interval (box) baseline degradation as edge coupling rotates off-axis - set overapproximation peaks at 45 deg; verdict stays sound.", "current"),
 "nary_rq2_pareto":          ("Cost/accuracy/capability Pareto: what each rung (nominal, interval, exact, Z3) costs, gets wrong, and returns.", "current"),
 "nary_rq2_z3sets":          ("SUPPLEMENTARY: cost of recovering per-model SETS from Z3 (2*D*N optimisation queries -> outer boxes), next to the exact sweep and the interval rung on the same 168-instance corpus.", "current"),
  "rq2b_ladder":              ("Five-rung ablation ladder per stratum: correct / wrong / inapplicable against the oracle.", "current"),
 "rq2b_per_scenario":        ("Per-scenario rung verdicts behind the ladder.", "current"),
 "pbool_sweep":              ("Verdict agreement as the probability of a Boolean (GF(2)) edge varies.", "current"),
 "smt_baseline":             ("Z3 SMT baseline: verdict and runtime next to the sweep and the monolithic solve.", "current"),
 # ---- RQ3 -------------------------------------------------------------
 "nary_rq3_census":          ("Representational census of the external tiers: what FITS the formalism (not effectiveness).", "current"),
 "tiers_validation":         ("External validation across the ARCH-COMP, Apollo and KIT tiers, reported separately from the corpus.", "current"),
 "census_by_pattern":        ("Expressiveness census by UPR pattern (frozen definition).", "current"),
 "census_by_source":         ("Expressiveness census by source, with orientability.", "current"),
 "tightness_summary":        ("Tightness: interval-miss holds exactly when the jointly-feasible set is not box-representable.", "current"),
 "tightness_evidence":       ("Per-instance evidence behind the tightness summary.", "current"),
 "rq3_topology":             ("Forward-only vs bidirectional miss counts on the infeasible scenarios.", "current"),
 "rq3_branching":            ("Regenerated branching corpus: forward-only miss rate vs branching.", "current"),
 "rq3_cost":                 ("Cost of source refinement: forward-only vs bidirectional (timing).", "current"),
 # ---- RQ4 -------------------------------------------------------------
 "nary_rq4_grid":            ("THE scalability grid: N x D x topology on seeded affine forests - runtime, representation size, per-node prop:cost check, per-cell oracle agreement.", "current"),
 "nary_rq4_tail":            ("N=128 boundary probe (chain + tree, D=2) beyond the main grid.", "current"),
 "nary_rq4_source":          ("Source-count axis: one source fanning to k models, and S independent sources at fixed N.", "current"),
 "nary_rq4_fanin":           ("SUPPLEMENTARY: convergent / fan-in topology - k independent sources into one element. Join representation cost = D*(k+1) (linear in k), interval overapprox at the join, plus the cyclic diamond handled exactly by conjoin.", "current"),
 "rq4_forest_cost":          ("Binary-tree scalability at native sizes (N = 2^d - 1).", "current"),
 "rq4_forest_crossover":     ("Sweep vs monolithic on one shared N-axis: does the advantage survive scale?", "current"),
 "nary_rq4_detect":          ("How expensive is DETECTING an inconsistency, and does the conflict's position matter?", "current"),
 "nary_rq4_bool":            ("Mixed continuous + GF(2) sweep over N: does the logical-zonotope block scale as its complexity results claim?", "current"),
 "nary_rq4_reduction":       ("Order-reduction ablation: how much exactness is lost at each generator budget (the counterfactual to no-reduction).", "current"),
 "nary_rq4_fit":             ("Fitted scaling exponents vs the DERIVED complexity - the falsifiable test of the cost model.", "current"),
 "rq4_cost":                 ("Per-scenario cost of the sweep with confidence intervals (original corpus).", "current"),
 "rq4_decomposition":        ("Accumulation split on the largest refined set: incidental constraint rows vs rank.", "current"),
 "rq4_footprints":           ("Real case-study (N,D) footprints placed against the crossover surface.", "current"),
 "rq4_surface":              ("(N,D) crossover surface: which method is cheaper for recovering ALL per-model sets.", "current"),
}

# headline extraction: artifact -> regex over the header comment
HEAD = {
 "nary_rq1_agreement":   r"(\d+/\d+ headline-carrying instances agree)",
 "nary_rq1_exactness":   r"Overall max ([0-9.eE+-]+)",
 "nary_rq1_excluded":    r"(\d+ of \d+ instance files)",
 "rq1b_exactness":       r"(\d+ node comparisons)",
 "rank_deficiency":      r"(Rank sweep [^,.]*)",
 "nary_rq2_drift":       r"(2a=\d+ / 2b=\d+)",
 "nary_rq2_interval":    r"(interval-correct\(box-adequate\)=\d+ / interval-wrong\(non-box\)=\d+)",
 "pbool_sweep":          r"\((\d+ subjects, \d+/\d+ agree)\)",
 "nary_rq2_margin":      r"Onsets?: ([^.]*)",
 "nary_rq2_rotate":      r"Onset: ([^.]*)",
 "nary_rq4_grid":        r"support agreement max dev ([0-9.eE+-]+)",
 "nary_rq4_fit":         r"Max \|exponent - expected\| over the closed-form rows: ([0-9.]+)",
 "nary_rq4_detect":      r"(detect_ratio range \[[^\]]+\](?:, median [0-9.]+)?)",
 "nary_rq4_source":      r"Slope error \|slope-D\|=([0-9.eE+-]+)",
 "nary_rq4_bool":        r"(\d+ oracle disagreement)",
 "nary_rq4_reduction":   r"(one_sided_ok=\d+ on every row)",
 "rq4_forest_crossover": r"(Range [0-9.]+x-[0-9.]+x; crossover[^.]*)",
}


def header(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            out = []
            for line in fh:
                if line.startswith("#"):
                    out.append(line.lstrip("#").strip())
                elif out:
                    break
            return " ".join(out)
    except OSError:
        return ""


def main():
    if not os.path.isdir(ROOT):
        sys.exit(f"no results tree at {ROOT}")
    for rq in ("RQ1", "RQ2", "RQ3", "RQ4"):
        tdir = os.path.join(ROOT, rq, "tables")
        fdir = os.path.join(ROOT, rq, "figures")
        if not os.path.isdir(tdir):
            continue
        stems = sorted({os.path.splitext(f)[0] for f in os.listdir(tdir)
                        if f.endswith((".txt", ".csv"))})
        cur, sup, unk = [], [], []
        for s in stems:
            purpose, status = P.get(s, (None, None))
            src = os.path.join(tdir, s + ".txt")
            if not os.path.isfile(src):
                src = os.path.join(tdir, s + ".csv")
            h = header(src)
            hl = ""
            if s in HEAD:
                m = re.search(HEAD[s], h)
                if m:
                    hl = m.group(1).rstrip(' .')
            exts = sorted(e for e in (".txt", ".tex", ".csv")
                          if os.path.isfile(os.path.join(tdir, s + e)))
            row = (s, purpose or (h[:110] + "..." if h else "(no header)"), hl, "".join(exts))
            if status is None:
                unk.append(row)
            elif status.startswith("superseded"):
                sup.append(row + (status.split(":", 1)[1],))
            elif status == "scoped":
                sup.append(row + ("scoped evidence - produced by a targeted run, not the main pipeline",))
            else:
                cur.append(row)

        name, question = TITLE[rq]
        L = [f"# {rq} — {name}", "",
             f"**{question}**", "",
             "Generated by `tools/make_results_index.py`. Every artifact below is",
             "emitted as `.txt` (authoritative) and usually `.tex` (for the paper);",
             "the `.txt` header carries the full method description.", "",
             "## Current artifacts", "",
             "| artifact | what it tests | headline |",
             "|---|---|---|"]
        for s, purpose, hl, exts, *_ in cur:
            L.append(f"| `{s}`<br><sub>{exts}</sub> | {purpose} | {hl or '—'} |")
        if sup:
            L += ["", "## Not part of the current story", "",
                  "Kept for provenance. Do **not** cite these — the replacement is named.", "",
                  "| artifact | what it was | status |", "|---|---|---|"]
            for s, purpose, hl, exts, why in sup:
                w = f"superseded by `{why}`" if not why.startswith("scoped") else why
                L.append(f"| `{s}` | {purpose} | {w} |")
        figs = sorted(f for f in os.listdir(fdir)) if os.path.isdir(fdir) else []
        if figs:
            L += ["", "## Figures", "",
                  "Produced by `eval/plots/*.py` from the tables above.", ""]
            L += [f"- `{f}`" for f in figs if f.endswith(".png")]
        L.append("")
        out = os.path.join(ROOT, rq, "INDEX.md")
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(L))
        print(f"wrote {out}  ({len(cur)} current, {len(sup)} superseded/scoped, {len(unk)} unclassified)")
        for s, *_ in unk:
            print(f"    UNCLASSIFIED: {s}")


if __name__ == "__main__":
    main()
