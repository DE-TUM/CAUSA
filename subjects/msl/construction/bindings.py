"""Step 1: extract parameter bindings from source.mo and cross-check derived.csv.

Everything here is derived from the package files; nothing is computed by
MMSCORE. Symbols use '__' for '.' so they survive sympy and the MMSCORE
equation_key tokenizer (letters, digits, underscore only).
"""
import csv, math, os, re, ast
import sympy as sp
from sympy.parsing.sympy_parser import parse_expr
from mo_parse import body_statements, parse_decl, split_top, KEYWORDS

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    'icsa_scenarios_v0.1', 'scenarios')
SYSTEMS = ['CauerLowPassOPV', 'RobotR3_Motor', 'PreLoad', 'CompareTransformers',
           'IndirectCooling', 'TwoMass', 'AdvancedSolenoid',
           'IncompressibleFluidNetwork']
FUNCS = {'sqrt': sp.sqrt, 'sin': sp.sin, 'cos': sp.cos, 'tan': sp.tan,
         'exp': sp.exp, 'log': sp.log, 'abs': sp.Abs, 'max': sp.Max,
         'min': sp.Min, 'atan': sp.atan, 'asin': sp.asin, 'acos': sp.acos,
         'sinh': sp.sinh, 'cosh': sp.cosh, 'tanh': sp.tanh}
CONSTS = {'pi': sp.pi, 'Modelica.Constants.pi': sp.pi}
ID = re.compile(r'(?<![\w.])[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*')


def rd(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def sym(name):
    return name.replace('.', '__')


class System:
    def __init__(self, name):
        self.name = name
        d = os.path.join(ROOT, name)
        self.nodes = {r['model_id']: r for r in rd(f'{d}/nodes.csv')}
        self.params = rd(f'{d}/params.csv')
        self.intervals = rd(f'{d}/intervals.csv')
        self.derived = rd(f'{d}/derived.csv')
        self.shared = rd(f'{d}/shared.csv')
        self.src = open(f'{d}/source.mo', encoding='utf-8').read()
        self._universe()
        self._extract()

    # ---- parameter universe -------------------------------------------------
    def _universe(self):
        self.pinfo = {}          # key -> params.csv row
        self.records = set()     # record instance names
        for r in self.params:
            if r['owner_kind'] == 'system':
                key = r['name']
            elif r['owner_kind'] == 'record':
                key = f"{r['owner']}.{r['name']}"
                self.records.add(r['owner'])
            else:
                key = f"{r['owner']}.{r['name']}"
            self.pinfo[key] = r
        self.top = {k for k, r in self.pinfo.items() if r['owner_kind'] in ('system', 'record')}
        self.iv = {}             # key -> intervals row
        for r in self.intervals:
            k = r['name'] if r['owner_kind'] == 'system' else f"{r['owner']}.{r['name']}"
            self.iv[k] = r

    # ---- expression analysis ------------------------------------------------
    def refs(self, expr, inst=None):
        """Classify identifiers in expr -> (scalar args, record args, other)"""
        args, recs, other = [], [], []
        masked = expr
        for m in ID.finditer(expr):
            tok = m.group(0)
            after = expr[m.end():].lstrip()[:1]
            if after == '(':
                other.append(('function', tok))
                continue
            if tok in KEYWORDS:
                continue
            if tok in self.top:
                args.append(tok)
            elif tok in self.records:
                recs.append(tok)
            elif tok in CONSTS or tok.startswith('Modelica.'):
                other.append(('constant', tok))
            elif tok.split('.')[0] in self.nodes or (inst and tok.split('.')[0] == inst):
                other.append(('component_variable', tok))
            else:
                other.append(('unresolved', tok))
        return args, recs, other

    def to_sympy(self, expr, args):
        """Exact sympy form. Returns None if not representable."""
        if re.search(r'\b(if|then|else)\b', expr):
            return None
        e = expr.replace('^', '**')
        loc = {sym(a): sp.Symbol(sym(a)) for a in args}
        for a in args:
            e = re.sub(r'(?<![\w.])' + re.escape(a) + r'(?![\w])', sym(a), e)
        e = e.replace('Modelica.Constants.pi', 'pi')
        loc.update(FUNCS)
        loc['pi'] = sp.pi
        # exact decimals: 2.5e-2 -> Rational('2.5e-2'), never a binary float
        e = re.sub(r'(?<![\w.])(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?',
                   lambda m: "Rational('%s')" % m.group(0), e)
        loc['Rational'] = sp.Rational
        try:
            return parse_expr(e, local_dict=loc, evaluate=True)
        except Exception:
            return None

    # ---- source extraction ---------------------------------------------------
    def _extract(self):
        self.bindings = []       # dict per binding (all, incl. literal)
        self.unparsed = []
        for s in body_statements(self.src):
            d = parse_decl(s)
            if d is None:
                self.unparsed.append(s[:80])
                continue
            nm = d['name']
            if nm in self.nodes:
                items = [(f'{nm}.{p}', e, nm, 'component') for p, e in d['mods'] if e is not None]
                if d['binding']:
                    items.append((nm, d['binding'], nm, 'component'))
            elif 'parameter' in d['prefixes'] or nm in self.records:
                # system parameter (declaration equation) or record instance
                items = []
                if d['binding'] and nm not in self.records:
                    items.append((nm, d['binding'], None, 'system'))
                for p, e in d['mods']:
                    if e is not None:
                        items.append((f'{nm}.{p}', e, None, 'record'))
            else:
                continue          # outputs, media packages, etc.
            for target, expr, inst, kind in items:
                args, recs, other = self.refs(expr, inst)
                self.bindings.append(dict(
                    target=target, expr=expr, owner=inst or '', kind=kind,
                    args=sorted(set(args)), recs=sorted(set(recs)), other=other,
                    in_params=target in self.pinfo))
