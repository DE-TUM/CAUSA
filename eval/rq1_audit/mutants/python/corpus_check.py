"""Independent conversion check: v2 corpus JSON -> own model, compared with the converted input.

Reads only the corpus file named in each input's `source_file` and the input itself.
Does not use the converter. Corpus reading (own, from SEMANTICS §8/§12.3 and fixtures/README;
rules 1-3 as decided by the user for the converter at rule-audit 30cbbe0, implemented here
independently and tested on audit/tools/converter_fixtures C1-C3, test_converter_fixtures.py):
  - element name = symbol; band = has `uncertainty`; value = `fixed_value` or null;
    rule 3: a ROOT whose declared set has zero width is band false, value = its centre
  - rule 1: a relation without coefficient fields whose text is linear in its inputs is
    affine, implicit +-1 coefficients included (exact, symbolic)
  - rule 2: text mentions every input but is not affine -> nonlinear, NO issue note;
    an input the text does not mention -> unknown_gain WITH the issue note
  - rule edge  = relation whose operator is `<=` or `>=` (§12.3, syntactic); from = bounded, to = bound (§8)
  - physical   = every other relation; relations with the same target and the same expression
                 text are one equation whose inputs are their from-elements
  - form       = unknown_gain if some declared input is not mentioned in the expression
                 (by id or symbol) and has no affine_coeff; affine if operator `affine` and every
                 input has affine_coeff; nonlinear otherwise
For every rule-carrying element: (a) effective element after mapping, (b) sources reaching it
(and its effective base), (c) whether a non-linear (or unknown-gain) relation is at/upstream.

usage: python corpus_check.py <in_dir> -> results/conversion_check.csv
"""
import csv
import glob
import json
import os
import re
import sys
from collections import OrderedDict
from fractions import Fraction

from model import Model, eff_str, load, fmt

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))


def mentions(expr, eid, sym):
    rhs = expr.split("=", 1)[1] if "=" in expr else expr
    toks = set(re.findall(r"[A-Za-z_][A-Za-z_0-9]*", rhs))
    return eid in toks or sym in toks


def affine_form(expr, inputs, id2sym):
    """Rule 1 (user decision; converter rule-audit 30cbbe0, implemented here
    independently): an expression is read as an affine form, implicit +-1
    coefficients included, when it is linear in its declared inputs. Symbolic
    (sympy, exact rationals from the decimal text); element ids in the text are
    read as the symbols they name; inputs are replaced by placeholders first, so
    a name like `lambda` parses. Returns exact coefficients per input, or None."""
    import sympy as sp
    rhs = expr.split("=", 1)[1] if "=" in expr else expr
    toks = sorted(set(re.findall(r"[A-Za-z_][A-Za-z_0-9]*", rhs)), key=len, reverse=True)
    for t in toks:
        s = id2sym.get(t, t)
        if s in inputs:
            rhs = re.sub(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(t),
                         "zzv%dzz" % inputs.index(s), rhs)
    V = [sp.Symbol("zzv%dzz" % i) for i in range(len(inputs))]
    try:
        e = sp.sympify(rhs.replace("^", "**"), locals={str(v): v for v in V}, rational=True)
    except Exception:                                              # noqa: BLE001
        return None
    if e.free_symbols - set(V):
        return None
    out = []
    for v in V:
        g = sp.diff(e, v)
        if g.free_symbols or not g.is_Rational:
            return None
        out.append(Fraction(int(g.p), int(g.q)))
    return out


def from_corpus(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f, parse_float=Fraction, parse_int=Fraction)
    if isinstance(d, list):
        assert len(d) == 1, path
        d = d[0]
    return from_scenario(d)


def from_scenario(d):
    els = [e for m in d["models"] for e in m["elements"]]
    sym = {e["id"]: e["symbol"] for e in els}
    rels, eqs = [], OrderedDict()
    for r in d["consistency_relations"]:
        if r["operator"] in ("<=", ">="):
            rels.append({"id": r["id"], "kind": "rule_edge", "bounded": sym[r["from_element_id"]],
                         "bound": sym[r["to_element_id"]], "operator": r["operator"]})
        else:
            eqs.setdefault((r["to_element_id"], r["expression"]), []).append(r)
    targets = {sym[t] for (t, _) in eqs}
    elements = []
    for e in els:
        u = e.get("uncertainty")
        band, value = u is not None, e.get("fixed_value")
        if u is not None and e["symbol"] not in targets:
            # Rule 3: a ROOT with a zero-width declared set is a fixed value (its centre)
            z = u.get("zonotope", u)
            if all(Fraction(g) == 0 for g in (z.get("G") or [])):
                band, value = False, Fraction(z["center"])
        elements.append({"name": e["symbol"], "band": band, "value": value})
    for (t, expr), rs in eqs.items():
        inputs, coeffs, ids, unknown, fields = [], [], [], False, True
        for r in rs:
            fr = r["from_element_id"]
            ids.append(r["id"])
            if sym[fr] in inputs:
                continue
            inputs.append(sym[fr])
            c = r.get("affine_coeff")
            if isinstance(c, list):
                c = c[0] if c else None
            coeffs.append(c)
            if c is None:
                fields = False
                if not mentions(expr, fr, sym[fr]):
                    unknown = True
        rel = {"id": "+".join(ids), "kind": "physical", "target": sym[t], "inputs": inputs}
        if unknown:
            # Rule 2: an input the text does not mention -> unknown gain, with the issue note
            rel.update(form="unknown_gain", expr=expr,
                       issue="relation text without inputs (unknown gain)")
        elif fields:
            rel.update(form="affine", coeffs=coeffs, offset=0)
        else:
            af = affine_form(expr, inputs, sym)
            if af is not None:                    # Rule 1: implicit coefficients
                rel.update(form="affine", coeffs=af, offset=0)
            else:                                 # Rule 2: inputs mentioned, text not affine; no note
                rel.update(form="nonlinear", expr=expr)
        rels.append(rel)
    return {"elements": elements, "relations": rels, "rules": []}


def props(m, e):
    ef = m.eff(e)
    bases = sorted({x[2] for x in _leaves(ef) if x[0] == "lin"})
    return {
        "effective": eff_str(ef),
        "reach_element": " ".join(sorted(m.reach[e])),
        "reach_effective": " | ".join(" ".join(sorted(m.reach[b])) for b in bases),
        "nonlinear_upstream_element": str(m.lam_free[e]).lower(),
        "nonlinear_upstream_effective": " | ".join(str(m.lam_free[b]).lower() for b in bases),
        "issue_dependent": str(bool(m.issue_deps(e))).lower(),
    }


def _leaves(ef):
    return [ef] if ef[0] != "max" else [y for x in ef[1] for y in _leaves(x)]


def rel_sig(r):
    if r["kind"] == "rule_edge":
        return ("rule_edge", r["bounded"], r["bound"], r["operator"])
    c = tuple(fmt(x) for x in r["coeffs"]) if r["form"] == "affine" else None
    return ("physical", r["target"], tuple(r["inputs"]), r["form"], c)


def main():
    in_dir = sys.argv[1]
    rows, struct = [], []
    for p in sorted(glob.glob(os.path.join(in_dir, "*.json"))):
        name = os.path.splitext(os.path.basename(p))[0]
        conv = load(p)
        mine_d = from_corpus(os.path.join(REPO, conv["source_file"]))
        mc, mm = Model(conv), Model(mine_d)
        # structural diff: elements and relations
        ce = {e["name"]: (e["band"], e["value"]) for e in conv["elements"]}
        me = {e["name"]: (e["band"], e["value"]) for e in mine_d["elements"]}
        for n in sorted(set(ce) | set(me)):
            if ce.get(n) != me.get(n):
                struct.append((name, "element", n, str(ce.get(n)), str(me.get(n))))
        cr = {rel_sig(r)[:3] if r["kind"] == "physical" else rel_sig(r): rel_sig(r) for r in conv["relations"]}
        mr = {rel_sig(r)[:3] if r["kind"] == "physical" else rel_sig(r): rel_sig(r) for r in mine_d["relations"]}
        for k in sorted(set(cr) | set(mr), key=str):
            if cr.get(k) != mr.get(k):
                struct.append((name, "relation", str(k[:3]), str(cr.get(k)), str(mr.get(k))))
        seen = set()
        for r in conv["rules"]:
            e = r["element"]
            if e in seen:
                continue
            seen.add(e)
            rule_ids = "+".join(x["id"] for x in conv["rules"] if x["element"] == e)
            if e not in mm.el or e not in mc.el:
                rows.append({"input": name, "element": e, "rule_ids": rule_ids, "property": "exists",
                             "converted": str(e in mc.el), "corpus": str(e in mm.el), "differs": "true"})
                continue
            pc, pm = props(mc, e), props(mm, e)
            note_c = str(any(x.get("note") for x in conv["rules"] if x["element"] == e)).lower()
            pc["issue_dependent"] = note_c + " (rule note)" if pc["issue_dependent"] == "false" else pc["issue_dependent"]
            for k in pm:
                a, b = pc[k], pm[k]
                same = a == b or (k == "issue_dependent" and a.split(" ")[0] == b)
                rows.append({"input": name, "element": e, "rule_ids": rule_ids, "property": k,
                             "converted": a, "corpus": b, "differs": str(not same).lower()})
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    out = os.path.join(HERE, "results", "conversion_check.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["input", "element", "rule_ids", "property",
                                          "converted", "corpus", "differs"])
        w.writeheader()
        w.writerows(rows)
    out2 = os.path.join(HERE, "results", "conversion_structural_diff.csv")
    with open(out2, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["input", "kind", "key", "converted", "corpus"])
        w.writerows(struct)
    nd = sum(r["differs"] == "true" for r in rows)
    print(f"wrote {out}: {len(rows)} property rows over "
          f"{len({(r['input'], r['element']) for r in rows})} rule-carrying elements, {nd} differ")
    for r in rows:
        if r["differs"] == "true":
            print("  DIFF", r["input"], r["element"], r["property"], "| converted:", r["converted"],
                  "| corpus:", r["corpus"])
    print(f"wrote {out2}: {len(struct)} element/relation differences")
    for s in struct:
        print("  ", s)


if __name__ == "__main__":
    main()
