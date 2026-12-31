"""Verify the one-worker comparisons against the archived unmodified tracer. Standard library only."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / 'reproduction'
FILES = {'base': 'full.json', 'limited': 'results.json'}
ANCHOR = {'base': 'upstream', 'limited': 'limited'}


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value):
    raw = json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def verify(doc, sequence, rounds, subset=False):
    assert __debug__ and set(sequence) == set(doc['builds'])
    assert doc['cycles'] == rounds and sorted(doc['modes']) == sorted(FILES)
    assert doc['reference'] == sha(ARCHIVE / 'capped/with-tests.patch')
    manifest = ARCHIVE / 'sources/inputs-scan1.json'
    assert doc['inputs'] == sha(manifest)
    sources = read(manifest)['scrolls']
    refs = {}
    for method, name in FILES.items():
        path = ARCHIVE / 'capped' / name
        assert sha(path) == doc['anchors'][method]
        prior = read(path)
        for build, exe in [('D', 'extended_plain'), ('U', 'small_reference_plain')]:
            if build in sequence:
                assert prior['build']['binaries'][exe] == doc['builds'][build]
        for r in prior['rows']:
            if r['version'] == ANCHOR[method] and r['cycle'] == 0:
                refs[method, r['site']] = r
    sites = doc['sites']
    assert len(set(sites)) == len(sites)
    assert len(sites) == (3 if subset else 12)
    if not subset:
        assert set(refs) == {(m, s) for s in sites for m in FILES}
    expected = []
    for j, site in enumerate(sites):
        for mi, method in enumerate(doc['modes']):
            for r in range(rounds):
                order = sequence[::-1] if (j + mi + r) % 2 else sequence
                expected.extend((site, method, -1 if v == 'read' else r, v) for v in order)
    assert expected == [(x['site'], x['method'], x['cycle'], x['build']) for x in doc['rows']]
    opened, audits = 0, Counter()
    for row in doc['rows']:
        version, method, site = row['build'], row['method'], row['site']
        assert row['binary'] == doc['builds'][version]
        baseline = refs[method, site]
        assert len(row['pages']) == 8 and row['pages'] == baseline['pages']
        assert row['read'] == digest(baseline['read'])
        counters = {k: v for k, v in baseline['summary'].items() if not k.endswith('seconds')}
        assert row['counters'] == digest(counters)
        assert counters['complete'] and counters['workers'] == 1
        assert 0 < row['times']['wall_seconds'] <= row['elapsed'] < math.inf
        assert 0 < row['times']['cpu_seconds'] < math.inf
        if version == 'read':
            files = sources[site.rsplit('-', 1)[0]]['files']
            keys = [k for k, flag in row['opened'] if flag == 1 and files[k]['status'] == 200]
            assert len(set(keys)) == len(row['opened']) and keys == sorted(keys)
            if counters['started_pairs']:
                assert all(any(k.startswith(p) for k in keys) for p in ('ct.zarr/', 'original/'))
            opened += len(keys)
        if version == 'audit':
            counts = row['replay']
            assert all(type(v) is int and v >= 0 for v in counts.values())
            assert counts['chosen_parents'] <= 32 * counts['parents']
            assert counts['winners'] <= 8 * counts['final']
            assert counts['deferred'] <= counts['final']
            assert counts['kept'] <= counts['possible']
            audits.update(counts)
    if opened or audits:
        return {'reads': opened, 'replay': dict(audits)}
    results = {}
    for method in FILES:
        def mean(site, version, field):
            group = [r for r in doc['rows'] if (r['site'], r['method'], r['build']) == (site, method, version)]
            assert len(group) == rounds
            return fmean(x['times'][field] for x in group)

        totals = {}
        for field in ('wall_seconds', 'cpu_seconds'):
            data = {v: [mean(s, v, field) for s in sites] for v in sequence}
            baseline = sum(data[sequence[0]])
            totals[field] = {
                v: {'seconds': sum(a), 'saved': 1 - sum(a) / baseline,
                    'faster_sites': sum(x < y for x, y in zip(a, data[sequence[0]]))}
                for v, a in data.items()
            }
        totals['pages_per_pass'] = sum(len(refs[method, s]['pages']) for s in sites)
        totals['empty_sites'] = [s for s in sites if not refs[method, s]['read']['records']]
        results[method] = totals
    return results


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    print(verify(read(HERE / 'screen.json'), ['D', 'E', 'test'], 2))
    print(verify(read(HERE / 'replay-small.json'), ['audit'], 1, subset=True))
