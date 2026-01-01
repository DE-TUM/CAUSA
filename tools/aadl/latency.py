"""OSATE flow latency semantics (osate2 d1aa7f7, defaults AS-MF-DL-EQ, queuing on) as affine terms.

For each end-to-end flow (ETEF) of an instance, `analyse` returns the contributors in OSATE's order; each
contributor is a list of terms (element key, coefficient). An element is a constant or a source interval
with provenance (file, line, property). The sum of the terms is OSATE's actual latency total
(subjects/aadl/MAPPING.md section 4); `osate_min_max` evaluates it the way OSATE does (sum of minima, sum of
maxima), which for the non-negative coefficients used here is interval arithmetic.

Cases outside the affine subset raise Excluded (partitions) or produce an element flagged `enclosure`.
"""
from aadl_parse import range_ms, to_ms, to_bytes
from instance import low

PERIOD_CATS = {'thread', 'thread group', 'process', 'system', 'device', 'virtual processor', 'virtual bus',
               'abstract'}
DEADLINE_CATS = {'thread', 'thread group', 'process', 'system', 'device', 'virtual processor', 'abstract'}
LATENCY_CATS = {'bus', 'virtual bus', 'device', 'processor', 'virtual processor', 'system', 'memory', 'abstract'}
EXEC_CATS = {'thread', 'device', 'subprogram', 'abstract'}
HAS_PERIOD_BUS = {'thread', 'thread group', 'process', 'system', 'device', 'virtual processor', 'virtual bus',
                  'bus', 'abstract'}
SIZE_CATS = {'data', 'bus', 'virtual bus', 'memory', 'abstract', 'system', 'process', 'thread', 'device',
             'processor', 'virtual processor', 'subprogram', 'thread group'}


class Excluded(Exception):
    pass


def prov(assoc, prop, note='', value=None, unit='ms'):
    """value: the property's own value as read (lo, hi) in `unit`, or None (a reference, a count)"""
    d = {'file': assoc['file'], 'line': assoc['line'], 'property': prop, 'note': note}
    if value is not None:
        d['value'] = [float(value[0]), float(value[1])]
        d['unit'] = unit
    return d


class Elements:
    """registry: one element per (property association, the element OSATE reads it from)"""

    def __init__(self):
        self.el = {}

    def add(self, key, lo, hi, **kw):
        if key in self.el:
            e = self.el[key]
            assert abs(e['lo'] - lo) < 1e-12 and abs(e['hi'] - hi) < 1e-12, (key, e, lo, hi)
            return key
        e = dict(key=key, lo=lo, hi=hi, kind='source' if hi > lo else 'const')
        e.update(kw)
        e.setdefault('flags', {})
        self.el[key] = e
        return key


class Analysis:
    def __init__(self, inst, views):
        self.I = inst
        self.views = views              # callable(assoc or None, fallback CI) -> view id
        self.E = Elements()
        self.async_bus_conn = {}        # (bus path, conn key) -> contributor list (last ETEF wins, as OSATE)
        self.tt_max = {}                # (bus path, conn key) -> max transmission time
        self.notes = []
        self.second = []                # second determinations
        self.budgets = {}               # (path, flow spec) expanded with a Latency -> (lo, hi, assoc, CI)
        self.bus_conn_flows = {}        # (bus path, conn key) -> flows through it, in analysis order
        self.current_etef = ''
        self.order_dependent_flows = set()

    # ------------------------------------------------------------------ helpers
    def L(self, target, pname):
        return self.I.lookup(target, pname)

    def time_range(self, target, pname):
        hit = self.L(target, pname)
        if not hit:
            return None
        v, a, ctx = hit
        lo, hi = range_ms(v)
        return lo, hi, a

    def view_of(self, assoc, ci):
        return self.views(assoc, ci)

    def proto(self, ci):
        hit = self.L(('comp', ci), 'dispatch_protocol')
        return low(hit[0]['name']) if hit else None

    def period(self, ci):
        if ci.category not in PERIOD_CATS:
            return 0.0, None
        hit = self.L(('comp', ci), 'period')
        if not hit:
            return 0.0, None
        return to_ms(hit[0]), hit[1]

    def hw(self, ci):
        """InstanceModelUtil.getHardwareComponent"""
        if ci.category in ('device', 'processor', 'bus', 'memory'):
            return ci
        if ci.category not in ('abstract', 'thread', 'thread group', 'process', 'system', 'virtual processor',
                               'device'):
            return None
        hit = self.L(('comp', ci), 'actual_processor_binding')
        if not hit:
            return None
        v, a, ctx = hit
        targets = [self.I.resolve_ref(x, ctx) for x in (v['items'] if v['k'] == 'list' else [v])]
        for t in targets:
            if t is not None and t.category in ('processor', 'system', 'abstract'):
                return t
        for t in targets:
            if t is not None and t.category == 'virtual processor':
                raise Excluded(f'{ci.pathstr()} is bound to virtual processor {t.pathstr()} (partition)')
        return None

    def data_size_cls(self, c, nesting=0):
        """AadlContribUtils.getDataSize on a classifier"""
        if c is None or c['category'] not in SIZE_CATS:
            return 0.0, []
        for a in self.I.m.class_props(c):
            if a['lname'] == 'data_size' and not a['applies_to']:
                x = to_bytes(a['value'])
                return x, [prov(a, 'Data_Size', value=(x, x), unit='Bytes')]
        if c['category'] not in ('bus', 'virtual bus'):
            for a in self.I.m.class_props(c):
                if a['lname'] == 'source_data_size' and not a['applies_to']:
                    x = to_bytes(a['value'])
                    return x, [prov(a, 'Source_Data_Size', value=(x, x), unit='Bytes')]
        if c['category'] == 'data' and c['impl'] and nesting <= 10:
            tot, pv = 0.0, []
            for s in self.I.m.subcomponents(c).values():
                sc = self.I.m.resolve(s['classifier'], s['_pkg'])
                own = [a for a in s.get('properties', []) if a['lname'] == 'data_size' and not a['applies_to']]
                if own:
                    x = to_bytes(own[0]['value'])
                    tot += x
                    pv.append(prov(own[0], 'Data_Size', value=(x, x), unit='Bytes'))
                else:
                    x, p = self.data_size_cls(sc, nesting + 1)
                    tot += x
                    pv += p
            return tot, pv
        return 0.0, []

    def data_size_inst(self, ci):
        if ci.category not in SIZE_CATS:
            return 0.0, []
        hit = self.L(('comp', ci), 'data_size')
        if hit:
            x = to_bytes(hit[0])
            return x, [prov(hit[1], 'Data_Size', value=(x, x), unit='Bytes')]
        return 0.0, []

    def feat_category(self, ci, fname):
        d = self.I.feature_decl(ci, fname)
        if d is None:
            return None
        k = d['kind']
        if 'event data port' in k:
            return 'event data port'
        if 'event port' in k:
            return 'event port'
        if 'data port' in k:
            return 'data port'
        if k == 'feature':
            return 'abstract feature'
        return k

    # ------------------------------------------------------------------ elements
    def range_term(self, key, lo, hi, view, provs, label, method, flags=None, path=''):
        self.E.add(key, lo, hi, view=view, prov=provs, label=label, method=method,
                   flags=dict(flags or {}), instance=path)
        return (key, 1.0)

    # ------------------------------------------------------------------ the ETEF walk
    def analyse(self, owner, etef):
        n0 = len(self.I.expanded)
        items = self.I.expand_etef(owner, etef)
        frames = self.I.last_frames
        self.current_etef = f"{owner.pathstr()}.{etef['name']}" if owner.pathstr() else etef['name']
        for sub, fname in self.I.expanded[n0:]:
            r = self.time_range(('flow', sub, fname), 'latency')
            if r:
                self.budgets[(sub.pathstr(), fname)] = (r[0], r[1], r[2], sub)
                self.second.append(dict(element=f'path:{sub.pathstr()}:{fname}', instance=sub.pathstr(),
                                        flow_spec=fname, property='Latency (flow spec, expanded)', lo=r[0], hi=r[1],
                                        file=r[2]['file'], line=r[2]['line'],
                                        role='second determination (budget of a flow spec that the instance '
                                             'replaces by its flow implementation; OSATE uses the realisation)'))
        contribs = []        # list of dicts: {kind, method, terms, sync, conn}
        for idx, it in enumerate(items):
            n = len(contribs)
            if it[0] == 'spec':
                self.component(items, idx, contribs)
            else:
                self.connection(items, idx, contribs)
            for c in contribs[n:]:
                c['frames'] = frames[idx]
        return items, contribs

    def prev_conn(self, items, idx):
        if idx > 0 and items[idx - 1][0] == 'conn':
            return items[idx - 1]
        return None

    def next_conn(self, items, idx):
        if idx + 1 < len(items) and items[idx + 1][0] == 'conn':
            return items[idx + 1]
        return None

    def conn_timing(self, conn):
        hit = self.I.conn_prop(conn[1], 'timing')
        return low(hit[0]['name']) if hit else 'sampled'

    def conn_key(self, conn):
        (sc, sf), (dc, df) = self.I.conn_instance(conn[1])
        via = '/'.join((o.pathstr() + '.' if o.pathstr() else '') + d['name'] for o, d in conn[1])
        return f'{sc.pathstr()}.{sf}->{dc.pathstr()}.{df}[{via}]'

    def component(self, items, idx, contribs):
        _, ci, fname = items[idx]
        path = ci.pathstr()
        target_flow = ('flow', ci, fname)
        # expected = flow-spec Latency (a flow spec always "has latency")
        fsl = self.time_range(target_flow, 'latency')
        pc = self.prev_conn(items, idx)
        incoming = None
        if pc is not None:
            (_, _), (dc, df) = self.I.conn_instance(pc[1])
            incoming = (dc, df)
        period, period_a = self.period(ci)
        dl_val, dl_a, dl_assigned = (None, None, False)
        if ci.category in DEADLINE_CATS:
            dl_val, dl_a, dl_assigned = self.I.deadline(ci)
        deadline = to_ms(dl_val) if dl_val is not None else 0.0
        proto = self.proto(ci)
        thread_like = ci.category in ('thread', 'device', 'abstract')
        periodic = period > 0 and ((proto not in ('sporadic', 'timed', 'aperiodic')) if thread_like else True)

        def exec_like(pname):
            if ci.category not in EXEC_CATS:
                return None
            if not periodic:
                fs = self.I.m.flow_specs(ci.classifier).get(low(fname)) if ci.classifier else None
                fin = fs['in'] if fs else None
                if fin and self.feat_category(ci, fin) in ('event port', 'event data port'):
                    r = self.time_range(('feature', ci, fin), pname)
                    if r:
                        return r
            return self.time_range(('comp', ci), pname)

        rt = exec_like('response_time')
        cet = exec_like('compute_execution_time')

        # ---- sampling
        if periodic:
            if incoming is not None:
                cat = self.feat_category(*incoming)
                if cat in ('data port', 'abstract feature'):
                    timing = self.conn_timing(pc)
                    if timing == 'delayed':
                        contribs.append(dict(kind='sampling', method='DELAYED', period=period, period_value=period, comp=ci,
                                             period_a=period_a, inport=incoming[1], terms=[]))
                    elif timing == 'immediate':
                        contribs.append(dict(kind='sampling', method='IMMEDIATE', period=period, comp=ci,
                                             terms=[]))
                    else:
                        prev = items[idx - 2][1] if idx >= 2 and items[idx - 2][0] == 'spec' else None
                        pp, pp_a = self.period(prev) if prev is not None else (0.0, None)
                        if period > 0 and pp > 0 and period % pp == 0.0:
                            sp, sp_a = pp, pp_a
                        else:
                            sp, sp_a = period, period_a
                        contribs.append(dict(kind='sampling', method='SAMPLED', period=sp, period_value=sp, period_a=sp_a,
                                             comp=ci, inport=incoming[1], terms=[]))
            else:
                contribs.append(dict(kind='sampling', method='FIRST_PERIODIC', comp=ci, terms=[]))

        # ---- processing: OSATE's selection, end by end
        worst = best = 0.0
        wsrc = bsrc = None          # (assoc, property name)
        wm = bm = 'UNKNOWN'
        if rt and rt[1] != 0.0:
            worst, wsrc, wm = rt[1], (rt[2], 'SEI::Response_Time', rt[:2]), 'RESPONSE_TIME'
        elif cet and cet[1] != 0.0:
            if not dl_assigned:
                worst, wsrc, wm = cet[1], (cet[2], 'Compute_Execution_Time', cet[:2]), 'PROCESSING_TIME'
        if worst == 0.0 and dl_assigned:
            worst, wsrc, wm = deadline, (dl_a, 'Deadline', (deadline, deadline)), 'DEADLINE'
        if worst == 0.0 and fsl and fsl[1] != 0.0:
            worst, wsrc, wm = fsl[1], (fsl[2], 'Latency (flow spec)', fsl[:2]), 'SPECIFIED'
        elif worst == 0.0 and deadline != 0.0:
            worst, wsrc, wm = deadline, (dl_a, 'Period (as default Deadline)', (deadline, deadline)), 'DEADLINE'
        if rt and rt[0] != 0.0:
            best, bsrc, bm = rt[0], (rt[2], 'SEI::Response_Time', rt[:2]), 'RESPONSE_TIME'
        elif cet and cet[0] != 0.0:
            best, bsrc, bm = cet[0], (cet[2], 'Compute_Execution_Time', cet[:2]), 'PROCESSING_TIME'
        if best == 0.0 and fsl and fsl[0] != 0.0:
            best, bsrc, bm = fsl[0], (fsl[2], 'Latency (flow spec)', fsl[:2]), 'SPECIFIED'

        # ---- port queuing (before processing in OSATE's order)
        if incoming is not None:
            qs, q_a = 0, None
            hit = self.L(('feature', incoming[0], incoming[1]), 'queue_size')
            cat = self.feat_category(*incoming)
            if hit:
                qs, q_a = hit[0]['v'], hit[1]
            elif cat == 'data port' and thread_like and proto in ('sporadic', 'timed', 'aperiodic'):
                qs = 1
            if qs:
                if proto in ('sporadic', 'periodic'):
                    d, d_src = period, (period_a, 'Period', (period, period))
                    coupled = []
                else:
                    d, d_src = worst, wsrc
                    coupled = [f'proc:{path}:{fname}']
                key = f'queue:{path}.{incoming[1]}'
                provs = ([prov(q_a, 'Queue_Size', value=(qs, qs), unit='')] if q_a else []) + \
                    ([prov(d_src[0], d_src[1], 'queue element delay', value=d_src[2])] if d_src and d_src[0] else [])
                view = self.view_of(q_a, ci)
                t = self.range_term(key, 0.0, qs * d, view, provs,
                                    f'queuing delay at {path}.{incoming[1]} (Queue_Size {qs:g} x {d:g} ms)',
                                    'QUEUED', dict(semantics_derived=True, endpoint_coupled=bool(coupled),
                                                   coupled_to=coupled), path)
                contribs.append(dict(kind='queue', method='QUEUED', terms=[t]))

        # ---- processing term
        key = f'proc:{path}:{fname}'
        provs, flags = [], {}
        same = wsrc is not None and bsrc is not None and wsrc[0] is not None and bsrc[0] is not None and \
            (wsrc[0]['file'], wsrc[0]['line'], wsrc[1]) == (bsrc[0]['file'], bsrc[0]['line'], bsrc[1])
        if wsrc and wsrc[0]:
            provs.append(prov(wsrc[0], wsrc[1], 'min and max' if same else 'worst case (max)', value=wsrc[2]))
        if bsrc and bsrc[0] and not same:
            provs.append(prov(bsrc[0], bsrc[1], 'best case (min)', value=bsrc[2]))
        if worst > best and not same:
            flags['semantics_derived'] = True
            flags['mixed'] = True
        view = self.view_of(wsrc[0] if wsrc else (bsrc[0] if bsrc else None), ci)
        label = f'processing latency of {path} ({fname}): min {bm}, max {wm}'
        if worst == 0.0 and best == 0.0:
            if fsl:
                provs.append(prov(fsl[2], 'Latency (flow spec)', 'authored 0 .. 0', value=fsl[:2]))
            else:
                label += ' (no value: OSATE contributes 0)'
        t = self.range_term(key, best, worst, view, provs, label, f'{bm}/{wm}', flags, path)
        contribs.append(dict(kind='processing', method=wm, terms=[t], comp=ci, fname=fname))

        # ---- second determinations of this element (MAPPING 4a)
        given = []
        if rt:
            given.append(('SEI::Response_Time', rt))
        if cet:
            given.append(('Compute_Execution_Time', cet))
        if dl_assigned:
            given.append(('Deadline', (deadline, deadline, dl_a)))
        if fsl:
            given.append(('Latency (flow spec)', fsl))
        if len(given) > 1:
            for nm, r in given:
                used = any(x and x[0] is not None and (x[0]['file'], x[0]['line']) == (r[2]['file'], r[2]['line'])
                           for x in (wsrc, bsrc))
                self.second.append(dict(element=key, instance=path, flow_spec=fname, property=nm, lo=r[0],
                                        hi=r[1], file=r[2]['file'], line=r[2]['line'],
                                        role='designated' if used else 'second determination'))

    def connection(self, items, idx, contribs):
        conn = items[idx]
        refs = conn[1]
        (sc, sf), (dc, df) = self.I.conn_instance(refs)
        ckey = self.conn_key(conn)
        exp = None
        hit = self.I.conn_prop(refs, 'latency')
        if hit:
            lo, hi = range_ms(hit[0])
            exp = (lo, hi, hit[1])
        # feature groups are opaque (MAPPING.md section 8): the port inside is unknown, so sampling, queuing and
        # data size cannot be decided the way OSATE does on the connection instance's real end points
        for c, fname in ((sc, sf), (dc, df)):
            fd = self.I.feature_decl(c, fname)
            if fd is not None and 'group' in fd['kind']:
                raise NotImplementedError(f'connection through feature group {c.pathstr()}.{fname}')
        # partitions
        for c in (sc, dc):
            self.hw(c)                      # raises Excluded for a virtual-processor binding
        terms, subs = [], 0
        # bindings
        bhit = self.I.conn_prop(refs, 'actual_connection_binding')
        bound = []
        if bhit:
            v, a, ctx = bhit
            for x in (v['items'] if v['k'] == 'list' else [v]):
                b = self.I.resolve_ref(x, ctx)
                if b is None:
                    raise KeyError(f'binding {x} of {ckey} not resolved')
                bound.append((b, a))
        vb_bound = any(b.category == 'virtual bus' for b, _ in bound)
        rvb = []
        rhit = self.I.conn_prop(refs, 'required_virtual_bus_class')
        if rhit and not vb_bound:
            v, a, ctx = rhit
            pkg = a.get('_pkg')
            for x in (v['items'] if v['k'] == 'list' else [v]):
                c = self.I.m.resolve(x['qname'], pkg or (ctx.classifier['package'] if ctx.classifier else None))
                if c is None:
                    raise KeyError(f'required virtual bus class {x} not resolved')
                rvb.append((c, a))
        # sampling sub-contributors (periodic protocols / buses)
        def rvb_closure(lst):
            out = []
            for c, a in lst:
                out.append((c, a))
                out += rvb_closure(self.required_of(c))
            return out
        for c, a in rvb_closure(rvb):
            p = self._cls_period(c)
            if p:
                terms.append(self.range_term(f'protosampling:{c["name"]}', 0.0, p[0], self.view_of(p[1], None),
                                             [prov(p[1], 'Period', value=(p[0], p[0]))], f'sampling by protocol {c["name"]}',
                                             'SAMPLED_PROTOCOL', dict(semantics_derived=True), ckey))
                subs += 1
        for b, a in bound:
            p, pa = self.period(b) if b.category in HAS_PERIOD_BUS else (0.0, None)
            if p > 0:
                terms.append(self.range_term(f'bussampling:{b.pathstr()}', 0.0, p, self.view_of(pa, b),
                                             [prov(pa, 'Period', value=(p, p))], f'sampling by {b.pathstr()}', 'SAMPLED_PROTOCOL',
                                             dict(semantics_derived=True), ckey))
                subs += 1
            else:
                self.async_bus_conn[(b.pathstr(), ckey)] = (contribs, len(contribs), b, a)
                self.bus_conn_flows.setdefault((b.pathstr(), ckey), []).append(self.current_etef)
        # transmission
        if bound:
            src_feat = self.I.feature_decl(sc, sf)
            fcls = self.I.m.resolve(src_feat['classifier'], src_feat['_pkg']) if (src_feat and src_feat['classifier']) else None
            size, size_prov = self.data_size_cls(fcls) if fcls else (0.0, [])
            if not vb_bound and rvb:
                t, n, size = self.protocols(rvb, size, size_prov, ckey)
                terms += t
                subs += n
            for b, a in bound:
                bsz, bprov = self.data_size_inst(b)
                t, n = self.transmission(('inst', b), size + bsz, size_prov + bprov, ckey, a)
                terms += t
                subs += n
                if b.category == 'virtual bus':
                    raise NotImplementedError('binding to a bound virtual bus instance (nested) not in subset')
        if subs == 0 and exp and (exp[1] > 0 or exp[0] > 0):
            terms.append(self.range_term(f'connlat:{ckey}', exp[0] if exp[0] > 0 else 0.0,
                                         exp[1] if exp[1] > 0 else 0.0, self.view_of(exp[2], None),
                                         [prov(exp[2], 'Latency (connection)', value=exp[:2])], f'latency of connection {ckey}',
                                         'SPECIFIED', {}, ckey))
        elif exp and subs:
            self.second.append(dict(element=f'conn:{ckey}', instance=ckey, flow_spec='', property='Latency (connection)',
                                    lo=exp[0], hi=exp[1], file=exp[2]['file'], line=exp[2]['line'],
                                    role='second determination (bound protocol/bus subtotal used)'))
        # synchronisation (for the next sampling contributor)
        hs, hd = self.hw(sc), self.hw(dc)
        if hs is not None and hd is not None:
            if hs is hd:
                sync = 'sync'
            else:
                for c in (hs, hd):
                    if self.L(('comp', c), 'reference_time'):
                        raise NotImplementedError('Reference_Time not in subset')
                sync = 'unknown'
        else:
            sync = 'unknown'
        contribs.append(dict(kind='connection', method='CONNECTION', terms=terms, sync=sync, conn=ckey,
                             timing=self.conn_timing(conn)))

    def required_of(self, c):
        out = []
        for a in self.I.m.class_props(c):
            if a['lname'] == 'required_virtual_bus_class' and not a['applies_to']:
                for x in (a['value']['items'] if a['value']['k'] == 'list' else [a['value']]):
                    r = self.I.m.resolve(x['qname'], a['_pkg'])
                    if r is None:
                        raise KeyError(f'required virtual bus class {x} not resolved')
                    out.append((r, a))
                break
        return out

    def protocols(self, rvb, size, size_prov, ckey):
        """computeTotalDataSize: each protocol adds its transmission at the wrapped size, recursively for
        the protocols it requires"""
        terms, n, total = [], 0, size
        for c, a in rvb:
            csz, cprov = self.data_size_cls(c)
            wrapped = size + csz
            t, k = self.transmission(('cls', c), wrapped, size_prov + cprov, ckey, a)
            terms += t
            n += k
            total += csz
            req = self.required_of(c)
            if req:
                t, k, nested = self.protocols(req, wrapped, size_prov + cprov, ckey)
                terms += t
                n += k
                total = total + nested - wrapped
        return terms, n, total

    def _cls_period(self, c):
        if c['category'] not in HAS_PERIOD_BUS:
            return None
        for a in self.I.m.class_props(c):
            if a['lname'] == 'period' and not a['applies_to']:
                return to_ms(a['value']), a
        return None

    def transmission(self, medium, size, size_prov, ckey, bind_assoc):
        """processTransmissionTime on a bus/virtual-bus instance or a required protocol classifier"""
        kind, m = medium
        if kind == 'inst':
            name = m.pathstr()
            lat = self.time_range(('comp', m), 'latency')
            tth = self.L(('comp', m), 'transmission_time')
            fallback_ci = m
        else:
            name = m['name']
            lat = tth = None
            for a in self.I.m.class_props(m):
                if a['applies_to']:
                    continue
                if a['lname'] == 'latency' and lat is None:
                    lo, hi = range_ms(a['value'])
                    lat = (lo, hi, a)
                if a['lname'] == 'transmission_time' and tth is None:
                    tth = (a['value'], a, None)
            fallback_ci = None
        fx = pb = None
        if tth:
            rec = tth[0]['fields']
            if 'fixed' in rec:
                fx = range_ms(rec['fixed'])
            if 'perbyte' in rec:
                pb = range_ms(rec['perbyte'])
        fx = fx or (0.0, 0.0)
        pb = pb or (0.0, 0.0)
        tt_lo, tt_hi = fx[0] + size * pb[0], fx[1] + size * pb[1]
        lat_lo, lat_hi = (lat[0], lat[1]) if lat else (0.0, 0.0)
        if lat_hi == 0 and tt_hi == 0:
            return [], 0
        terms = []
        if tt_hi > 0:
            mx = tt_hi
            if lat:
                self.second.append(dict(element=f'tt:{name}', instance=name, flow_spec='', property='Latency (bus/protocol)',
                                        lo=lat[0], hi=lat[1], file=lat[2]['file'], line=lat[2]['line'],
                                        role='second determination (Transmission_Time used)'))
        else:
            mx = lat_hi
        if kind == 'inst':
            self.tt_max[(name, ckey)] = mx
        if tt_hi > 0 and tt_lo > 0:
            a = tth[1]
            view = self.view_of(a, fallback_ci)
            terms.append(self.range_term(f'ttfixed:{name}', fx[0], fx[1], view,
                                         [prov(a, 'Transmission_Time.Fixed', value=fx)],
                                         f'transmission time, fixed part, of {name}', 'TRANSMISSION_TIME', {}, name))
            if size > 0 and pb[1] > 0:
                key = f'ttperbyte:{name}'
                self.E.add(key, pb[0], pb[1], view=view, prov=[prov(a, 'Transmission_Time.PerByte', value=pb, unit='ms/Byte')] + size_prov,
                           label=f'transmission time per byte of {name} (ms/Byte)', method='TRANSMISSION_TIME',
                           flags={}, instance=name, unit='ms/Byte')
                terms.append((key, size))
            return terms, 1
        if tt_hi == 0 and lat:
            a = lat[2]
            terms.append(self.range_term(f'buslat:{name}', lat_lo, lat_hi, self.view_of(a, fallback_ci),
                                         [prov(a, 'Latency (bus/protocol)', value=(lat_lo, lat_hi))], f'latency of {name}', 'SPECIFIED', {},
                                         name))
            return terms, 1
        raise NotImplementedError(f'mixed transmission/latency ends on {name}')

    # ------------------------------------------------------------------ after all ETEFs
    def fill_bus_queuing(self, all_contribs):
        """fillInQueuingTimes: per async bus, each connection waits for the others' max transmission"""
        by_bus = {}
        for (bus, ckey), (contribs, pos, b, a) in self.async_bus_conn.items():
            by_bus.setdefault(bus, []).append((ckey, contribs, pos, b, a))
        for bus, lst in by_bus.items():
            total = sum(self.tt_max.get((bus, ck), 0.0) for ck, *_ in lst)
            for ck, contribs, pos, b, a in lst:
                mine = self.tt_max.get((bus, ck), 0.0)
                wait = total - mine
                others = [k for k, *_ in lst if k != ck and self.tt_max.get((bus, k), 0.0) > 0]
                key = f'busqueue:{bus}:{ck}'
                t = self.range_term(key, 0.0, wait, self.view_of(a, None), [prov(a, 'Actual_Connection_Binding')],
                                    f'queuing on {bus} for {ck} (others: {", ".join(others) or "none"})',
                                    'QUEUED', dict(semantics_derived=True, endpoint_coupled=bool(others),
                                                   coupled_to=[f'ttfixed:{bus}', f'ttperbyte:{bus}'] if others else []),
                                    ck)
                contribs[pos]['terms'].append(t)
                flows = self.bus_conn_flows.get((bus, ck), [])
                if len(flows) > 1 and wait > 0:
                    # OSATE attaches this queuing to the last analysed flow only (connectionsToContributors.put)
                    self.E.el[key]['flags']['order_dependent'] = True
                    self.E.el[key]['flags']['queue_only_on'] = flows[-1]
                    self.order_dependent_flows.update(flows)

    # ------------------------------------------------------------------ totals (getActualLatency)
    def resolve_sampling(self, contribs):
        """turn sampling contributors into terms: async [0, P]; synchronous round-up -> enclosure [0, P];
        delayed async -> constant P"""
        last_sampled = False
        for i, c in enumerate(contribs):
            if c['kind'] != 'sampling':
                continue
            m = c['method']
            if m == 'FIRST_PERIODIC':
                last_sampled = True
                continue
            if m == 'IMMEDIATE':
                continue
            # previous connections back to the last sampling contributor
            sync_prev = False
            for j in range(i - 1, -1, -1):
                p = contribs[j]
                if p['kind'] == 'sampling' and p['method'] in ('SAMPLED', 'FIRST_PERIODIC', 'DELAYED'):
                    break
                if p['kind'] == 'connection':
                    if p['sync'] != 'sync':
                        sync_prev = False
                        break
                    sync_prev = True
            comp = c['comp'].pathstr() + '.' + c['inport']
            P = c['period']
            pa = c.get('period_a')
            provs = [prov(pa, 'Period', value=(c['period_value'], c['period_value']))] if pa else []
            view = self.view_of(pa, c['comp'])
            if sync_prev and last_sampled:
                key = f'sampling:{comp}'
                c['terms'].append(self.range_term(key, 0.0, P, view, provs,
                                                  f'sampling delay at {comp}, synchronous round-up (enclosure [0, P])',
                                                  m + '_SYNC_ROUNDUP', dict(semantics_derived=True, enclosure=True), comp))
            elif m == 'SAMPLED':
                key = f'sampling:{comp}'
                c['terms'].append(self.range_term(key, 0.0, P, view, provs,
                                                  f'sampling delay at {comp} (period {P:g} ms), asynchronous',
                                                  'SAMPLED', dict(semantics_derived=True), comp))
            elif m == 'DELAYED':
                key = f'delayed:{comp}'
                c['terms'].append(self.range_term(key, P, P, view, provs, f'delayed connection frame at {comp}',
                                                  'DELAYED', dict(semantics_derived=True), comp))
            last_sampled = True

    def total(self, contribs):
        """{element key: coefficient}"""
        coef = {}
        for c in contribs:
            for k, a in c['terms']:
                coef[k] = coef.get(k, 0.0) + a
        return coef

    def osate_min_max(self, coef):
        lo = sum(a * self.E.el[k]['lo'] for k, a in coef.items())
        hi = sum(a * self.E.el[k]['hi'] for k, a in coef.items())
        return lo, hi
