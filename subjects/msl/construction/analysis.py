"""Steps 1-3: binding relations, classification, structure statistics."""
import itertools, collections
from bindings import *

LIT = re.compile(r'^[-+]?[\d.]+(e[-+]?\d+)?$', re.I)


def key_of(b):
    """(owner, name) as used by derived.csv"""
    if b['kind'] == 'component':
        return (b['owner'], b['target'].split('.', 1)[1])
    return ('', b['target'])


def ast_ops(expr, args):
    """Nonlinear operators of the expression as WRITTEN (syntactic)."""
    e = expr.replace('^', '**')
    for a in sorted(args, key=len, reverse=True):
        e = re.sub(r'(?<![\w.])' + re.escape(a) + r'(?![\w])', sym(a), e)
    e = e.replace('Modelica.Constants.pi', 'pi')
    try:
        t = ast.parse(e, mode='eval').body
    except SyntaxError:
        return ['unparsed']
    names = {sym(a) for a in args}
    ops = set()

    def has(n):
        return any(isinstance(x, ast.Name) and x.id in names for x in ast.walk(n))

    def walk(n):
        if isinstance(n, ast.BinOp):
            if isinstance(n.op, ast.Mult) and has(n.left) and has(n.right):
                ops.add('product')
            if isinstance(n.op, ast.Div) and has(n.right):
                ops.add('division by parameter')
            if isinstance(n.op, ast.Pow) and has(n.left):
                ops.add('power')
            if isinstance(n.op, ast.Pow) and has(n.right):
                ops.add('exponent is parameter')
        if isinstance(n, ast.Call) and has(n):
            ops.add('function ' + getattr(n.func, 'id', '?'))
        for c in ast.iter_child_nodes(n):
            walk(c)
    walk(t)
    return sorted(ops)


def _deriv(e, x):
    """derivative; full simplify only when it is not already constant (cancel is far cheaper)"""
    g = sp.diff(e, x)
    if not g.free_symbols:
        return g
    g2 = sp.cancel(g)
    return g2 if not g2.free_symbols else g2


class Analysis:
    def __init__(self, name, s=None):
        self.s = s = s if s is not None else System(name)
        self.name = name
        D = {(r['owner'], r['name']): r for r in s.derived}
        self.D = D
        self.rel = []      # one per (target) binding with >=1 scalar param arg or constant computed
        for b in s.bindings:
            if LIT.match(b['expr'].replace(' ', '')) or b['expr'] in ('true', 'false'):
                continue
            if not b['args'] and not (b['kind'] == 'component' and not b['recs'] and not b['other'] == [] and False):
                pass
            self.rel.append(b)
        # relations that define a numeric parameter from parameter arguments
        self.param_rel = [b for b in s.bindings if b['args'] and self._numeric_target(b)]
        # symbolic form and classification
        for b in self.param_rel:
            b['sym'] = s.to_sympy(b['expr'], b['args'])
            self._classify(b)
        self.by_target = {b['target']: b for b in self.param_rel}

    def _numeric_target(self, b):
        # keep bindings whose arguments all carry a number (drops enum/record-valued ones)
        return all(fnum(self.s.pinfo[a]['value']) is not None for a in b['args'])

    def _classify(self, b):
        args = b['args']
        e = b['sym']
        b['ops'] = ast_ops(b['expr'], args)
        if e is None:
            b['cls'] = 'nonlinear'; b['coef'] = None; b['off'] = None
            b['ops'] = b['ops'] or ['conditional/unparsed']
            return
        xs = [sp.Symbol(sym(a)) for a in args]
        gs = [sp.simplify(sp.diff(e, x)) for x in xs]
        affine = all(not g.free_symbols for g in gs)
        b['partials'] = dict(zip(args, gs))
        if affine:
            b['cls'] = 'affine'
            b['coef'] = dict(zip(args, gs))
            b['off'] = sp.simplify(e.subs({x: 0 for x in xs}))
            b['ops'] = []
        else:
            b['cls'] = 'nonlinear'
            b['coef'] = None; b['off'] = None


class Structure:
    """Graph statistics for one Analysis, for one relation set."""

    def __init__(self, a, core_only=True):
        self.a = a; s = a.s
        self.core_only = core_only
        self.rels = [b for b in a.param_rel if (key_of(b) in a.D) or not core_only]
        self.defs = {b['target']: b for b in self.rels}
        self.succ = collections.defaultdict(set)
        for b in self.rels:
            for x in b['args']:
                self.succ[x].add(b['target'])
        self.roots = [k for k, r in s.iv.items()]                     # interval-carrying
        self.top_roots = [k for k in self.roots if k in s.top]
        self.local_roots = [k for k in self.roots if k not in s.top]

    def owner(self, key):
        o = key.split('.')[0] if '.' in key else ''
        return o if o in self.a.s.nodes else ''

    def desc(self, r):
        seen, st = set(), [r]
        while st:
            x = st.pop()
            for y in self.succ.get(x, ()):
                if y not in seen:
                    seen.add(y); st.append(y)
        return seen

    def npaths(self, r):
        """number of distinct directed paths r -> each node"""
        order = []
        seen = set()

        def visit(x):
            if x in seen: return
            seen.add(x)
            for y in self.succ.get(x, ()): visit(y)
            order.append(x)
        visit(r)
        cnt = {r: 1}
        for x in reversed(order):
            for y in self.succ.get(x, ()):
                cnt[y] = cnt.get(y, 0) + cnt.get(x, 0)
        cnt.pop(r, None)
        return cnt

    def full(self, key, memo=None):
        """expression of key in terms of root symbols (all intermediates substituted)"""
        memo = memo if memo is not None else {}
        if key in memo: return memo[key]
        b = self.defs.get(key)
        if b is None or b['sym'] is None:
            memo[key] = sp.Symbol(sym(key)); return memo[key]
        sub = {sp.Symbol(sym(x)): self.full(x, memo) for x in b['args']}
        memo[key] = b['sym'].xreplace(sub)
        return memo[key]

    def path_terms(self, r, e):
        """signed linearised contribution of each directed path r->e:
        product of one-hop partials evaluated at nominal values."""
        vals = self.nominal()
        out = []

        def rec(x, acc, trail):
            if x == e:
                out.append((trail, acc)); return
            for y in self.succ.get(x, ()):
                b = self.defs[y]
                p = b['partials'][x] if 'partials' in b else None
                if p is None: continue
                pv = float(p.subs(vals)) if p.free_symbols else float(p)
                rec(y, acc * pv, trail + [y])
        rec(r, 1.0, [r])
        return out

    def nominal(self):
        if not hasattr(self, '_nom'):
            self._nom = {sp.Symbol(sym(k)): fnum(r['value']) for k, r in self.a.s.pinfo.items()
                         if fnum(r['value']) is not None}
        return self._nom

    def hw(self, k):
        if k in getattr(self, 'hyp', {}): return self.hyp[k]
        r = self.a.s.iv[k]
        return (float(r['upper']) - float(r['lower'])) / 2


class Folded(Structure):
    """Structure restricted to UNCERTAIN arguments. An argument is uncertain if it
    is an interval-carrying parameter or has one upstream. Fixed arguments are
    frozen at their exact nominal value; the folded relation therefore lives on
    uncertain arguments only."""

    def __init__(self, a, core_only=True, hypothetical=None):
        super().__init__(a, core_only)
        s = a.s
        self.hyp = {}
        if hypothetical:      # extra roots with placeholder half-width eps*|nominal|
            for k, r in s.pinfo.items():
                if k in s.top and k not in self.roots and k not in self.defs                         and fnum(r['value']) not in (None, 0.0) and r['class'] != 'unclassified_skip':
                    self.hyp[k] = hypothetical * abs(fnum(r['value']))
            self.roots = self.roots + sorted(self.hyp)
        # uncertain set U (forward closure of interval-carrying keys)
        self.U = set(self.roots)
        for r in self.roots:
            self.U |= self.desc(r)
        # exact nominal of every key
        lit = {}
        for k, r in s.pinfo.items():
            v = r['value']
            if v not in ('', None):
                try: lit[k] = sp.Rational(v)
                except Exception: pass
        self.lit = lit
        self._ex = {}
        # folded relations
        self.frel = []
        for b in self.rels:
            ua = [x for x in b['args'] if x in self.U]
            if not ua or b['sym'] is None:
                continue
            fixed = {sp.Symbol(sym(x)): self.exact(x) for x in b['args'] if x not in self.U}
            e = b['sym'].xreplace(fixed)
            xs = [sp.Symbol(sym(x)) for x in ua]
            gs = {x: _deriv(e, sp.Symbol(sym(x))) for x in ua}
            aff = all(not g.free_symbols for g in gs.values())
            f = dict(target=b['target'], key=key_of(b), owner=b['owner'], expr=b['expr'],
                     uargs=ua, sym=e, partials=gs, affine=aff, orig=b,
                     ops=[] if aff else ast_ops(b['expr'], ua),
                     coef=gs if aff else None,
                     off=sp.simplify(e.subs({x: 0 for x in xs})) if aff else None)
            self.frel.append(f)
        self.fdefs = {f['target']: f for f in self.frel}
        self.fsucc = collections.defaultdict(set)
        for f in self.frel:
            for x in f['uargs']:
                self.fsucc[x].add(f['target'])

    def exact(self, key):
        if key in self._ex: return self._ex[key]
        b = self.defs.get(key)
        if b is not None and b['sym'] is not None:
            sub = {sp.Symbol(sym(x)): self.exact(x) for x in b['args']}
            v = b['sym'].xreplace(sub)
        else:
            v = self.lit.get(key, sp.Symbol(sym(key)))
        self._ex[key] = v
        return v

    # full expression in uncertain roots, fixed parts frozen exactly
    def ufull(self, key, memo=None):
        memo = memo if memo is not None else {}
        if key in memo: return memo[key]
        f = self.fdefs.get(key)
        if f is None:
            memo[key] = sp.Symbol(sym(key)); return memo[key]
        sub = {sp.Symbol(sym(x)): self.ufull(x, memo) for x in f['uargs']}
        memo[key] = f['sym'].xreplace(sub)
        return memo[key]

    def uroots_of(self, key):
        """interval-carrying roots reaching key"""
        return sorted(r for r in self.roots if key in self.udesc(r))

    def udesc(self, r):
        seen, st = set(), [r]
        while st:
            x = st.pop()
            for y in self.fsucc.get(x, ()):
                if y not in seen:
                    seen.add(y); st.append(y)
        return seen

    def unpaths(self, r):
        order, seen = [], set()

        def visit(x):
            if x in seen: return
            seen.add(x)
            for y in self.fsucc.get(x, ()): visit(y)
            order.append(x)
        visit(r)
        cnt = {r: 1}
        for x in reversed(order):
            for y in self.fsucc.get(x, ()):
                cnt[y] = cnt.get(y, 0) + cnt[x]
        cnt.pop(r, None)
        return cnt

    def upath_terms(self, r, e):
        nom = {sp.Symbol(sym(k)): float(v) for k, v in self.lit.items()}
        # nominal of derived keys
        for k in list(self.defs):
            try: nom[sp.Symbol(sym(k))] = float(self.exact(k))
            except Exception: pass
        out = []

        def rec(x, acc, trail):
            if x == e:
                out.append((trail, acc)); return
            for y in self.fsucc.get(x, ()):
                p = self.fdefs[y]['partials'][x]
                pv = float(p.subs(nom)) if p.free_symbols else float(p)
                rec(y, acc * pv, trail + [y])
        rec(r, 1.0, [r])
        return out

    def nomf(self, key):
        return float(self.exact(key))
