"""Instance model for the AADL subset (subjects/aadl/MAPPING.md).

- Model: the parsed packages; classifier resolution (qualified and local names, `extends`, implementation ->
  type), effective features / flow specs / subcomponents / connections / flow implementations / end-to-end
  flows over the extends chains (a refinement replaces the inherited declaration, keeping what it omits).
- Instance tree from a root system implementation.
- Property lookup in the AADL order: contained associations in the enclosing implementations (outermost
  first), the declaration's own associations, the classifier chain (implementation chain, then type chain),
  inheritance from the container for `inherit` properties, the predeclared default `Deadline => Period`.
  Every hit returns the association (file, line) it came from.
- End-to-end flow expansion as osate2 EndToEndFlowSession: a subcomponent flow spec with a flow
  implementation in the subcomponent's implementation is replaced by it (a thread implementation with
  segments stays atomic); consecutive connection declarations form one connection instance.
"""
from aadl_parse import parse_file

INHERIT = {'period', 'deadline', 'actual_processor_binding', 'actual_connection_binding',
           'actual_memory_binding', 'dispatch_protocol_inherit_never'}
HW = {'processor', 'device', 'bus', 'memory'}


def low(s):
    return s.lower() if s else s


class Model:
    def __init__(self, files):
        self.packages = {}
        for path, label in files:
            for p in parse_file(path, label):
                self.packages[low(p['name'])] = p
        self.cls = {}
        for p in self.packages.values():
            for c in p['classifiers']:
                self.cls[(low(p['name']), low(c['name']))] = c

    # ---- resolution
    def resolve(self, qname, pkg):
        """qualified or local classifier name -> classifier dict (or None)"""
        if qname is None:
            return None
        q = low(qname)
        if '::' in q:
            pk, nm = q.rsplit('::', 1)
        else:
            pk, nm = low(pkg), q
        return self.cls.get((pk, nm))

    def type_of(self, impl):
        return self.resolve(impl['name'].split('.')[0], impl['package'])

    def chain(self, c):
        """c, c.extends, ... (each resolved in the package of the classifier that names it)"""
        out = []
        while c is not None and c not in out:
            out.append(c)
            c = self.resolve(c['extends'], c['package']) if c['extends'] else None
        return out

    def impl_and_types(self, c):
        """implementation chain, then the type chain of the implementation's type (child first)"""
        if c is None:
            return []
        if c['impl']:
            ch = self.chain(c)
            t = self.type_of(c)
            return ch + self.chain(t)
        return self.chain(c)

    def _merge(self, decls_ancestor_first):
        """name -> merged declaration in declaration order (ancestors first, each classifier in its own
        order); the child's fields win, omitted ones are inherited"""
        out = {}
        for d in decls_ancestor_first:
            k = low(d['name'])
            if k in out and d.get('refined'):
                merged = dict(out[k])
                for f, v in d.items():
                    if f == 'properties':
                        merged['properties'] = list(v) + list(out[k]['properties'])
                    elif v is not None:
                        merged[f] = v
                out[k] = merged
            else:
                out[k] = dict(d)
        return out

    def _collect(self, c, field, impl_only=False, type_only=False):
        decls = []
        for x in reversed(self.impl_and_types(c)):
            if impl_only and not x['impl']:
                continue
            if type_only and x['impl']:
                continue
            for d in x[field]:
                d = dict(d)
                d['_pkg'] = x['package']
                d['_owner'] = x['name']
                decls.append(d)
        return self._merge(decls)

    def features(self, c):
        return self._collect(c, 'features', type_only=True)

    def flow_specs(self, c):
        return self._collect(c, 'flow_specs', type_only=True)

    def subcomponents(self, c):
        return self._collect(c, 'subcomponents', impl_only=True)

    def connections(self, c):
        return self._collect(c, 'connections', impl_only=True)

    def flow_impls(self, c):
        return self._collect(c, 'flow_impls', impl_only=True)

    def etefs(self, c):
        return self._collect(c, 'etefs', impl_only=True)

    def class_props(self, c):
        """property associations of the classifier chain, highest precedence first, each with its package"""
        out = []
        for x in self.impl_and_types(c):
            for a in x['properties']:
                a = dict(a)
                a['_pkg'] = x['package']
                a['_owner'] = x['name']
                out.append(a)
        return out


class CI:
    """component instance"""

    def __init__(self, name, category, classifier, decl, parent):
        self.name, self.category, self.classifier, self.decl, self.parent = name, category, classifier, decl, parent
        self.children = {}
        self.path = (parent.path + (name,)) if parent else ()

    def __repr__(self):
        return 'CI(' + ('.'.join(self.path) or '<root>') + ')'

    def pathstr(self):
        return '.'.join(self.path)

    def ancestors(self):
        """root first, excluding self"""
        out, p = [], self.parent
        while p is not None:
            out.append(p)
            p = p.parent
        return list(reversed(out))


class Instance:
    def __init__(self, model, root_qname, root_pkg):
        self.m = model
        rc = model.resolve(root_qname, root_pkg)
        if rc is None:
            raise KeyError(f'root {root_qname} not found')
        self.root = CI(rc['name'], rc['category'], rc, None, None)
        self.expanded = []              # (CI, flow spec) replaced by a flow implementation
        self._build(self.root)

    def _build(self, ci):
        c = ci.classifier
        if c is None or not c['impl']:
            return
        for k, s in self.m.subcomponents(c).items():
            sc = self.m.resolve(s['classifier'], s['_pkg']) if s['classifier'] else None
            child = CI(s['name'], s['category'], sc, s, ci)
            ci.children[k] = child
            self._build(child)

    def find(self, ci, path):
        """dotted path of subcomponent names relative to ci -> CI (or None)"""
        cur = ci
        for part in path.split('.'):
            cur = cur.children.get(low(part))
            if cur is None:
                return None
        return cur

    def all(self, ci=None):
        ci = ci or self.root
        out = [ci]
        for ch in ci.children.values():
            out += self.all(ch)
        return out

    # ---- property lookup
    # target kinds: ('comp', CI), ('feature', CI, name), ('flow', CI, name), ('etef', CI, name),
    # ('conn', CI, name) where CI owns the declaration.
    def _rel(self, container, target):
        kind, owner = target[0], target[1]
        names = list(owner.path[len(container.path):])
        if kind != 'comp':
            names.append(target[2])
        return '.'.join(names).lower()

    def _contained(self, container, target, pname):
        rel = self._rel(container, target)
        if not rel:
            return None
        cand = []
        if container.decl is not None:
            cand += [dict(a, _pkg=container.decl['_pkg'], _owner=container.decl['_owner'])
                     for a in container.decl.get('properties', [])]
        cand += self.m.class_props(container.classifier)
        for a in cand:
            if a['lname'] == pname and a['applies_to']:
                if rel in [low(p) for p in a['applies_to']]:
                    return a
        return None

    def _own_decl(self, target):
        kind, owner = target[0], target[1]
        if kind == 'comp':
            return owner.decl
        c = owner.classifier
        table = {'feature': self.m.features, 'flow': self.m.flow_specs, 'etef': self.m.etefs,
                 'conn': self.m.connections}[kind]
        return table(c).get(low(target[2])) if c else None

    def lookup(self, target, pname, _inherit=True):
        """-> (value, assoc, context CI) or None. context: where references in the value resolve."""
        pname = pname.lower()
        kind, owner = target[0], target[1]
        containers = owner.ancestors() + ([owner] if kind != 'comp' else [])
        if kind == 'comp':
            containers = owner.ancestors()
        for a in containers:
            hit = self._contained(a, target, pname)
            if hit:
                return hit['value'], hit, a
        d = self._own_decl(target)
        if d is not None:
            for a in d.get('properties', []):
                if a['lname'] == pname and not a['applies_to']:
                    ctx = owner.parent if kind == 'comp' else owner
                    return a['value'], dict(a, _pkg=d.get('_pkg'), _owner=d.get('_owner')), ctx
        if kind == 'comp':
            for a in self.m.class_props(owner.classifier):
                if a['lname'] == pname and not a['applies_to']:
                    return a['value'], a, owner
            if _inherit and pname in INHERIT and owner.parent is not None:
                return self.lookup(('comp', owner.parent), pname)
        return None

    def assigned(self, target, pname):
        return self.lookup(target, pname) is not None

    def deadline(self, ci):
        """Deadline: inherit Time => Period. -> (value or None, assoc or None, assigned: bool)"""
        hit = self.lookup(('comp', ci), 'deadline')
        if hit:
            return hit[0], hit[1], True
        p = self.lookup(('comp', ci), 'period')
        if p:
            return p[0], p[1], False
        return None, None, False

    def resolve_ref(self, value, ctx):
        """reference (a.b) relative to the context instance -> CI"""
        return self.find(ctx, value['path'])

    # ---- end-to-end flows
    def all_etefs(self, ci=None):
        """in OSATE's analysis order (FlowLatencyAnalysisSwitch.invokeOnSOM: EcoreUtil2.getAllContentsOfType
        over the instance, i.e. pre-order over the containment features of ComponentInstance in the order of
        instance.ecore: featureInstance, componentInstance, ..., endToEndFlow): the flows of the subcomponents
        (recursively, in subcomponent order) before the component's own, and the component's own in the order of
        ComponentImplementation.getAllEndToEndFlows (farthest ancestor first, declaration order)"""
        ci = ci or self.root
        out = []
        for ch in ci.children.values():
            out += self.all_etefs(ch)
        if ci.classifier is not None and ci.classifier['impl']:
            for k, e in self.m.etefs(ci.classifier).items():
                out.append((ci, e))
        return out

    def expand_etef(self, ci, etef):
        """-> list of items: ('spec', CI, flow spec name) | ('conn', [(CI, conn decl), ...]); gaps raise.
        self.last_frames[i]: the expanded flow specs (outermost first, as (path, flow name)) that item i lies
        inside; for a connection instance, the frames common to all its declarations."""
        items = []
        for el in etef['elements']:
            parts = el.split('.')
            conns = self.m.connections(ci.classifier)
            if len(parts) == 1 and low(el) in conns:
                items.append(('connref', ci, conns[low(el)], ()))
                continue
            sub = ci.children.get(low(parts[0]))
            if sub is None or len(parts) != 2:
                # a reference to another end-to-end flow is outside the subset
                raise NotImplementedError(f'etef element {el!r} in {ci} not supported')
            items += self._expand_flow(sub, parts[1], ())
        # merge consecutive connection references into connection instances
        out, frames = [], []
        for it in items:
            if it[0] == 'connref':
                if out and out[-1][0] == 'conn':
                    out[-1][1].append((it[1], it[2]))
                    f = frames[-1]
                    n = 0
                    while n < min(len(f), len(it[3])) and f[n] == it[3][n]:
                        n += 1
                    frames[-1] = f[:n]
                else:
                    out.append(('conn', [(it[1], it[2])]))
                    frames.append(it[3])
            else:
                out.append(it[:3])
                frames.append(it[3])
        self.last_frames = frames
        return out

    def _expand_flow(self, sub, fname, frames):
        c = sub.classifier
        fimpls = self.m.flow_impls(c) if (c is not None and c['impl']) else {}
        fi = fimpls.get(low(fname))
        if fi is None or (sub.category == 'thread' and fi['elements']):
            if c is not None and fi is None and c['impl'] and self.m.subcomponents(c) and \
                    low(fname) not in self.m.flow_specs(c):
                raise KeyError(f'flow {fname} not found on {sub}')
            return [('spec', sub, fname, frames)]
        out = []
        self.expanded.append((sub, fname))
        inner = frames + ((sub.pathstr(), fname),)
        feats = self.m.features(c)
        conns = self.m.connections(c)
        for el in fi['elements']:
            parts = el.split('.')
            if len(parts) == 1 and low(el) in conns:
                out.append(('connref', sub, conns[low(el)], inner))
            elif len(parts) == 1 and low(el) in feats:
                continue                                  # the component's own feature (path end)
            elif len(parts) == 2 and low(parts[0]) in sub.children:
                out += self._expand_flow(sub.children[low(parts[0])], parts[1], inner)
            elif low(parts[0]) in feats:
                continue                                  # feature group member
            else:
                raise KeyError(f'flow impl element {el!r} of {sub} not resolved')
        return out

    # ---- connection instance ends
    def conn_end(self, ci, path, is_src):
        """a connection end 'x.f' or 'f' in the context of ci -> (component CI, feature name)"""
        parts = path.split('.')
        if len(parts) >= 2 and low(parts[0]) in ci.children:
            return ci.children[low(parts[0])], parts[1]
        return ci, parts[0]

    def conn_instance(self, refs):
        """ultimate source and destination of a merged chain of connection declarations"""
        c0, d0 = refs[0]
        cl, dl = refs[-1]
        src = self.conn_end(c0, d0['src'], True)
        dst = self.conn_end(cl, dl['dst'], False)
        return src, dst

    def conn_prop(self, refs, pname):
        """first connection reference (source to destination) with a value (osate2
        CachePropertyAssociationsSwitch.cacheConnectionPropertyAssociations)"""
        for owner, decl in refs:
            hit = self.lookup(('conn', owner, decl['name']), pname)
            if hit:
                return hit
        return None

    def feature_decl(self, ci, fname):
        if ci.classifier is None:
            return None
        return self.m.features(ci.classifier).get(low(fname))
