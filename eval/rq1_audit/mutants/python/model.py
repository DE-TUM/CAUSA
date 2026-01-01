"""Rule-audit implementation B (Python, exact): model, mapping, definedness.

Built only from audit/fixtures/README.md, SEMANTICS.md and the 12.8 proposal.
Reads the fixture schema (fixtures and converted v2 inputs alike).
Numbers are parsed from the JSON text as exact rationals (Fraction).
"""
import json
from fractions import Fraction
from collections import defaultdict


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f, parse_float=Fraction, parse_int=Fraction)


def src_items(eps):
    """src eps is {source: eps} in the fixtures and [{source, eps}] in the v2 inputs."""
    if isinstance(eps, dict):
        return list(eps.items())
    return [(d["source"], d["eps"]) for d in eps]


class Model:
    def __init__(self, d):
        self.d = d
        self.el = {e["name"]: e for e in d["elements"]}
        self.phys = [r for r in d["relations"] if r["kind"] == "physical"]
        self.redges = [r for r in d["relations"] if r["kind"] == "rule_edge"]
        self.defs = defaultdict(list)          # target -> physical relations
        for r in self.phys:
            self.defs[r["target"]].append(r)
        self.bounds_of = defaultdict(list)     # bound -> bounded elements
        for r in self.redges:
            self.bounds_of[r["bound"]].append(r["bounded"])
        self.roots = [n for n in self.el if not self.defs.get(n)]
        self.sources = sorted(n for n in self.roots if self.el[n]["band"])
        # ancestors (relation graph only, rule edges excluded); e is its own ancestor
        self._anc = {}
        self.reach = {n: {s for s in self.sources if s in self.anc(n)} for n in self.el}
        self.lam_free = {n: self._lam_free(n) for n in self.el}

    def anc(self, n):
        if n not in self._anc:
            seen, stack = {n}, [n]
            while stack:
                x = stack.pop()
                for r in self.defs.get(x, []):
                    for u in r["inputs"]:
                        if u not in seen:
                            seen.add(u)
                            stack.append(u)
            self._anc[n] = seen
        return self._anc[n]

    def _lam_free(self, n):
        """a(lambda) is free iff some relation at or upstream of n is not known linear."""
        for x in self.anc(n):
            for r in self.defs.get(x, []):
                if r["form"] != "affine":
                    return True
        return False

    def has_def(self, n):
        return bool(self.defs.get(n))

    def is_source(self, n):
        return n in self.sources

    # ---- mapping ----------------------------------------------------------
    def affine_map(self, v):
        """(u, |m|) if v's only equation is one affine relation with one input."""
        rs = self.defs.get(v, [])
        if len(rs) != 1:
            return None
        r = rs[0]
        if r["form"] != "affine" or len(r["inputs"]) != 1:
            return None
        return r["inputs"][0], abs(Fraction(r["coeffs"][0]))

    def eff(self, e, _depth=0):
        """Effective arriving/contribution quantity of e.

        ('lin', k, b): r_e = k r_b, a_e(s) = k a_b(s), a_e(lam) = k a_b(lam)
        ('zero', anchor): all zero (m = 0 somewhere on the chain)
        ('max', [eff...]): several rule edges into e
        """
        if _depth > 1000:
            raise RuntimeError("mapping cycle at " + e)
        bs = self.bounds_of.get(e, [])
        if len(bs) == 1:
            return self.eff(bs[0], _depth + 1)
        if len(bs) > 1:
            return ("max", [self.eff(x, _depth + 1) for x in bs])
        am = self.affine_map(e)
        if am is not None:
            u, k = am
            if k == 0:
                return ("zero", e)
            sub = self.eff(u, _depth + 1)
            return scale(sub, k)
        return ("lin", Fraction(1), e)

    def resolve_bound(self, e):
        """Follow single rule edges (pass-through). Returns (element, multi_flag)."""
        seen = set()
        while True:
            bs = self.bounds_of.get(e, [])
            if len(bs) == 1 and e not in seen:
                seen.add(e)
                e = bs[0]
                continue
            return e, len(bs) > 1

    def arr_defined(self, e):
        """Arriving reading definedness after pass-through; returns list of reasons (empty = defined)."""
        x, multi = self.resolve_bound(e)
        if multi:
            out = []
            for b in self.bounds_of[x]:
                out += self.arr_defined(b)
            return sorted(set(out))
        if self.is_source(x) or self.has_def(x):
            return []
        if self.el[x]["value"] is not None:
            return []
        return ["arr_undefined_no_value"]

    def ret_status(self, e):
        """('ok', None) | ('undefined', reasons) | ('not_modelled', None) for rho_e."""
        x, multi = self.resolve_bound(e)
        if multi:
            return ("not_modelled", None)
        reasons = self.ret_reasons(x)
        return ("undefined", reasons) if reasons else ("ok", None)

    def ret_reasons(self, x):
        """OQ-12 (rule-audit a180020; SEMANTICS 12.1 third amendment + 3a40646,
        approved 2026-10-01): rho_x is defined iff x has >= 1 value limit (a rule
        edge with x on the bounded side), every limit's bound a fixed value. No
        defining relation is required (roots included). A declared band never
        defines it."""
        reasons = []
        lims = [r["bound"] for r in self.redges if r["bounded"] == x]
        if not lims:
            reasons.append("ret_no_specification")
        elif any(self.el[b]["band"] or self.el[b]["value"] is None for b in lims):
            reasons.append("ret_limit_not_fixed")
        return reasons

    def rho_ref(self, e):
        """How rho_e is represented (rho assumed defined).

        ('base', b)          rho of base element b
        ('own', v, k, b)     v's own variable, 0 <= rho_v <= k r_b (affine-mapped v, m != 0)
        ('zero', anchor)
        """
        x, _ = self.resolve_bound(e)
        am = self.affine_map(x)
        if am is None:
            return ("base", x)
        ef = self.eff(x)
        if ef[0] == "zero":
            return ("zero", ef[1])
        return ("own", x, ef[1], ef[2])

    def issue_deps(self, e):
        """Issue texts of relations e depends on (backwards through rule edges and relations)."""
        seen, stack, issues = {e}, [e], []
        while stack:
            x = stack.pop()
            nxt = list(self.bounds_of.get(x, []))
            for r in self.defs.get(x, []):
                if r.get("issue"):
                    issues.append(r["issue"])
                nxt += r["inputs"]
            for y in nxt:
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        return sorted(set(issues))


def scale(ef, k):
    if ef[0] == "lin":
        return ("lin", ef[1] * k, ef[2])
    if ef[0] == "zero":
        return ef
    return ("max", [scale(x, k) for x in ef[1]])


def eff_str(ef):
    if ef[0] == "lin":
        return f"{ef[2]}*{fmt(ef[1])}" if ef[1] != 1 else ef[2]
    if ef[0] == "zero":
        return f"0@{ef[1]}"
    return "max(" + ",".join(eff_str(x) for x in ef[1]) + ")"


def fmt(q):
    q = Fraction(q)
    if q.denominator == 1:
        return str(q.numerator)
    f = float(q)
    return repr(f) if Fraction(repr(f)) == q else f"{q.numerator}/{q.denominator}"
