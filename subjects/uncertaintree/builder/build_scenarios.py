"""Step 1 driver — build one MMSCORE MMS JSON per in-scope UncertainTree scenario.

Uses the readers and range semantics in adapt.py. Writes, under
data/external/uncertaintree/:

    utree_<scenario>_mms.json     one adapted scenario each
    excluded_sources.csv          every source that was left out, and why
    coefficients.csv              every coefficient, with its reactions file:line

Read-only with respect to <UTREE_PKG>.
"""
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from adapt import (  # noqa: E402
    PKG, TESTS, OUT, COEFFS, VENT_BOUND, EXCLUDED_DOMAINS,
    read_brakesystem, read_cad, read_uncertainties, interval, elem, rel, bound_rel)


def build(scen_dir, name):
    """Adapt one scenario -> (mms_doc or None, inventory rows)."""
    state = os.path.join(scen_dir, "resources", "original_model_state")
    if not os.path.isdir(state):
        return None, [dict(scenario=name, source="(none)", domain="", status="SKIP",
                           param="", symbol="", reason="no resources/original_model_state",
                           targets="")]

    files = os.listdir(state)
    cad_name = next((f for f in files if f.endswith(".cad")), None)
    bs_name = next((f for f in files if f.endswith(".brakesystem")), None)
    un_name = next((f for f in files if f.endswith(".uncertainty")), None)
    if not (cad_name and bs_name and un_name):
        return None, [dict(scenario=name, source="(none)", domain="", status="SKIP",
                           param="", symbol="",
                           reason="missing one of .cad/.brakesystem/.uncertainty",
                           targets="")]

    bs = read_brakesystem(os.path.join(state, bs_name))
    shapes, params = read_cad(os.path.join(state, cad_name))
    uncs = read_uncertainties(os.path.join(state, un_name))

    disc = bs.get("BrakeDisk", {})

    def nom(k, d):
        return float(disc.get(k, d))

    d_disc_nom = nom("diameterInMM", 330)
    has_shapes = bool(shapes)
    cal_box = shapes.get("id3_front_left_caliper_box")
    cal_x_nom = cal_box["origin"].get("x") if (cal_box and "origin" in cal_box) else None

    inv, src, grouped = [], {}, []

    def row(**kw):
        base = dict(scenario=name, source="", domain="", status="", param="",
                    symbol="", nominal="", lo="", hi="", reason="", targets="")
        base.update(kw)
        inv.append(base)

    ATTR_SYM = {"diameterInMM": "d_disc", "centeringDiameterInMM": "d_centering",
                "brakeDiskThicknessInMM": "t_disc", "minimumThicknessInMM": "t_min"}

    for u in uncs:
        dt = u["domain_type"] or "(none)"
        tg = ";".join(t or "" for t in u["targets"])
        p = u["param"] or ""

        if dt in EXCLUDED_DOMAINS:
            row(source=u["id"], domain=dt, status="EXCLUDED", param=p, targets=tg,
                reason=EXCLUDED_DOMAINS[dt])
            continue
        if "simulink" in tg:
            row(source=u["id"], domain=dt, status="EXCLUDED", param=p, targets=tg,
                reason="targets the Simulink model; its edge coefficients are not in the "
                       "package and are not invented")
            continue
        if dt == "(none)":
            row(source=u["id"], domain=dt, status="EXCLUDED", param=p, targets=tg,
                reason="no uncertainty domain declared")
            continue

        if "brakesystem.brakesystem" in tg and p in ATTR_SYM:
            base = nom(p, 0.0)
            iv = interval(dt, u["domain"], base)
            if iv is None:
                row(source=u["id"], domain=dt, status="EXCLUDED", param=p, targets=tg,
                    reason="domain carries no min/max")
                continue
            lo, hi, how = iv
            sym = ATTR_SYM[p]
            src[sym] = ((hi - lo) / 2.0, (lo + hi) / 2.0, how, u["id"], dt)
            row(source=u["id"], domain=dt, status="INCLUDED", param=p, symbol=sym,
                nominal=base, lo=lo, hi=hi, reason=how, targets=tg)
            continue

        if has_shapes and p == "x" and "@shapes." in tg:
            if cal_x_nom is None:
                row(source=u["id"], domain=dt, status="EXCLUDED", param=p, targets=tg,
                    reason="caliper box not present in this CAD model")
                continue
            lo, hi, how = interval(dt, u["domain"], float(cal_x_nom))
            src["caliper_x"] = ((hi - lo) / 2.0, (lo + hi) / 2.0, how, u["id"], dt)
            row(source=u["id"], domain=dt, status="INCLUDED", param=p, symbol="caliper_x",
                nominal=cal_x_nom, lo=lo, hi=hi, reason=how, targets=tg)
            continue

        if p == "x" and "@parameters." in tg:
            xs = []
            for t in u["targets"]:
                m = re.search(r"@namespaces\.(\d+)/@parameters\.(\d+)", t or "")
                if m:
                    rec = params.get("%s/%s" % (m.group(1), m.group(2)))
                    if rec:
                        xs.append(float(rec["attrib"].get("x", 0.0)))
            if not xs:
                row(source=u["id"], domain=dt, status="EXCLUDED", param=p, targets=tg,
                    reason="referenced coordinates not found in the CAD model")
                continue
            lo, hi, how = interval(dt, u["domain"], 0.0)   # a shared OFFSET, nominal 0
            grouped.append(("bridge_dx", (hi - lo) / 2.0, (lo + hi) / 2.0, xs,
                            u["id"], dt, how))
            row(source=u["id"], domain=dt, status="INCLUDED", param=p, symbol="bridge_dx",
                nominal=0.0, lo=lo, hi=hi, targets=tg,
                reason=how + " | GROUPED: one shared offset driving %d coordinates, "
                             "emitted as ONE source element with %d coefficient-1 "
                             "relations" % (len(xs), len(xs)))
            continue

        row(source=u["id"], domain=dt, status="EXCLUDED", param=p, targets=tg,
            reason="no brakesystem<->CAD route for this location")

    # ------------------------------------------------ assemble
    E1, E2, E3, E4, R = [], [], [], [], []
    half = lambda s, d=0.0: src[s][0] if s in src else d          # noqa: E731
    ctr = lambda s, n: src[s][1] if s in src else n               # noqa: E731

    def note(s):
        if s not in src:
            return "no declared uncertainty in this scenario (point value)"
        _, _, how, uid, dt = src[s]
        return "%s [%s] %s" % (uid, dt, how)

    for sym, attr, default in (("d_disc", "diameterInMM", 330),
                               ("d_centering", "centeringDiameterInMM", 166),
                               ("t_disc", "brakeDiskThicknessInMM", 23),
                               ("t_min", "minimumThicknessInMM", 21)):
        b = nom(attr, default)
        E1.append(elem("e_" + sym, sym, "mm", ctr(sym, b), half(sym), note(sym)))

    r_c, r_h = 0.5 * ctr("d_disc", d_disc_nom), 0.5 * half("d_disc")
    c1, cite1 = COEFFS[("diameterInMM", "radius")]
    c2, cite2 = COEFFS[("diameterInMM", "Diameter")]
    E2.append(elem("e_r_disc", "r_disc", "mm", r_c, r_h,
                   "derived: 0.5 * d_disc (brakesystem2cad.reactions:276)"))
    E2.append(elem("e_p_diam", "p_diameter", "mm", ctr("d_disc", d_disc_nom),
                   half("d_disc"), "derived: 1.0 * d_disc (brakesystem2cad.reactions:272)"))
    R.append(rel("UT_R1", "e_d_disc", "e_r_disc", c1, 0.0, "r_disc = 0.5 * d_disc",
                 "disc diameter to CAD cylinder radius", cite1))
    R.append(rel("UT_R2", "e_d_disc", "e_p_diam", c2, 0.0, "p_diameter = 1 * d_disc",
                 "disc diameter to CAD numeric parameter", cite2))

    scoped = []
    if has_shapes and cal_x_nom is not None:
        cx_c, cx_h = ctr("caliper_x", float(cal_x_nom)), half("caliper_x")
        E2.append(elem("e_cal_x", "caliper_x", "mm", cx_c, cx_h, note("caliper_x")))
        E3.append(elem("e_overlap", "overlap", "mm", r_c - cx_c, r_h + cx_h,
                       "derived: overlap = r_disc - caliper_x (outer interval band)"))
        EXPR = "overlap = 1*r_disc + -1*caliper_x"
        R.append(rel("UT_OV1", "e_r_disc", "e_overlap", 1.0, 0.0, EXPR,
                     "clearance, disc side",
                     "linearised CylinderNoIntersectWithBoxDifferentNamespace; agrees with "
                     "their evaluator on 24/24 states (STEP0_FINDINGS.md)"))
        R.append(rel("UT_OV2", "e_cal_x", "e_overlap", -1.0, 0.0, EXPR,
                     "clearance, caliper side",
                     "same equation as UT_OV1, split across two edges (DD1/DD2 pattern)"))
        # overlap_max = 0: the caliper box near face must clear the disc.
        # Their OCL is STRICT (dx^2+dy^2 > r^2), the corpus bound convention is
        # non-strict (<=). The two differ at exactly overlap == 0, which is the
        # nominal point of the shape-variant fixtures -- their evaluator calls it
        # violated, this bound calls it satisfied. See OPEN_DECISIONS.md D8.
        E4.append({"id": "f_overlap", "name": "Caliper clearance (linearised)",
                   "symbol": "overlap_max", "unit": "mm", "fixed_value": 0.0,
                   "classification": {"uncertainty_category": "fixed",
                                      "source_domain": "requirement",
                                      "note": "linearised CylinderNoIntersectWith"
                                              "BoxDifferentNamespace; STRICT in the OCL"}})
        R.append(bound_rel("UT_B1", "e_overlap", "f_overlap", "overlap <= overlap_max",
                           "clearance bound (overlap_max = 0): linearised form of "
                           "CylinderNoIntersectWithBoxDifferentNamespace"))
        # Scope BOTH the bounded quantity and the bound symbol. The corpus
        # convention certifies the BOUND (c_max), but a bound element is
        # spec-bound with no generators, so delivered_extent returns NaN
        # there -- the "certified part is a point" pathology. The invariant
        # reading r_e is only defined at the QUANTITY. Both are reported.
        scoped.append("overlap")
        scoped.append("overlap_max")

    E4.append({"id": "f_vent", "name": "Max disc diameter (ventilated invariant)",
               "symbol": "d_disc_max", "unit": "mm", "fixed_value": VENT_BOUND,
               "classification": {"uncertainty_category": "fixed",
                                  "source_domain": "requirement",
                                  "note": "brakesystem::BrakeDisk inv ventilated"}})
    R.append(bound_rel("UT_B2", "e_d_disc", "f_vent", "d_disc <= d_disc_max",
                       "brakesystem::BrakeDisk inv ventilated: diameterInMM >= %g implies "
                       "ventilated == false; the fixture declares ventilated=true, so the "
                       "invariant requires diameterInMM < %g" % (VENT_BOUND, VENT_BOUND)))
    scoped.append("p_diameter")   # the CAD-side image of d_disc, one hop downstream
    scoped.append("d_disc_max")

    for (ssym, gh, gc, xs, uid, dt, how) in grouped:
        E2.append(elem("e_" + ssym, ssym, "mm", gc, gh,
                       "%s [%s] %s | GROUPED shared offset" % (uid, dt, how)))
        for i, xv in enumerate(xs, start=1):
            tsym = "bridge_p%d_x" % i
            E2.append(elem("e_" + tsym, tsym, "mm", xv + gc, gh,
                           "bridge block coordinate %d, driven by the shared offset" % i))
            R.append(rel("UT_G%d" % i, "e_" + ssym, "e_" + tsym, 1.0, xv,
                         "%s = 1*%s + %g" % (tsym, ssym, xv),
                         "grouped bridge-block coordinate %d" % i,
                         "one shared generator expressed in the relation graph: MMSCORE's "
                         "loader gives each element its own column block "
                         "(load_mms_scenario.m:105-112). OPEN_DECISIONS.md D6"))

    models = [{"id": "M1", "name": "Brake Specification Model",
               "type": "SimulationModel", "elements": E1},
              {"id": "M2", "name": "CAD Model", "type": "SimulationModel", "elements": E2}]
    if E3:
        models.append({"id": "M3", "name": "Derived Clearance",
                       "type": "SimulationModel", "elements": E3})
    models.append({"id": "M4", "name": "Requirements (OCL invariants)",
                   "type": "RequirementModel", "elements": E4})

    doc = [{
        "scenario_id": "utree_%s" % name,
        "name": "UncertainTree brake case - %s" % name,
        "description":
            "Adapted READ-ONLY from the UncertainTree replication package "
            "(md5 8642f0a4a6a90c7ef4e78f254b51aead), CPS brake case study, scenario "
            "%s. Numeric subset only: the brakesystem<->CAD subgraph, every coefficient "
            "quoted from the reactions files. Excluded: boolean/existence/string/"
            "reference domains, the Math.round CAD->brakesystem write-back, and the "
            "Simulink subgraph." % name,
        "nl_description":
            "Disc diameter drives the CAD cylinder radius at coefficient 0.5; caliper "
            "position and radius together determine the clearance. The two bounds are the "
            "OCL invariants that carry a number: the linearised cylinder/box clearance and "
            "diameterInMM >= 336.",
        "models": models,
        "consistency_relations": R,
        "provenance": {
            "author": "adapted from UncertainTree (Vitruvius / KIT-SDQ) by MMSCORE",
            "note": "structure and values are theirs; the scoping and the linearisation "
                    "are ours",
            "source_package": "ReplicationPackage_UncertainTree.zip",
            "source_scenario": name,
            "scoped_parts": scoped,
            "cad_variant": ("shapes" if has_shapes else "parameters-only"),
        },
    }]
    return doc, inv


def main():
    out = os.path.abspath(OUT)
    os.makedirs(out, exist_ok=True)
    names = sorted(d for d in os.listdir(TESTS)
                   if os.path.isdir(os.path.join(TESTS, d)) and d not in ("utils",))
    all_inv, built = [], []
    for n in names:
        doc, inv = build(os.path.join(TESTS, n), n)
        all_inv.extend(inv)
        if doc is None:
            print("  %-62s SKIPPED" % n)
            continue
        p = os.path.join(out, "utree_%s_mms.json" % n)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1)
        s = doc[0]
        nsrc = sum(1 for r in inv if r["status"] == "INCLUDED")
        nexc = sum(1 for r in inv if r["status"] == "EXCLUDED")
        built.append((n, nsrc, nexc, s["provenance"]["scoped_parts"]))
        print("  %-62s sources in=%d out=%d  scoped=%s  cad=%s"
              % (n, nsrc, nexc, ",".join(s["provenance"]["scoped_parts"]),
                 s["provenance"]["cad_variant"]))

    cols = ["scenario", "source", "domain", "status", "param", "symbol",
            "nominal", "lo", "hi", "reason", "targets"]
    with open(os.path.join(out, "excluded_sources.csv"), "w", newline="",
              encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in all_inv:
            w.writerow({c: r.get(c, "") for c in cols})

    with open(os.path.join(out, "coefficients.csv"), "w", newline="",
              encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["from_attribute", "to_attribute", "coefficient", "reactions_file_line"])
        for (a, b), (c, cite) in sorted(COEFFS.items()):
            w.writerow([a, b, c, cite])
        w.writerow(["(reverse: CAD -> brakesystem)", "(all attributes)", "1 with Math.round",
                    "cad2brakesystem.reactions:186-267 — EXCLUDED by instruction: "
                    "Math.round is non-linear and is not representable"])

    print("\n  scenarios built : %d of %d" % (len(built), len(names)))
    print("  wrote %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
