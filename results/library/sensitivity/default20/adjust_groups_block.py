groups = []
for (L, key), zs in sorted(by_sys.items()):
    viol_all = [z for z in zs if z['status'] == 'violated']
    # groups = connected components of the rule-source graph (rules that share a source), as in the paper
    parent = {}

    def find(u):
        parent.setdefault(u, u)
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u
    for i, z in enumerate(viol_all):
        for s in z['t']['sources']:
            ra, rb = find(('q', i)), find(('s', s))
            if ra != rb:
                parent[ra] = rb
    comp = defaultdict(list)
    for i, z in enumerate(viol_all):
        comp[find(('q', i))].append(z)
    for gi, viol in enumerate(sorted(comp.values(), key=lambda g: g[0]['x']['quantity'])):
        gid = '%s#%d' % (key, gi + 1)
        # per-quantity certificate: rows are monotone, so a row that exceeds its bound at k = k_min stays infeasible
        unreal = []
        for z in viol:
            s1, n1, v1, A1, b1, l1, _, _ = build([z])
            x1 = complete(s1, n1, [z], l1[:len(s1)])
            if sum(A1[0][j] * x1[j] for j in range(len(v1))) > b1[0]:
                unreal.append(z)
        srcs, nl, var, A, b, lo, hi, c = build(viol)
        k, gamma = None, None
        if unreal:
            verdict = 'unrealizable'
            cert = 'exact: %d member rule(s) exceed their bound at k = k_min' % len(unreal)
        else:
            verdict, cert = 'undecided', ''
            for shrink in (Fr(0), Fr(1, 10 ** 9), Fr(1, 10 ** 6), Fr(1, 10 ** 4)):
                _, _, _, As, bs, _, _, _ = build(viol, shrink)
                res = linprog(-np.array([float(v) for v in c]), A_ub=np.array([[float(v) for v in r] for r in As]),
                              b_ub=np.array([float(v) for v in bs]), bounds=list(zip([float(v) for v in lo], [float(v) for v in hi])),
                              method='highs')
                if res.status != 0:
                    continue
                kk = [min(max(F(v), lo[j]), hi[j]) for j, v in enumerate(res.x[:len(srcs)])]
                xx = complete(srcs, nl, viol, kk)
                if exact_ok(A, b, xx):
                    verdict, k = 'realizable', kk
                    y = [max(F(-v), Fr(0)) for v in res.ineqlin.marginals]
                    ub = dual_ub(A, b, lo, hi, c, y + [Fr(0)] * (len(A) - len(y)))
                    gamma = ub - sum(kk)                  # = proposal tightening - exact lower bound on the tightening
                    cert = 'exact: proposal satisfies every row; exact dual bound (shrink %s)' % shrink
                    break
        mixes = Counter(z['ms'] for z in viol)
        tcs = Counter(z['tc'] for z in viol)
        groups.append(dict(gid=gid, L=L, key=key, viol=viol, srcs=srcs, nl=nl, verdict=verdict, k=k, gamma=gamma, unreal=unreal))
        adj_rows.append([L, gid, len(viol), len(srcs), sum(1 for z in viol if not z['linear']), verdict,
                         '' if k is None else float(sum(1 - v for v in k)), '' if gamma is None else float(gamma),
                         '' if gamma is None else str(gamma), cert, ';'.join('%s:%d' % kv for kv in sorted(mixes.items())),
                         ';'.join('%s:%d' % kv for kv in sorted(tcs.items()))])
        for z in viol:
            own_cert = 'own certificate' if z in unreal else ('group unrealizable via another member' if verdict == 'unrealizable' else '')
            if k is not None:
                new = [z['a'][j] * k[srcs.index(s)] for j, s in enumerate(z['t']['sources'])]
                tnew = 0 if z['linear'] else z['lam'] * complete(srcs, nl, viol, k)[len(srcs) + len(nl) + nl.index(viol.index(z))]
                rev_rows.append([L, key, z['x']['quantity'], verdict, z['ms'], z['tc'], 'linear' if z['linear'] else 'nonlinear',
                                 ';'.join(z['t']['sources']), ';'.join('%.12g' % float(k[srcs.index(s)]) for s in z['t']['sources']),
                                 float(z['eps']), float(z['r']), float(sum(new) + tnew),
                                 'exact (linear)' if z['linear'] else 'pending renewed propagation', gid, len(viol), own_cert])
                if not z['linear']:
                    t = z['t']
                    c0 = [(F(l) + F(h)) / 2 for l, h in zip(t['lo'], t['hi'])]
                    hw = [(F(h) - F(l)) / 2 for l, h in zip(t['lo'], t['hi'])]
                    kk = [k[srcs.index(s)] for s in t['sources']]
                    lo_r = [float(cc - kv * h) for cc, kv, h in zip(c0, kk, hw)]
                    hi_r = [float(cc + kv * h) for cc, kv, h in zip(c0, kk, hw)]
                    revised.append(dict(id=t['id'], rhs=t['rhs'], in_safe=t['in_safe'], sources=t['sources'], lo=lo_r, hi=hi_r,
                                        lo_std=lo_r, hi_std=hi_r, eps=float(z['eps']), library=L, system_key=key, quantity=z['x']['quantity']))
            else:
                rev_rows.append([L, key, z['x']['quantity'], verdict, z['ms'], z['tc'], 'linear' if z['linear'] else 'nonlinear',
                                 ';'.join(z['t']['sources']), '', float(z['eps']), float(z['r']), '', 'n/a (no revision)', gid, len(viol), own_cert])
json.dump([dict(gid=g['gid'], L=g['L'], key=g['key'], verdict=g['verdict'], n=len(g['viol']),
                quantities=[z['x']['quantity'] for z in g['viol']], k=None if g['k'] is None else [str(v) for v in g['k']],
                srcs=g['srcs'], gamma=None if g['gamma'] is None else str(g['gamma'])) for g in groups],
          open(os.path.join(OUT, 'run_full_groups.json'), 'w', encoding='utf-8'), indent=1)

