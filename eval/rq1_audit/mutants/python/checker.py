"""Rule-audit implementation B: exact decisions with z3 (QF_LRA, rationals)."""
from fractions import Fraction
from itertools import combinations
import z3

from model import Model, src_items

MUS_MAX_RULES = 16
ASSUMPTION = ("assumes every reading treated as defined is defined "
              "(L_e cap D_e non-empty is not decidable before propagation)")


def Q(x):
    x = Fraction(x)
    return z3.RealVal(f"{x.numerator}/{x.denominator}")


def leaves(ef):
    return [ef] if ef[0] != "max" else [y for x in ef[1] for y in leaves(x)]


class Vars:
    def __init__(self):
        self.v = {}

    def get(self, *key):
        if key not in self.v:
            self.v[key] = z3.Real("|" + ":".join(str(k) for k in key) + "|")
        return self.v[key]


# ---- rule status --------------------------------------------------------------
def atoms(phi):
    if phi["op"] in ("and", "or"):
        return [a for x in phi["args"] for a in atoms(x)]
    return [phi]


def rule_status(m: Model, rule):
    e = rule["element"]
    if e not in m.el:
        return "undefined", ["unknown_element"]
    und, nm = [], False
    for a in atoms(rule["phi"]):
        if a["op"] == "src":
            for s, _ in src_items(a["eps"]):
                if s not in m.sources:
                    und.append("malformed_src")
            if m.eff(e)[0] == "max":
                nm = True
        elif a["k"] == "arr":
            und += m.arr_defined(e)
        elif a["k"] == "ret":
            st, rs = m.ret_status(e)
            if st == "undefined":
                und += rs
            elif st == "not_modelled":
                nm = True
        else:
            raise ValueError(a)
    if und:
        order = ["ret_no_defining_relation", "ret_no_specification", "ret_limit_not_fixed",
                 "arr_undefined_no_value",
                 "malformed_src", "unknown_element"]
        und = sorted(set(und), key=order.index)
        return "undefined", und
    if nm:
        return "not_modelled", []
    return "defined", []


# ---- encoding -----------------------------------------------------------------
class Enc:
    """Encodes defined rules of one model; records bases and extra facts per rule."""

    def __init__(self, m: Model):
        self.m, self.V = m, Vars()

    def r_term(self, ef):
        if ef[0] == "zero":
            return Q(0)
        return Q(ef[1]) * self.V.get("r", ef[2])

    def rho_term(self, e, bases, extra):
        ref = self.m.rho_ref(e)
        if ref[0] == "base":
            bases.add(ref[1])
            return self.V.get("rho", ref[1])
        if ref[0] == "zero":
            bases.add(ref[1])
            return Q(0)
        _, v, k, b = ref
        bases.add(b)
        rv = self.V.get("rho_own", v)
        extra.append(rv >= 0)
        extra.append(rv <= Q(k) * self.V.get("r", b))
        return rv

    def phi(self, e, p, bases, extra):
        op = p["op"]
        if op == "and":
            return z3.And([self.phi(e, x, bases, extra) for x in p["args"]])
        if op == "or":
            return z3.Or([self.phi(e, x, bases, extra) for x in p["args"]])
        if op == "src":
            ef = self.m.eff(e)
            out = []
            for s, eps in src_items(p["eps"]):
                if ef[0] == "zero":
                    bases.add(ef[1])
                    out.append(Q(0) <= Q(eps))
                else:
                    bases.add(ef[2])
                    out.append(Q(ef[1]) * self.V.get("a", ef[2], s) <= Q(eps))
            return z3.And(out)
        if p["k"] == "arr":
            lv = leaves(self.m.eff(e))
            for x in lv:
                bases.add(x[1] if x[0] == "zero" else x[2])
            if op == "mag":
                return z3.And([self.r_term(x) <= Q(p["eps"]) for x in lv])
            return z3.Or([self.r_term(x) > 0 for x in lv])
        t = self.rho_term(e, bases, extra)
        return t <= Q(p["eps"]) if op == "mag" else t > 0

    def facts(self, b):
        m, V = self.m, self.V
        if b not in m.el or m.affine_map(b) is not None:   # constant-zero anchor
            return []
        f = []
        for s in m.sources:
            a = V.get("a", b, s)
            f.append(a >= 0)
            if s not in m.reach[b]:
                f.append(a == 0)
        L = V.get("lam", b)
        f.append(L >= 0)
        if not m.lam_free[b]:
            f.append(L == 0)
        r = V.get("r", b)
        if m.is_source(b) or m.has_def(b):
            f += [r >= 0, r <= z3.Sum([V.get("a", b, s) for s in m.sources] + [L])]
        elif m.el[b]["value"] is not None:
            f.append(r == 0)
        if not m.ret_reasons(b):                       # OQ-12: >= 1 fixed value limit
            rho = V.get("rho", b)
            f += [rho >= 0, rho <= r]
        return f


# ---- decisions ----------------------------------------------------------------
def sat(fs):
    s = z3.SolverFor("QF_LRA")
    s.add(fs)
    res = s.check()
    if res == z3.unknown:
        raise RuntimeError("z3 unknown")
    return res == z3.sat


def decide_group(facts, forms, ids):
    """forms: {id: z3 formula}. Returns dict with contradiction, mus, redundancy, equivalence."""
    allf = [forms[i] for i in ids]
    contra = not sat(facts + allf)
    out = {"contradiction": contra, "mus": [], "redundancy": {}, "equivalence_classes": []}
    if contra:
        if len(ids) > MUS_MAX_RULES:
            raise RuntimeError("group too large for MUS enumeration")
        found = []
        for k in range(1, len(ids) + 1):
            for sub in combinations(ids, k):
                if any(set(mu) <= set(sub) for mu in found):
                    continue
                if not sat(facts + [forms[i] for i in sub]):
                    found.append(sub)
        out["mus"] = [sorted(mu) for mu in found]
        out["redundancy"] = {i: "not_assessed" for i in ids}
        return out
    for q in ids:
        others = [forms[i] for i in ids if i != q]
        if sat(facts + others + [z3.Not(forms[q])]):
            out["redundancy"][q] = "irredundant"
        elif not sat(facts + [z3.Not(forms[q])]):
            out["redundancy"][q] = "vacuous"
        else:
            out["redundancy"][q] = "redundant"
    # equivalence classes under the facts
    parent = {i: i for i in ids}

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for q1, q2 in combinations(ids, 2):
        if find(q1) == find(q2):
            continue
        if not sat(facts + [forms[q1], z3.Not(forms[q2])]) and \
           not sat(facts + [forms[q2], z3.Not(forms[q1])]):
            parent[find(q2)] = find(q1)
    cls = {}
    for i in ids:
        cls.setdefault(find(i), []).append(i)
    out["equivalence_classes"] = sorted(sorted(c) for c in cls.values() if len(c) >= 2)
    return out


def audit(d):
    m = Model(d)
    enc = Enc(m)
    rules = {}
    per = {}
    for r in d["rules"]:
        st, reasons = rule_status(m, r)
        issues = m.issue_deps(r["element"]) if r["element"] in m.el else []
        rules[r["id"]] = {"element": r["element"], "status": st, "reasons": reasons,
                          "group": None, "redundancy": None,
                          "corpus_issue": bool(issues), "issues": issues,
                          "note": r.get("note", "")}
        if st == "defined":
            bases, extra = set(), []
            f = enc.phi(r["element"], r["phi"], bases, extra)
            per[r["id"]] = (f, bases, extra)
    # union-find over base elements
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            x = parent[x]
        return x
    for rid, (_, bases, _) in per.items():
        bl = sorted(bases)
        for b in bl:
            find(b)
        for b in bl[1:]:
            parent[find(b)] = find(bl[0])
    groups = {}
    for rid, (_, bases, _) in per.items():
        root = find(next(iter(bases)))
        groups.setdefault(root, []).append(rid)
    gout = []
    for root, ids in groups.items():
        base_els = sorted(b for b in parent if find(b) == root)
        facts = []
        for b in base_els:
            facts += enc.facts(b)
        for i in ids:
            facts += per[i][2]
        forms = {i: per[i][0] for i in ids}
        ids = sorted(ids)
        dec = decide_group(facts, forms, ids)
        for i in ids:
            rules[i]["group"] = base_els
            rules[i]["redundancy"] = dec["redundancy"][i]
        gout.append({"base_elements": base_els, "rules": ids, **{k: dec[k] for k in
                     ("contradiction", "mus", "equivalence_classes")}})
    gout.sort(key=lambda g: g["base_elements"])
    # P-A1 (rule-audit 151e77b): a redundant or vacuous rule that contains a ret
    # atom, and every member of an equivalence class with such a member, is
    # conditional on definedness (B_e may be empty after propagation).
    # Contradictions are never conditional.
    has_ret = {r["id"]: any(a.get("k") == "ret" for a in atoms(r["phi"]) if a["op"] != "src")
               for r in d["rules"]}
    for rid in rules:
        rules[rid]["conditional"] = False if rules[rid]["status"] == "defined" else None
    for g in gout:
        if g["contradiction"]:
            continue
        cond = {q for q in g["rules"] if rules[q]["redundancy"] in ("redundant", "vacuous") and has_ret[q]}
        for c in g["equivalence_classes"]:
            if cond & set(c):
                cond |= set(c)
        for q in cond:
            rules[q]["conditional"] = True
    return {"rules": rules, "groups": gout, "model": m}
