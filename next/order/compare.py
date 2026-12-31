"""Try an ordered build against the same workload run with one tracing worker.

Supply two trusted Linux builds and a resolved, bounded local config. Run on
fresh output directories. Output config files can include local data paths.
"""
import argparse
import json
import mmap
import os
from pathlib import Path
import subprocess
import sys
import time

REGION = Path(__file__).resolve().parents[2] / 'reproduction' / 'region'
sys.path.insert(0, str(REGION))
from compare_builds import bounded, check, digest, libraries, observe, read


def policy_counts(summary):
    exclude = {'workers', 'cpu_seconds', 'wall_seconds', 'worker_tier_seconds', 'reverse_seconds'}
    return {k: v for k, v in summary.items() if k not in exclude}


def matching(rows):
    check(len(rows) >= 2, 'need a reference and a trial')
    original = rows[0]
    results = []
    for row in rows[1:]:
        a, b = original['pages'], row['pages']
        x, y = original['counts'], row['counts']
        results.append(dict(
            workers=row['workers'],
            different_pages=sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k)),
            different_counts=sorted(k for k in set(x) | set(y) if k not in x or k not in y or x[k] != y[k]),
            seconds=row['seconds'], cpu_seconds=row['cpu_seconds']))
    return results


def run(args):
    runner = args.villa / 'volume-cartographer/scripts/run_fiber_stream_volume.py'
    check(runner.is_file(), 'missing upstream launcher')
    cfg = read(args.config)
    names = bounded(cfg)
    stream = cfg['stream']
    check(not stream.get('ordered_workers'), 'start from an ordinary configuration')
    check(all(type(stream.get(k)) is int and stream[k] > 0 for k in ('active_fibers', 'seed_workers')),
          'specify fixed active_fibers and seed_workers in stream')
    check(all(n >= 2 for n in args.workers), 'ordered trials require two or more workers')
    builds = {'baseline': args.baseline, 'ordered': args.ordered}
    modules = {k: libraries(p) for k, p in builds.items()}
    check(modules['baseline']['fiber_trace'] != modules['ordered']['fiber_trace'], 'same tracer')
    # The pinned upstream CLI can echo an unused setting. Reject an obvious build mix-up.
    lib, = (args.ordered / 'python/vc').glob('fiber_trace.*.so')
    with lib.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        check(data.find(b'ordered_workers') >= 0, 'ordered setting absent from this binary')
    args.out.mkdir()
    report = dict(modules=modules, launcher=digest(runner), source=digest(args.config), runs=[])
    for i, n in enumerate([1] + args.workers):
        key = 'baseline' if i == 0 else 'ordered'
        job = args.out / str(i)
        job.mkdir()
        trial = dict(cfg, stream=dict(stream, workers=n))
        trial['stream'].pop('ordered_workers', None)
        if i:
            trial['stream']['ordered_workers'] = True
        frozen = job / 'config.json'
        frozen.write_text(json.dumps(trial, indent=2, allow_nan=False) + '\n', encoding='utf-8')
        check(digest(runner) == report['launcher'] and libraries(builds[key]) == modules[key], 'build drift')
        env = dict(os.environ, VC_BUILD_DIR=str(builds[key]), PYTHONDONTWRITEBYTECODE='1')
        with (job / 'log.txt').open('xb') as log:
            start = time.monotonic()
            subprocess.run([sys.executable, '-B', runner, frozen, job / 'out'],
                           cwd=job, env=env, stdout=log, check=True)
            seconds = time.monotonic() - start
        row = observe(job, names, trial, seconds)
        check(row['workers'] == n, 'different worker count')
        counts = policy_counts(read(job / 'out/summary.json'))
        check(counts['active_fiber_limit'] == stream['active_fibers'], 'different capacity')
        report['runs'].append(dict(row, build=key, counts=counts))
        print(key, n, 'workers,', round(seconds, 3), 's,', row['pieces'], 'pieces', flush=True)
    results = matching(report['runs'])
    report['comparison'] = results
    (args.out / 'report.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    for pair in results:
        print(pair['workers'], 'workers,', len(pair['different_pages']), 'different pages,',
              len(pair['different_counts']), 'different counts')
    if any(pair['different_pages'] or pair['different_counts'] for pair in results):
        raise SystemExit(2)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('villa', 'baseline', 'ordered', 'config', 'out'):
        parser.add_argument('--' + name, type=lambda p: Path(p).expanduser().resolve(), required=True)
    parser.add_argument('--workers', nargs='+', type=int, default=[4, 2, 4])
    run(parser.parse_args())
