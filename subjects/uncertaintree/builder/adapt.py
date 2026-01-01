"""Step 1 — UncertainTree brake case -> MMSCORE MMS JSON.

Reads the replication package READ-ONLY from <UTREE_PKG> and writes
data/external/uncertaintree/utree_<scenario>_mms.json, plus a per-scenario
inventory of every source that was EXCLUDED and why.

SCOPE (fixed by instruction)
  IN   ParameterizedDiscreteRange, ParameterizedContinuousRange, FixedRange,
       FixedContinuousRange; the brakesystem <-> CAD subgraph, where every
       coefficient is in the reactions files; the `ventilated` bound
       (diameterInMM >= 336) and the clearance invariant where it linearises.
  OUT  BooleanChoiceDomain, ExistenceDomain, StringChoiceDomain,
       ReferenceChoiceDomain; Math.round on the CAD -> brakesystem write-back;
       the Simulink subgraph; the Corona-Warn-App case.

RANGE SEMANTICS -- the two families differ and it matters.
  Parameterized*Range  min/max are SIGNED OFFSETS from the element's current
                       value: interval = [v - min, v + max].
                       UncertaintyDimensionResolver.java:485-486
                           min = currentValue - parameterizedRange.getMin();
                           max = currentValue + parameterizedRange.getMax();
  Fixed*Range          min/max are ABSOLUTE values, enumerated directly.
                       UncertaintyDimensionResolver.java:185-192
                           long min = fixedRange.getMin(); ...
                           for (long v = min; v <= max; v++)
  Both are handled; which one applied is recorded per source in the inventory.

THE GROUPED-COORDINATE SOURCE. One uncertainty whose uncertaintyLocation lists
four referencedComponents, with the specification "All bridge block
x-coordinates vary together with one shared offset." MMSCORE's MMS loader gives
every element its OWN disjoint generator column block
(load_mms_scenario.m:105-112, `G_global(i,:) = G_local`), so a generator cannot
be shared across elements through the uncertainty block. It IS expressible
through the relation graph: emit ONE source element carrying the single
generator, and one affine relation of coefficient 1 from it to each of the four
coordinates. Attribution then sees exactly one source reaching four targets on
one generator column, which is what the grouping means. See OPEN_DECISIONS.md D6.

TWO-INPUT SUMS use the corpus's own split-equation encoding: two binary
relations into the same target carrying the SAME `expression` string, which
equation_key.m groups and sums (the DD1/DD2 pattern in
brake_caliper_clearance_mms.json).
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

PKG = r"<UTREE_PKG>\BrakeCaseStudy\Maven_Project"
TESTS = os.path.join(
    PKG, "vsum", "src", "test", "java", "tools", "vitruv",
    "methodologisttemplate", "vsum", "UncertainTreeTests")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "..", "data", "external", "uncertaintree")

UNS = "http://vitruv.tools/uncertainty/model"
XSI = "{http://www.w3.org/2001/XMLSchema-instance}type"

# Coefficients, every one quoted from the reactions files. (from, to, coeff, cite)
COEFFS = {
    ("diameterInMM", "radius"):
        (0.5, "brakesystem2cad.reactions:276  brakeDiscCylinder.setRadius(disk.diameterInMM / 2.0f)"),
    ("diameterInMM", "Diameter"):
        (1.0, "brakesystem2cad.reactions:272  pDiameter.setValue(disk.diameterInMM)"),
    ("centeringDiameterInMM", "CenteringDiameter"):
        (1.0, "brakesystem2cad.reactions:296  pCenteringDiameter.setValue(disk.centeringDiameterInMM)"),
    ("brakeDiskThicknessInMM", "BrakeDiskThickness"):
        (1.0, "brakesystem2cad.reactions:371  pBrakeDiskThickness.setValue(disk.brakeDiskThicknessInMM)"),
    ("minimumThicknessInMM", "MinimumThickness"):
        (1.0, "brakesystem2cad.reactions:390  pMinimumThickness.setValue(disk.minimumThicknessInMM)"),
    ("pistonDiameterInMM", "PistonDiameter"):
        (1.0, "brakesystem2cad.reactions:495  pPistonDiameter.setValue(caliper.pistonDiameterInMM)"),
}

VENT_BOUND = 336.0      # brakesystem::BrakeDisk inv ventilated, in every overlapping.ocl

EXCLUDED_DOMAINS = {
    "BooleanChoiceDomain":   "boolean choice — out of the numeric subset by instruction",
    "ExistenceDomain":       "element existence — out of the numeric subset by instruction",
    "StringChoiceDomain":    "string choice — out of the numeric subset by instruction",
    "ReferenceChoiceDomain": "reference choice — out of the numeric subset by instruction",
    "ContainmentStateDomain": "containment state — out of the numeric subset by instruction",
}


# ---------------------------------------------------------------- readers

def read_brakesystem(path):
    """symbol -> {attr: float} for the BrakeDisk / BrakeCaliper / BrakePad."""
    root = ET.parse(path).getroot()
    out = {}
    for i, comp in enumerate(root.findall("BrakeComponents")):
        kind = (comp.get(XSI) or "").split(":")[-1]
        out["%s.%d" % (kind, i)] = dict(comp.attrib)
        out.setdefault(kind, dict(comp.attrib))
        out.setdefault("_index", {})[i] = kind
    return out


def read_cad(path):
    """Return the shapes and parameters we can reach, by id."""
    root = ET.parse(path).getroot()
    shapes, params = {}, {}
    for ns_i, nsp in enumerate(root.findall("namespaces")):
        for shp in nsp.findall("shapes"):
            kind = (shp.get(XSI) or "").split(":")[-1]
            rec = {"kind": kind, "ns": ns_i, "attrib": dict(shp.attrib)}
            org = shp.find("origin")
            if org is not None:
                rec["origin"] = {k: float(v) for k, v in org.attrib.items()
                                 if k in ("x", "y", "z")}
            shapes[shp.get("id")] = rec
        for pi, par in enumerate(nsp.findall("parameters")):
            kind = (par.get(XSI) or "").split(":")[-1]
            params["%d/%d" % (ns_i, pi)] = {
                "kind": kind, "ns": ns_i, "idx": pi, "attrib": dict(par.attrib)}
    return shapes, params


def read_uncertainties(path):
    """One record per <uncertainties>, with its domain type and targets."""
    root = ET.parse(path).getroot()
    recs = []
    for u in root.findall("uncertainties"):
        loc = u.find("uncertaintyLocation")
        eff = u.find("effect")
        dom = None
        if eff is not None:
            for tag in ("uncertaintydomain", "range"):
                node = eff.find(tag)
                if node is not None:
                    dom = node
                    break
        recs.append({
            "id": u.get("id") or "",
            "param": (loc.get("parameterLocation") if loc is not None else None),
            "targets": [rc.get("href") for rc in (loc.findall("referencedComponents")
                                                  if loc is not None else [])],
            "domain_type": ((dom.get(XSI) or "").split(":")[-1] if dom is not None else None),
            "domain": (dict(dom.attrib) if dom is not None else {}),
            "spec": (loc.get("specification") if loc is not None else "") or "",
        })
    return recs


# ---------------------------------------------------------------- semantics

def interval(domain_type, attrs, nominal):
    """-> (lo, hi, how) applying the offset/absolute rule for this family."""
    lo_s, hi_s = attrs.get("min"), attrs.get("max")
    if lo_s is None or hi_s is None:
        return None
    lo_v, hi_v = float(lo_s), float(hi_s)
    if domain_type.startswith("Parameterized"):
        return (nominal - lo_v, nominal + hi_v,
                "Parameterized: signed OFFSETS from the current value %g -> [%g-%g, %g+%g]"
                % (nominal, nominal, lo_v, nominal, hi_v))
    if domain_type.startswith("Fixed"):
        return (lo_v, hi_v, "Fixed: ABSOLUTE bounds, used as declared")
    return None


# ---------------------------------------------------------------- emitters

def elem(eid, symbol, unit, nominal, half=None, note=""):
    e = {"id": eid, "name": symbol, "symbol": symbol, "unit": unit}
    if half is None:
        e["uncertainty"] = None
        del e["uncertainty"]
    else:
        e["uncertainty"] = {
            "min": nominal - half, "max": nominal + half,
            "source": note, "type": "interval",
            "zonotope": {"type": "constrained_zonotope", "center": nominal,
                         "G": [half] if half > 0 else [0.0],
                         "A": [[0]], "b": [0]},
        }
        e["classification"] = {"uncertainty_category": "parametric",
                               "source_domain": "measurement"}
    return e


def rel(rid, src, tgt, coeff, offset, expr, desc, cite):
    """An affine cross-model relation.

    upr_type is "parametric", NOT "affine", and this is load-bearing. Both
    branches of build_relation_dispatch set F(tgt, src) = coeff, but only the
    "parametric" branch leaves the coefficient in the GLOBAL TRACE MODEL that
    query_backward_weighted reads (`G_global = results.trace_model(1).Z.G`,
    query_backward_weighted.m:120). Emitted with upr_type "affine", every edge
    carried the right transform_F and yet every compound row came back zero, so
    delivered_extent returned NaN at every part -- measured, then fixed by this
    one field. The corpus uses "parametric" throughout; forest_diamond_mms.json
    uses "affine" and is exactly the fixture that cannot be routed end to end
    (OPEN_DECISIONS.md D4).

    The "parametric" branch prefers a declared scalar affine_coeff over its
    expression-parsing fallback (build_relation_dispatch.m:46-49), which is what
    makes the coefficient exact here.
    """
    return {"id": rid, "from_element_id": src, "to_element_id": tgt,
            "operator": "affine", "expression": expr,
            "description": desc, "upr_type": "parametric",
            "affine_coeff": float(coeff), "affine_offset": float(offset),
            "provenance": cite}


def bound_rel(rid, src, tgt, expr, desc):
    return {"id": rid, "from_element_id": src, "to_element_id": tgt,
            "operator": "<=", "expression": expr, "description": desc,
            "upr_type": "constraint_based",
            "upr_sigma": "guard: " + expr, "upr_description": desc}
