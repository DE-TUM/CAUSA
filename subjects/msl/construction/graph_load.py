"""Adapter for icsa_reconvergence_scenarios_v0.2: graph.csv (the scanner's binding graph)
-> a System-like object for the existing Analysis/Folded/converter code.

graph.csv gives every node's binding text and direct depends_on. Fixed roots carry a literal
binding, so nominals are obtained by evaluating the graph (no fitting). Conditionals
(`if C1 == "D" then 1 else sqrt(3)`) are resolved at the nominal value of their structural
inputs; string/bool nodes are constants, not arguments. Nodes whose binding calls something
that cannot be evaluated (fill, unresolved library functions) are marked unresolved and
every element downstream of one is reported as having an incomplete ancestry.
"""
import csv, glob, json, math, os, re
import sympy as sp
from bindings import System, ID, sym, KEYWORDS, CONSTS

RECON2 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'recon2', 'icsa_reconvergence_scenarios_v0.2')
LIT = re.compile(r'^\s*[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?\s*$')
PURE = {'sqrt', 'sin', 'cos', 'tan', 'exp', 'log', 'abs', 'atan', 'asin', 'acos', 'sinh', 'cosh', 'tanh', 'min', 'max'}


def folders():
    return [(cls, os.path.basename(d), d) for cls in ('strong', 'usable')
            for d in sorted(glob.glob(os.path.join(RECON2, cls, '*')))]


def _match(s, i):
    d = 0
    for j in range(i, len(s)):
        d += (s[j] == '(') - (s[j] == ')')
        if d == 0: return j
    raise ValueError('unbalanced')


def _words(s):
    """yield (word, start, end, depth) for if/then/else/elseif at any depth"""
    d = 0
    for m in re.finditer(r'\(|\)|\b(if|then|elseif|else)\b', s):
        t = m.group(0)
        if t == '(': d += 1
        elif t == ')': d -= 1
        else: yield t, m.start(), m.end(), d


def resolve_if(s, truth):
    """Replace every if-expression by its selected branch. truth(cond_text) -> bool."""
    # innermost-first: repeatedly resolve the deepest if
    while True:
        ws = list(_words(s))
        ifs = [w for w in ws if w[0] == 'if']
        if not ifs: return s
        w = max(ifs, key=lambda x: x[3])            # deepest
        i0, i1, dep = w[1], w[2], w[3]
        # end of this if-expression: closing paren at depth dep-1 or end of string
        end = len(s); d = 0
        for j in range(i1, len(s)):
            if s[j] == '(': d += 1
            elif s[j] == ')':
                if d == 0: end = j; break
                d -= 1
        seg = s[i1:end]
        segs, d, pos, kw = [], 0, 0, 'if'
        for m in re.finditer(r'\(|\)|\b(then|elseif|else)\b', seg):
            t = m.group(0)
            if t == '(': d += 1
            elif t == ')': d -= 1
            elif d == 0:
                segs.append((kw, seg[pos:m.start()])); kw, pos = t, m.end()
        segs.append((kw, seg[pos:]))
        # segs: (if|elseif, cond), (then, A), ..., (else, B)
        chosen, i = None, 0
        while i < len(segs):
            kind, txt = segs[i]
            if kind in ('if', 'elseif'):
                if truth(txt): chosen = segs[i + 1][1]; break
                i += 2
            elif kind == 'else':
                chosen = txt; break
            else:
                i += 1
        s = s[:i0] + '(' + chosen.strip() + ')' + s[end:]


class GraphSystem(System):
    def __init__(self, cls, fqn, d):
        self.cls, self.name, self.dir = cls, fqn, d
        sj = json.load(open(os.path.join(d, 'system.json'), encoding='utf-8'))
        self.nodes = {m['id']: dict(model_id=m['id'], type=m['type'], domain='') for m in sj['models']}
        rows = list(csv.DictReader(open(os.path.join(d, 'graph.csv'), encoding='utf-8')))
        seen, self.rows = set(), {}
        for r in rows:
            self.rows.setdefault(r['node'], r)                 # graph.csv repeats some nodes
        self.records = {k.split('.')[0] for k, r in self.rows.items() if r['kind'] == 'record'}
        self.iv = {}
        for k, r in self.rows.items():
            if r['interval_root'] == 'root':
                self.iv[k] = dict(name=k, value=r['value'], lower=r['lower'], upper=r['upper'], tier=r['tier'],
                                  rule=r['rule'], unit=r['unit'], reference='', owner_kind=r['kind'])
        self.top = {k for k, r in self.iv.items() if r['owner_kind'] in ('system', 'record')}
        self._nom = {}; self.unresolved = {}; self.assumed = []
        self._build()

    # ---- qualification ---------------------------------------------------------------
    def _qual(self, node):
        r = self.rows[node]; b = r['binding']
        # Modelica.Constants members the package does not list as nodes; values from MSL 4.2.0 dev commit 4c40388d, Modelica/Constants.mo:
        #   g_n  = 9.80665         (line 38)
        #   mu_0 = 1.25663706212e-6 (line 55; NOT 4*pi*1e-7 in this library version)
        b = re.sub(r'(?<![\w.])(?:Modelica\.Constants\.)?mu_0(?![\w])', '1.25663706212e-6', b)
        b = re.sub(r'(?<![\w.])(?:Modelica\.Constants\.)?g_n(?![\w])', '9.80665', b)
        deps = set(filter(None, r['depends_on'].split(';')))
        rec = node.split('.')[0] if r['kind'] == 'record' else None
        out, last, args, other = [], 0, [], []
        strs = [(m.start(), m.end()) for m in re.finditer(r'"[^"]*"', b)]
        for m in ID.finditer(b):
            if any(a <= m.start() < e for a, e in strs): continue      # inside a string literal
            tok = m.group(0); after = b[m.end():].lstrip()[:1]
            out.append(b[last:m.start()]); last = m.end()
            if after == '(':
                other.append(('function', tok)); out.append(tok); continue
            if tok in KEYWORDS or tok in CONSTS or tok in ('pi',):
                out.append(tok); continue
            cands = ([f'{rec}.{tok}'] if rec else []) + [tok]
            hit = next((c for c in cands if c in deps), None)
            if hit is None:
                other.append(('unresolved', tok)); out.append(tok)
            else:
                args.append(hit); out.append(hit)
        out.append(b[last:])
        return ''.join(out), sorted(set(args)), other

    def _nominal(self, node):
        """Python value (float/str/bool) or None if unresolved."""
        if node in self._nom: return self._nom[node]
        self._nom[node] = None                                   # cycle guard
        r = self.rows.get(node)
        if r is None: return None
        q, args, other = self._qual(node)
        val = None
        ms = re.fullmatch(r'\s*Modelica\.Utilities\.Strings\.substring\(\s*(\w+)\.VectorGroup\s*,\s*(\d+)\s*,\s*(\d+)\s*\)\s*', r['binding'])
        if ms and ms.group(1) in self.nodes:
            # VectorGroup is a parameter of the component CLASS (not shipped); its value is encoded in the class name (Dy01, Dd00, ...)
            vg = self.nodes[ms.group(1)]['type'].split('.')[-1]
            if re.fullmatch(r'[DdYyZz]{2}\d\d', vg):
                self._nom[node] = vg[int(ms.group(2)) - 1:int(ms.group(3))].upper()
                self.assumed.append((node, f'VectorGroup from type name {vg}'))
                return self._nom[node]
        try:
            if any(k == 'function' and t.split('.')[-1] not in PURE | {'from_rpm'} for k, t in other) or r['unresolved_calls']:
                self.unresolved[node] = r['unresolved_calls'] or 'call'
            elif any(k == 'unresolved' for k, _ in other):
                self.unresolved[node] = 'unresolved name'
            else:
                val = self._eval(q, args)
        except Exception as ex:
            self.unresolved[node] = f'eval: {ex}'
        self._nom[node] = val
        return val

    def _py(self, text, args):
        t = text
        for a in sorted(args, key=len, reverse=True):
            t = re.sub(r'(?<![\w.])' + re.escape(a) + r'(?![\w])', f'_v[{a!r}]', t)
        t = re.sub(r'Modelica\.Math\.', '', t)
        t = t.replace('Modelica.Constants.pi', 'pi').replace('<>', '!=').replace('^', '**')
        t = re.sub(r'\bfrom_rpm\(', '_rpm(', re.sub(r'Modelica\.Units\.Conversions\.', '', t))
        t = re.sub(r'\btrue\b', 'True', t); t = re.sub(r'\bfalse\b', 'False', t)
        t = re.sub(r'\bnot\b', ' not ', t)
        return t

    def _env(self, args):
        env = {}
        for a in args:
            v = self._nominal(a)
            if v is None: raise ValueError(f'unresolved input {a}')
            env[a] = v
        return env

    def _eval(self, q, args):
        env = self._env(args)
        g = dict(_v=env, pi=math.pi, sqrt=math.sqrt, sin=math.sin, cos=math.cos, tan=math.tan, exp=math.exp,
                 log=math.log, abs=abs, atan=math.atan, asin=math.asin, acos=math.acos, sinh=math.sinh,
                 cosh=math.cosh, tanh=math.tanh, min=min, max=max, _rpm=lambda x: x * 2 * math.pi / 60)
        truth = lambda c: bool(eval(self._py(c, args), g))
        q2 = resolve_if(q, truth)
        s = q2.strip()
        if re.fullmatch(r'"[^"]*"', s): return s.strip('"')
        if s in ('true', 'false'): return s == 'true'
        return float(eval(self._py(q2, args), g))

    def _build(self):
        K = list(self.rows)
        for k in K: self._nominal(k)
        self.bindings, self.derived = [], []
        self.qexpr = {}
        for k in K:
            r = self.rows[k]
            if LIT.match(r['binding']) or self._nominal(k) is None or not isinstance(self._nominal(k), float):
                continue
            q, args, other = self._qual(k)
            truth = None
            env = self._env(args)
            g = dict(_v=env, pi=math.pi)
            q2 = resolve_if(q, lambda c: bool(eval(self._py(c, args), dict(g, sqrt=math.sqrt))))
            num_args = sorted({a for a in set(args) if isinstance(self._nominal(a), float) and not isinstance(self._nominal(a), bool)
                               and re.search(r'(?<![\w.])' + re.escape(a) + r'(?![\w])', q2)})
            # constants folded: non-numeric or absent-after-resolution arguments are dropped from args
            q2 = re.sub(r'Modelica\.Math\.', '', q2)
            q2 = re.sub(r'Modelica\.Units\.Conversions\.from_rpm\(([^()]*)\)', r'((\1)*2*pi/60)', q2)
            comp = k.split('.')[0] if r['kind'] == 'model' else ''
            name = k.split('.', 1)[1] if r['kind'] == 'model' else k
            self.bindings.append(dict(target=k, expr=q2, owner=comp,
                                      kind={'model': 'component'}.get(r['kind'], r['kind']),
                                      args=num_args, recs=[], other=other, in_params=True, raw=r['binding'],
                                      dropped_args=sorted(set(args) - set(num_args))))
            self.derived.append(dict(owner=comp, name=name, value=repr(self._nominal(k)), depends_on=r['depends_on'],
                                     expression=r['binding'], unit=r['unit']))
        self.pinfo = {}
        for k in K:
            v = self._nominal(k)
            if isinstance(v, float):
                self.pinfo[k] = dict(value=repr(v), unit=self.rows[k]['unit'], role='', **{'class': 'physical'},
                                     owner_kind=self.rows[k]['kind'])
        self.params, self.intervals = [], []
        # elements whose ancestry touches an unresolved node
        self.incomplete = set()
        succ = {}
        for k in K:
            for a in filter(None, self.rows[k]['depends_on'].split(';')): succ.setdefault(a, []).append(k)
        st = list(self.unresolved)
        while st:
            x = st.pop()
            for y in succ.get(x, ()):
                if y not in self.incomplete: self.incomplete.add(y); st.append(y)


def load_all():
    return [GraphSystem(c, n, d) for c, n, d in folders()]
