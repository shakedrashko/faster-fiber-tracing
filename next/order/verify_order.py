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


def portable(doc, mode, supplement):
    builds = setup(doc)
    path = ARCHIVE / 'sources/inputs-scan1.json'
    assert doc['inputs'] == sha(path) and doc['mode'] == mode
    scans = read(path)['scrolls']
    assert doc['extended'] == sha(ORDER / supplement)
    extension = read(ORDER / supplement)
    assert set(scans) == set(extension)
    for name, extra in extension.items():
        item = scans[name]
        c = item['sites']['low']['center_xyz'][::-1]
        for key, spec in extra.items():
            prefix, *parts = key.split('/')
            assert (key.startswith('original/sd2/2/0/') and len(parts) == 6) or (
                key.startswith('ct.zarr/2/') and len(parts) == 4)
            assert all(k.isdigit() for k in parts[-3:])
            side = 256 if prefix == 'original' else 512
            assert all(abs((int(z) + .5) * side - x) < 4096 for z, x in zip(parts[-3:], c))
            assert key not in item['files'] and spec['status'] == 200
            assert rr.m.hs(spec['sha256']) and 0 < spec['bytes'] <= 2**21
        item['files'].update(extra)
    if 'attempts' in doc:
        assert mode == 'base' and set(doc['attempts']) == set(scans)
        for name, attempts in doc['attempts'].items():
            assert attempts
            for i, trial in enumerate(attempts):
                if trial.get('pending'):
                    assert i == len(attempts) - 1 and name in doc['omitted'] and i
                    assert doc['omitted'][name] == attempts[i - 1]['failed']
                    continue
                assert all(rr.m.hs(trial[k]) for k in ('source', 'extension', 'launcher'))
                if 'failed' in trial:
                    failed = trial['failed']
                    assert failed['missing'] and failed['version'] in ('U1', 'E1', 'O4')
                    if i == len(attempts) - 1:
                        assert doc['omitted'][name] == failed
                    elif name not in doc['omitted']:
                        assert set(failed['missing']) <= set(scans[name]['files'])
                else:
                    assert i == len(attempts) - 1 and name not in doc['omitted']
    if 'recovery' in doc:
        retry = doc['recovery']
        assert rr.m.hs(retry['original']) and rr.m.hs(retry['original_extension'])
        assert all(rr.m.hs(v) for v in retry['reruns'].values())
        retried = set(retry['reruns'])
        assert retried == set(retry['excluded']) == set(scans) - set(retry['retained'])
        assert all(retry['excluded'][k]['missing'] for k in retried)
        assert set(doc['omitted']) <= retried
    assert set(doc['omitted']) <= set(scans) and len(scans) == 6
    assert len(doc['rows']) == 3 * (6 - len(doc['omitted'])) > 0
    for j, (name, item) in enumerate(sorted(scans.items())):
        c = item['sites']['low']['center_xyz']
        cfg = rr.m.frame(4, mode)
        cfg['source_identity'] = 'fixture:' + item['files']['original/.zattrs']['sha256']
        cfg['chunks']['core_base'] = 256
        cfg['keys_xyz'] = [list(k) for k in product(*(range(x // 256 - 1, x // 256 + 1) for x in c))]
        cfg['stream']['box_base_xyz'] = [[x + v for x in c] for v in (-256, 256)]
        order = list(permutations(('U1', 'E1', 'O4')))[j if mode == 'limited' else 5 - j]
        if name in doc['omitted']:
            skipped = doc['omitted'][name]
            assert skipped['part'] == 'job-%02d' % (3 * j + order.index(skipped['version']))
            assert skipped['missing'] and not any(r['site'] == name for r in doc['rows'])
            print(mode, name, 'omitted for', len(skipped['missing']), 'unverified keys')
            continue
        rows = [r for r in doc['rows'] if r['site'] == name]
        assert all(r['site'] == name and r['part'] == 'job-%02d' % (3 * j + i) for i, r in enumerate(rows))
        compare(rows, order, cfg, item['files'], builds)
        print(mode, name, '8 matching pages', rows[0]['pieces'], 'pieces')
    print('Total pieces per build', sum(r['pieces'] for r in doc['rows'][::3]))


def check_replays(record):
    from order.prepare import plan, compact
    site = 'PHerc0332'
    jobs, _ = plan(record, site)
    small = compact(record, site, jobs)
    proofs = read(ORDER / 'compact.json')
    assert len(proofs) == len({(p['compact'], p['record']['ordered']) for p in proofs}) == 4
    baseline, = [r for r in record['rows'] if r['site'] == site and r['build'] == 'U1']
    target = dict(pages=baseline['pages'], counts=policy_counts(baseline['summary']))
    for p in proofs:
        r = p['record']
        expected = small if p['compact'] else jobs
        assert len(expected) == p['staged_files']
        assert sum(v[1] for v in expected.values()) == p['staged_bytes']
        assert rr.m.hs(p['driver'])
        if p['compact']:
            assert p['driver'] == sha(ORDER / 'prepare.py')
        assert r['site'] == site and r['record'] == sha(ORDER / 'six_cap.json')
        assert r['mode'] == 'limited' and r['launcher'] == record['script']
        label = 'O4' if r['ordered'] else 'E1'
        row, = [v for v in record['rows'] if v['site'] == site and v['build'] == label]
        assert sorted(row['opened']) == p['opened'] and set(p['opened']) <= set(expected)
        assert p['reads'] == len(p['opened']) == 105
        assert r['modules'] == row['modules']
        sources = dict(read(HERE / 'tests.json')['files'])
        sources['src/fiber_tracer/FiberStreamVolume.cpp'] = record['ordered']['source' if r['ordered'] else 'original']
        assert r['sources'] == sources
        obs = r['observed']
        assert obs['workers'] == int(label[-1]) and obs['seconds'] >= obs['wall_seconds'] > 0
        assert obs['counts'] == target['counts'] and obs['pages'] == target['pages']
        for key in ('pieces', 'finished_pairs', 'seed_candidates', 'kept_base'):
            assert obs[key] == target['counts'][key]
        assert matching([target, obs]) == [r['comparison']]
    print('Replayed capped PHerc0332 with two builds and both cache sizes, 105 checked reads per run.')


def check_sections(record):
    from order.prepare import plan, compact
    from base64 import b64decode
    from struct import unpack
    import zlib

    def png(data, size, kind):
        assert data[:8] == b'\x89PNG\r\n\x1a\n'
        pos = 8
        names, parts = [], []
        while pos < len(data):
            length, = unpack('>I', data[pos:pos + 4])
            item = data[pos + 4:pos + 8 + length]
            crc, = unpack('>I', data[pos + 8 + length:pos + 12 + length])
            pos += 12 + length
            assert zlib.crc32(item) == crc
            names.append(item[:4])
            if item[:4] == b'IHDR':
                assert unpack('>IIBBBBB', item[4:]) == (*size, 8, kind, 0, 0, 0)
            if item[:4] == b'IDAT':
                parts.append(item[4:])
            if item[:4] == b'IEND':
                assert len(item) == 4
        assert names == [b'IHDR'] + [b'IDAT'] * len(parts) + [b'IEND']
        assert len(zlib.decompress(b''.join(parts))) == size[1] * (1 + size[0] * (3 if kind else 1))

    png((ORDER / 'sections.png').read_bytes(), (1092, 1226), 2)
    html = (ORDER / 'explore.html').read_text(encoding='utf-8')
    before, after = (ORDER / 'explore.tpl').read_text(encoding='utf-8').split('_SECTIONS_')
    assert html.startswith(before) and html.endswith(after)
    payload = html[len(before):-len(after)]
    assert '<' not in payload
    import json
    data = json.loads(payload)
    ref = {r['site']: r for r in record['rows'] if r['build'] == 'U1'}
    assert set(data) == set(ref) and len(ref) == 6
    for key, cases in data.items():
        row = ref[key]
        jobs, cfg = plan(record, key)
        smaller = compact(record, key, jobs)
        assert set(smaller) < set(jobs)
        assert all(set(r['opened']) <= set(smaller) for r in record['rows'] if r['site'] == key)
        if key == 'PHerc0332':
            assert len(smaller) == 115 and sum(v[1] for v in smaller.values()) == 74092850
        assert len(cases) == row['pieces']
        assert sum(q['points'] for q in cases) == row['points']
        lo, hi = row['effective']['stream']['box_base_xyz']
        for q in cases:
            assert set(q) == {'xyz', 'lines', 'png', 'points'} and q['points'] >= 48
            png(b64decode(q['png'], validate=True), (209, 81), 0)
            assert len(q['xyz']) == 3 and all(a <= v <= b for v, a, b in zip(q['xyz'], lo, hi))
            assert 0 < len(q['lines']) < q['points']
            assert all(len(p) == 4 and all(math.isfinite(x) for x in p) for p in q['lines'])
            assert any([208., 80.] in (p[:2], p[2:]) for p in q['lines'])
    print('Checked CT thumbnails and projected lines for', sum(map(len, data.values())), 'pieces')
