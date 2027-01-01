"""Offline checks for the supplementary measurements. Run without -O from a clean checkout."""
from copy import deepcopy

from controls.check_points import report
from small import HERE, read, sha, verify
import measurements
import compare_builds as comparator

TRACE = 'src/fiber_tracer/FiberTrace.cpp'


def must_fail(label, action):
    try:
        action()
    except (AssertionError, ValueError):
        return
    raise RuntimeError('unexpectedly accepted ' + label)


def tests():
    stored = read(HERE / 'tests.json')
    assert stored['pin'] == read(HERE.parent / 'upstream.json')['experiment']
    assert stored['patch'] == sha(HERE / 'search.patch')
    files = [line[6:] for line in (HERE / 'search.patch').read_text(encoding='utf-8').splitlines()
             if line.startswith('+++ b/')]
    assert len(files) == 4 and set(files) == {'volume-cartographer/core/' + n for n in stored['files']}
    cases = {(r['build'], r['suite']): r['log'] for r in stored['tests']}
    assert len(stored['tests']) == 4
    for b in ('upstream', 'candidate'):
        for s, n in [('prediction_channels', 17), ('trace3d', 51)]:
            assert cases[b, s].strip() == f'{n} test case(s) passed'
    extra = read(HERE / 'additional.json')
    for tag, item in extra.items():
        assert item['input'] == stored['files'][TRACE]
        assert item['patch'] == sha(HERE / (tag + '-after.patch'))
    return stored['files'][TRACE], extra


def demo():
    data = read(HERE / 'demo_e.json')
    assert all(sha(HERE.parent / name) == expected for name, expected in data['scripts'].items())
    expected = read(HERE.parent / 'example.json')['expected']
    runs = data['report']['runs']
    assert data['report']['comparison'] == comparator.summarize(runs)
    assert len(runs) == len(data['read_counts']) == 4 and min(data['read_counts'].values()) > 0
    shadow = read(HERE / 'demo_a.json')
    assert shadow['driver'] == sha(HERE / 'audit.py')
    for r in runs + [shadow['observation']]:
        assert all(r[k] == v for k, v in expected.items()) and r['workers'] == 1
    assert shadow['replay']['chosen_parents'] and shadow['replay']['winners']
    return data['report']['modules'], shadow['modules']


def small(checks):
    screen = read(HERE / 'screen.json')
    replay = read(HERE / 'replay-small.json')
    assert screen['builds']['test'] == checks['test']['binary']
    assert replay['builds']['audit'] == checks['replay']['binary']
    rows = verify(screen, ['D', 'E', 'test'], 2)
    for mode, stats in rows.items():
        wall = stats['wall_seconds']
        print(mode, 'sum of site means and faster sites vs D',
              [(v, round(r['seconds'], 3), r['faster_sites']) for v, r in wall.items()])
    print('Input check', verify(read(HERE / 'reads.json'), ['read'], 1)['reads'], 'successful key checks')
    print('Small replay', verify(replay, ['audit'], 1, subset=True)['replay'])
    changed = deepcopy(screen)
    row = changed['rows'][1]
    row['pages'][next(iter(row['pages']))] = '0' * 64
    must_fail('changed page', lambda: verify(changed, ['D', 'E', 'test'], 2))
    changed = deepcopy(screen)
    changed['rows'][1]['counters'] = 'a' * 64
    must_fail('different counters', lambda: verify(changed, ['D', 'E', 'test'], 2))
    return screen['builds']['E']


def large(name, mode, order, source, binary, modules, together=False):
    doc = read(HERE / name)
    assert doc['native']['sources'] == {TRACE: source}
    assert doc['small'] == binary and doc['versions'][order[0]] == modules
    stats = measurements.check(doc, mode, order, together)
    if order == 'A':
        print(mode, 'live replay', stats['replay'])
        return stats
    print(name, 'reference and new command times in seconds, speedup in each pair')
    for r in doc['rows']:
        print(' ', r['build'], round(r['elapsed'], 2), 'seconds,', r['pieces'], 'pieces,',
              round(r['length']*.0024, 2), 'mm')
    for k in ('command', 'per_mm_cpu'):
        print(k, stats['timing'][k])
    print('Imported', stats['imported'])
    for key, item in stats['paths'].items():
        print(key, 'unmatched at 1/4/8 voxels', *(f'{x:.3%}' for x in item['gap']),
              'max spacing sensitivity', round(item['max_change_pp'], 4), 'pp')
    changed = deepcopy(doc)
    changed['rows'][0]['summary']['seed_candidates'] += 1
    must_fail('wrong seeds', lambda: measurements.check(changed, mode, order, together))
    changed = deepcopy(doc)
    changed['wgraph']['rows'][0]['points'] += 1
    must_fail('inconsistent import', lambda: measurements.imports(changed))
    changed = deepcopy(doc)
    changed['geometry']['lengths'][0] *= 2
    must_fail('inconsistent length', lambda: measurements.geometry(changed))
    return stats


def one_build():
    doc = read(HERE / 'single.json')
    assert doc['driver'] == sha(HERE / 'single.py')
    assert doc['rejected'] == ['unpatched_sources', 'ordered_option_missing']
    ref = read(HERE.parent / 'example.json')['expected']
    demo = read(HERE / 'demo_e.json')['report']
    extra = read(HERE / 'order/policy64.json')['ordered']
    for name, ordered in [('normal', False), ('ordered', True)]:
        test = doc[name]
        report = test['report']
        assert report['launcher'] == demo['launcher'] and test['reads'] > 0
        assert report['ordered'] == ordered and report['differing_fields'] == []
        assert report['modules'] == (extra['ordered'] if ordered else demo['modules']['patched'])
        sources = read(HERE / 'tests.json')['files']
        sources['src/fiber_tracer/FiberStreamVolume.cpp'] = extra['source' if ordered else 'original']
        assert report['sources'] == sources
        obs = report['observed']
        assert obs['workers'] == (4 if ordered else 1) and all(obs[k] == v for k, v in ref.items())
    print('Single-build starter matched both recorded configurations.')


def main():
    if not __debug__:
        raise RuntimeError('run without -O')
    inventory = read(HERE / 'inventory.json')
    assert all((HERE / k).resolve().is_relative_to(HERE) and sha(HERE / k) == v for k, v in inventory.items())
    one_build()
    source, extras = tests()
    modules, audit = demo()
    print('Both native suites and the one-tile example verified.')
    binary = small(extras)
    print('Directed controls', report())
    control = read(HERE / 'control.json')
    assert control['builds']['E'] == binary
    for mode, info in verify(control, ['U', 'E'], 2).items():
        print(mode, 'vs upstream, summed site means', info['wall_seconds'])
        assert info['pages_per_pass'] == 96 and info['empty_sites'] == ['PHercMANB-middle']
        counts = 0
        for site in control['sites']:
            pairs = [r for r in control['rows'] if r['method'] == mode and r['site'] == site]
            for cycle in range(2):
                times = {r['build']: r['times']['wall_seconds'] for r in pairs if r['cycle'] == cycle}
                counts += times['E'] < times['U']
        print(counts, 'of 24 pairs faster')
        scans = sorted({s.rsplit('-', 1)[0] for s in control['sites']})
        assert len(scans) == 6
        savings = []
        for omit in scans:
            rows = [r for r in control['rows'] if r['method'] == mode and r['site'].rsplit('-', 1)[0] != omit]
            assert len(rows) == 40
            u, e = [sum(r['times']['wall_seconds'] for r in rows if r['build'] == b) for b in ('U', 'E')]
            savings.append(1 - e / u)
        print('Omit one scroll at a time', f'{min(savings):.1%}', 'to', f'{max(savings):.1%}')
    large('first_fast.json', 'limited', 'EUUE', source, binary, modules['patched'])
    large('second_full.json', 'base', 'EDDE', source, binary, modules['patched'])
    large('swap_cap.json', 'limited', 'EDDE', source, binary, modules['patched'], together=True)
    limited = large('audit_fast.json', 'limited', 'A', extras['replay']['output'], extras['replay']['binary'], audit)
    full = large('audit_full.json', 'base', 'A', extras['replay']['output'], extras['replay']['binary'], audit)
    print('Verified continuations', limited['replay']['winners'] + full['replay']['winners'])
    from order import verify_order as schedule
    records = HERE / 'order'
    builds = schedule.region(read(records / 'policy8.json'), ['U1', 'E1', 'O4', 'O2', 'O4', 'N1'], 'limited', 8)
    schedule.check_example(builds)
    schedule.region(read(records / 'policy64.json'), ['U1', 'E1', 'O4', 'O2', 'O4'], 'limited', 64)
    schedule.region(read(records / 'policyfull.json'), ['E1', 'O4', 'O2', 'O4'], 'base', 64)
    schedule.portable(read(records / 'six_cap.json'), 'limited', 'outer.json')
    schedule.portable(read(records / 'fixed_full.json'), 'base', 'edgepass.json')
    schedule.check_sections(read(records / 'six_cap.json'))
    schedule.check_replays(read(records / 'six_cap.json'))
    print(len(inventory), 'file digests matched. Changed pages, counters, seeds, point totals and lengths rejected.')


if __name__ == '__main__':
    main()
