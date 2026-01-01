"""Negative controls: disable one fact/mapping at a time; the fixtures must catch each."""
import glob, os, io, contextlib
import model, checker
from run import compare
HERE = os.path.dirname(os.path.abspath(__file__))
FX = sorted(glob.glob(os.path.join(HERE, "..", "fixtures", "*.json")))

def fails():
    out = []
    for p in FX:
        d = model.load(p)
        try:
            if compare(d, checker.audit(d)):
                out.append(d["id"])
        except Exception as e:
            out.append(d["id"] + "(err)")
    return out

orig_facts, orig_eff, orig_map, orig_lam = checker.Enc.facts, model.Model.eff, model.Model.affine_map, model.Model._lam_free
def facts_no_unreach(self, b):
    return [f for f in orig_facts(self, b) if not (z3is_eq0(f) and "a:" in str(f))]
import z3
def z3is_eq0(f): return z3.is_eq(f) and str(f.arg(1)) == "0"
ABL = {
  "no a(s)=0 for unreachable s": ("facts", facts_no_unreach),
  "no a(lambda)=0": ("facts", lambda self, b: [f for f in orig_facts(self, b) if not (z3is_eq0(f) and "lam:" in str(f))]),
  "no rho<=r": ("facts", lambda self, b: [f for f in orig_facts(self, b) if not ("rho:" in str(f) and "<=" in str(f) and "r:" in str(f))]),
  "no affine mapping": ("map", lambda self, v: None),
  "signed m (no abs)": ("map", lambda self, v: (lambda am: None if am is None else (am[0], am[1] * (-1 if self.defs[v][0]["coeffs"][0] < 0 else 1)))(orig_map(self, v))),
  "unknown gain treated linear": ("lam", lambda self, n: any(r["form"] == "nonlinear" for x in self.anc(n) for r in self.defs.get(x, []))),
}
for name, (kind, fn) in ABL.items():
    if kind == "facts": checker.Enc.facts = fn
    if kind == "map": model.Model.affine_map = fn
    if kind == "lam": model.Model._lam_free = fn
    print(f"{name:32s} caught by: {fails()}")
    checker.Enc.facts, model.Model.affine_map, model.Model._lam_free = orig_facts, orig_map, orig_lam
