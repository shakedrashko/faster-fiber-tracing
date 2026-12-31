"""Recompute time, import and path statistics for the 64-tile runs without third-party modules."""
import math
import sys
from statistics import fmean
from small import ARCHIVE, HERE, digest, read, sha

sys.path.insert(0, str(ARCHIVE / 'region'))
import run_region as rr


def close(x, y):
    return math.isclose(x, y, rel_tol=1.e-8, abs_tol=1.e-8)


def imports(doc):
    ref = read(ARCHIVE / 'region/import-base.json')
    proof = doc['wgraph']
    assert all(ref[k] == proof[k] for k in ('pin', 'modules', 'locator'))
    assert len(doc['rows']) == len(proof['rows'])
    for r, w in zip(doc['rows'], proof['rows']):
        assert (w['job'], w['build'], w['cycle']) == (r['part'], r['build'], r['cycle'])
        assert w['key'] == r['identity'] and w['frame'] == '20260411134726'
        assert w['page_set'] == digest(r['pages']) and close(w['length'], r['length'])
        assert w['fibers'] == r['pieces'] and w['points'] == r['points']
        assert sum(w['crossings'].values()) == r['crossing']
        assert all(rr.m.hs(w[k]) for k in ('records', 'run_sha', 'locator_copy_sha'))
        assert w['run_sha'] != w['locator_copy_sha']
    return {k: sum(t[k] for t in proof['rows']) for k in ('fibers', 'points')}


def geometry(doc):
    # paths.py takes reference, candidate, candidate, reference.
    runs = [doc['rows'][i] for i in (1, 0, 3, 2)]
    g = doc['geometry']
    assert g['script'] == sha(HERE / 'paths.py') and g['source'] == doc['source']
    assert g['pages'] == [digest(r['pages']) for r in runs]
    assert g['box'] == rr.BOX and g['abs_cosine'] == .8 and g['radii'] == [1, 4, 8]
    assert g['crossing_radii'] == [4, 8, 16]
    assert len(g['crossing_counts']) == len(g['lengths']) == 4
    assert all(close(r['length'], n) for r, n in zip(runs, g['lengths']))
    expected = {'reference_repeat': ['0-3'], 'candidate_repeat': ['1-2'],
                'between': ['0-1', '0-2', '3-1', '3-2']}
    assert set(g['groups']) == set(expected)
    values = {}
    for key, names in expected.items():
        group = g['groups'][key]
        assert set(group['paths']) == {'1.0', '0.5'}
        gaps = {}
        for step, pairs in group['paths'].items():
            assert set(pairs) == set(names)
            length = [0.] * 4
            for label, pair in pairs.items():
                i, j = map(int, label.split('-'))
                for side, index in [('forward', i), ('backward', j)]:
                    a = pair[side]
                    assert len(a) == 4 and close(a[0], runs[index]['length'])
                    assert a[0] >= a[1] >= a[2] >= a[3] >= 0.
                    length = [u + v for u, v in zip(length, a)]
            gaps[step] = [v / length[0] for v in length[1:]]
        matches = [0, 0, 0]
        total = 0
        assert set(group['crossings']) == set(names)
        for label, axes in group['crossings'].items():
            assert len(axes) == 3
            i, j = map(int, label.split('-'))
            for axis, test in enumerate(axes):
                m, n = test['left'], test['right']
                assert m == g['crossing_counts'][i][axis] and n == g['crossing_counts'][j][axis]
                a, b, c = test['matches']
                assert 0 <= a <= b <= c <= min(m, n)
                matches = [v + w for v, w in zip(matches, [a, b, c])]
                total += m + n
        values[key] = dict(gap=gaps['1.0'],
                           max_change_pp=100 * max(abs(x - y) for x, y in zip(gaps['1.0'], gaps['0.5'])),
                           crossing_gap=[1 - 2 * a / total for a in matches])
    return values


def timings(rows):
    stats = [rr.m.timing(row) for row in rows]
    pairs = {}
    for key in ['command', 'tracing', 'cpu', 'per_mm_cpu', 'mm', 'pieces']:
        a, b, c, d = [v[key] for v in stats]
        pairs[key] = dict(reference=fmean([b, c]), new=fmean([a, d]),
                          ratio=(b+c)/(a+d), orders=[b/a, c/d], saved=1-(a+d)/(b+c))
    return pairs


def check(doc, mode, order, together=False):
    assert __debug__ and doc['mode'] == mode and doc['order'] == order
    assert len(doc['rows']) == len(order)
    base = ARCHIVE / 'region' / (mode + '.json')
    assert doc['prior'] == sha(base) and doc['inputs'] == sha(ARCHIVE / 'region/index.json')
    old = read(base)
    ref = old['build']
    extra = read(ARCHIVE / 'region/base.json')['extra']
    assert not set(extra).intersection(doc['more_blocks'])
    extra.update(doc['more_blocks'])
    assert digest(extra) == doc['block_index']
    inventory = rr.inventory(extra)
    assert len(inventory) == 6032 + len(doc['more_blocks'])
    for name, branch in [('D', 'candidate'), ('U', 'reference')]:
        if name in order:
            assert doc['versions'][name] == ref['modules'][branch]
    assert doc['native']['probe'] == ref['probe']
    assert set(doc['versions']) == set(order)
    assert len({v['volume'] for v in doc['versions'].values()}) == 1
    assert len({v['fiber_trace'] for v in doc['versions'].values()}) == len(set(order))
    if together:
        ids = doc['cpu_ids']
        assert len(set(ids)) == len(ids) == 4
    assert len({r['identity'] for r in doc['rows']}) == 1
    for i, r in enumerate(doc['rows']):
        assert r['build'] == order[i]
        cfg = dict(r['effective'])
        if together:
            assert r['cpus'] == ids[2*(i%2):2*(i%2)+2]
            assert cfg.pop('cache_bytes') == 512 * 1024**2
            assert close(r['end'] - r['begin'], r['elapsed'])
            if i % 2:
                prev = doc['rows'][i-1]
                assert 0 <= r['begin'] - prev['begin'] < 1
                assert prev['end'] > r['begin']
        else:
            assert r['identity'] == old['rows'][0]['identity']
        assert r['summary']['seed_candidates'] == old['rows'][0]['summary']['seed_candidates'] == 78680
        modules = {rr.SEQ[i]: doc['versions'][r['build']]}
        rr.check_row(dict(r, effective=cfg), i, mode, {'modules': modules}, inventory)
    if order == 'A':
        a = doc['rows'][0]['replay']
        assert 0 < a['terminal'] <= a['parents'] + a['final']
        assert 0 < a['winners'] <= 8 * a['final']
        assert 0 <= a['deferred'] <= a['final']
        assert 0 <= a['chosen_parents'] <= 32 * a['parents']
        assert (a['parents'] == 0) == (mode == 'base')
        assert a['winners'] + a['chosen_parents'] <= a['kept'] <= a['possible']
        return dict(replay=a)
    return dict(timing=timings(doc['rows']), imported=imports(doc), paths=geometry(doc))
