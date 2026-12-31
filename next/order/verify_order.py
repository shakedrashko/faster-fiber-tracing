"""Check all the recorded compressed tiles, summaries and timings without new downloads."""
from copy import deepcopy
from itertools import permutations, product
import math
from pathlib import Path
from statistics import fmean
import sys

ORDER = Path(__file__).resolve().parent
sys.path.insert(0, str(ORDER.parent))
from measurements import imports, rr
from small import ARCHIVE, HERE, digest, read, sha
from order.compare import matching, policy_counts

FAST = read(HERE / 'first_fast.json')
DEMO = read(HERE / 'demo_e.json')['report']


def setup(doc):
    q = doc['ordered']
    assert q['patch'] == sha(ORDER / 'ordered.patch')
    assert q['original'] == 'c1870c5c533c27a500c1842b6a6ee5c7d56b4dd574b9143efc6724b5d0f71072'
    assert q['probe'] == FAST['native']['probe'] and q['tracer'] == FAST['native']['objects']['FiberTrace.o']
    assert doc['script'] == FAST['script'] == DEMO['launcher']
    assert all(rr.m.hs(q[k]) for k in ('source', 'object'))
    builds = dict(FAST['versions'], N=q['ordered'], O=q['ordered'])
    assert len({v['volume'] for v in builds.values()}) == 1
    assert len({v['fiber_trace'] for v in builds.values()}) == 3
    for name, item in doc['versions'].items():
        assert item == builds[name[0]]
    return builds


def check_example(builds):
    doc = read(ORDER / 'example.json')
    report = doc['report']
    assert doc['driver'] == sha(ORDER / 'compare.py')
    assert doc['rejected_unmodified_stream']
    assert report['launcher'] == DEMO['launcher']
    assert report['modules'] == dict(baseline=builds['U'], ordered=builds['O'])
    rows = report['runs']
    assert [r['workers'] for r in rows] == [1, 4, 2, 4]
    assert len(doc['reads']) == len(rows) and min(doc['reads']) > 0
    expected = read(HERE.parent / 'example.json')['expected']
    assert all(row[k] == v for row in rows for k, v in expected.items())
    assert report['comparison'] == matching(rows)
    assert all(not x['different_pages'] and not x['different_counts'] for x in matching(rows))
    changed = deepcopy(rows)
    page = next(iter(changed[0]['pages']))
    changed[1]['pages'][page] = '0' * 64
    changed[2]['counts']['finished_pairs'] += 1
    test = matching(changed)
    assert test[0]['different_pages'] == [page] and test[1]['different_counts'] == ['finished_pairs']


def compare(rows, order, cfg, files, builds):
    expected = {'_'.join(map(str, k)) + '.msgpack.zst' for k in cfg['keys_xyz']}
    assert len(rows) == len(order) and len(expected) == len(cfg['keys_xyz'])
    counts = policy_counts(rows[0]['summary'])
    ids = {}
    for r, label in zip(rows, order):
        build, n = label[0], int(label[1:])
        assert r['probe'] and r['build'] == label and r['modules'] == builds[build]
        trial = deepcopy(cfg)
        trial['stream']['workers'] = n
        if build == 'O':
            trial['stream']['ordered_workers'] = True
        assert r['effective'] == trial
        assert rr.m.hs(r['identity']) and ids.setdefault(build == 'O', r['identity']) == r['identity']
        assert set(r['opened']) <= set(files)
        assert all(v and set(v) <= {'fiber_trace', 'volume'} for v in r['opened'].values())
        assert all(any(k.startswith(t) for k in r['opened']) for t in (rr.H, rr.T))
        assert all(rr.m.hs(v) for v in r['pages'].values())
        assert set(r['pages']) == set(r['by_tile']) == expected
        assert all(r[k] == rows[0][k] for k in ('pages', 'by_tile', 'points', 'pieces', 'length', 'maximum'))
        s = r['summary']
        assert s['complete'] and s['workers'] == n and s['active_fiber_limit'] == 40
        assert 0 < s['peak_active_fibers'] <= 40 and s['active_fibers'] == s['busy_workers'] == 0
        assert s['seed_candidates'] > 0 and s['started_pairs'] == s['finished_pairs'] > 0
        assert s['finished_tiles'] == s['total_tiles'] == len(expected)
        assert s['pieces'] == r['pieces'] == sum(r['by_tile'].values()) > 0
        assert math.isclose(s['kept_base'], r['length'], rel_tol=1.e-7)
        assert r['points'] >= 48 * r['pieces']
        assert math.isfinite(r['elapsed']) and 0 < s['wall_seconds'] <= r['elapsed'] and s['cpu_seconds'] > 0
        assert policy_counts(s) == counts
    assert len(ids) == len(set(ids.values())) == 2


def region(doc, order, mode, size):
    builds = setup(doc)
    assert doc['mode'] == mode and doc['tiles'] == size and doc['order'] == order
    assert doc['inputs'] == FAST['inputs']
    extra = read(ARCHIVE / 'region/base.json')['extra']
    assert not set(extra).intersection(doc['more_blocks'])
    extra.update(doc['more_blocks'])
    assert digest(extra) == doc['block_index']
    files = rr.inventory(extra)
    cfg = rr.expected(mode) if size == 64 else rr.m.frame(4, mode)
    seeds = 78680 if size == 64 else 10994
    rows = doc['rows']
    compare(rows, order, cfg, files, builds)
    for i, row in enumerate(rows):
        assert row['method'] == order[i] and row['part'] == 'job-%02d' % i
        assert row['cycle'] == order[:i].count(order[i])
        assert row['summary']['seed_candidates'] == seeds
        assert math.isclose(row['calendar'], row['elapsed'], abs_tol=0.5)
        if i:
            assert row['same_pages'] == size and row['changed_counts'] == []
    if size == 64:
        print('Imported', imports(doc))
        proof = doc['wgraph']['rows']
        assert len({w['page_set'] for w in proof}) == 1
        assert len({(w['key'], w['records']) for w in proof}) == 2
        assert len({w['records'] for w in proof}) == 2
        if mode == 'limited':
            assert all(len(r['opened']) == 1331 and set(r['opened']) == set(rows[0]['opened']) for r in rows)
    for key in dict.fromkeys(order):
        group = [r for r in rows if r['build'] == key]
        print(mode, size, key, 'seconds', [round(r['elapsed'], 2) for r in group],
              'mean CPU seconds', round(fmean(r['summary']['cpu_seconds'] for r in group), 2))
    print(size, 'equal pages in each run,', rows[0]['pieces'], 'pieces,', rows[0]['points'], 'points')
    return builds


def portable(doc, mode):
    builds = setup(doc)
    path = ARCHIVE / 'sources/inputs-scan1.json'
    assert doc['inputs'] == sha(path) and doc['mode'] == mode
    scans = read(path)['scrolls']
    assert len(doc['rows']) == 3 * len(scans) == 18
    for j, (name, item) in enumerate(sorted(scans.items())):
        c = item['sites']['low']['center_xyz']
        cfg = rr.m.frame(4, mode)
        cfg['source_identity'] = 'fixture:' + item['files']['original/.zattrs']['sha256']
        cfg['chunks']['core_base'] = 256
        cfg['keys_xyz'] = [list(k) for k in product(*(range(x // 256 - 1, x // 256 + 1) for x in c))]
        cfg['stream']['box_base_xyz'] = [[x + v for x in c] for v in (-256, 256)]
        order = list(permutations(('U1', 'E1', 'O4')))[j if mode == 'limited' else 5 - j]
        rows = doc['rows'][j * 3:j * 3 + 3]
        assert all(r['site'] == name and r['part'] == 'job-%02d' % (3 * j + i) for i, r in enumerate(rows))
        compare(rows, order, cfg, item['files'], builds)
        print(mode, name, '8 matching pages', rows[0]['pieces'], 'pieces')
    print('Total pieces per build', sum(r['pieces'] for r in doc['rows'][::3]))
