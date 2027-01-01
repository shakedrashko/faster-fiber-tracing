"""Check one trusted Linux build against the recorded Paris 4 example.

Use --cache for existing data or --fetch to download the 35 verified objects.
Select --ordered to test the optional scheduling change with four workers.
All results are local. Use a new output folder outside this repository.
"""
import argparse
import json
import mmap
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'reproduction' / 'region')]
import example
from compare_builds import bounded, check, digest, libraries, observe, read


def path(value):
    return Path(value).expanduser().resolve()


def inspect(args):
    vc = args.villa / 'volume-cartographer'
    launcher = vc / 'scripts/run_fiber_stream_volume.py'
    tests = read(HERE / 'tests.json')
    check(digest(launcher) == read(HERE / 'demo_e.json')['report']['launcher'],
          'expected the pinned Python launcher')
    check(digest(HERE / 'search.patch') == tests['patch'], 'different search.patch')
    sources = dict(tests['files'])
    optional = read(HERE / 'order/policy64.json')['ordered']
    stream = 'src/fiber_tracer/FiberStreamVolume.cpp'
    sources[stream] = optional['source'] if args.ordered else optional['original']
    for key, h in sources.items():
        check(digest(vc / 'core' / key) == h, 'check the revision and patch at ' + key)
    libs = libraries(args.build)
    lib, = (args.build / 'python/vc').glob('fiber_trace.*.so')
    with lib.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        check((data.find(b'ordered_workers') >= 0) == args.ordered,
              'ordered option and library seem inconsistent')
    return launcher, libs, sources


def trial(args):
    check(not args.out.is_relative_to(ROOT), 'keep trial files outside this repository')
    check(not args.out.exists(), 'choose a new output directory')
    launcher, modules, sources = inspect(args)
    args.out.mkdir(parents=True)
    example.stage(args.out, args.cache)
    cfg = read(args.out / 'trace.json')
    if args.ordered:
        cfg['stream'].update(ordered_workers=True, workers=4)
    names = bounded(cfg)
    job = args.out / 'run'
    job.mkdir()
    config = job / 'config.json'
    config.write_text(json.dumps(cfg, indent=2) + '\n', encoding='utf-8')
    env = dict(os.environ, VC_BUILD_DIR=str(args.build), PYTHONDONTWRITEBYTECODE='1')
    with (job / 'log.txt').open('xb') as log:
        start = time.monotonic()
        subprocess.run([sys.executable, '-B', launcher, config, job / 'out'],
                       cwd=job, env=env, stdout=log, check=True)
        dt = time.monotonic() - start
    observation = observe(job, names, cfg, dt)
    check(observation['workers'] == cfg['stream']['workers'], 'different number of workers')
    expected = read(ROOT / 'example.json')['expected']
    changes = [k for k, target in expected.items() if observation[k] != target]
    report = dict(ordered=args.ordered, modules=modules, launcher=digest(launcher), sources=sources,
                  observed=observation, differing_fields=changes)
    output = args.out / 'report.json'
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print('Report:', output)
    if changes:
        print('Different from reference:', ', '.join(changes))
        raise SystemExit(2)
    print('Matched the reference tile and counts:', observation['seed_candidates'], 'seeds,',
          observation['finished_pairs'], 'traced pairs,', observation['pieces'], 'pieces.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('villa', 'build', 'out'):
        parser.add_argument('--' + key, type=path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--cache', type=path, help='directory containing original/ and ct.zarr/')
    source.add_argument('--fetch', action='store_true', help='download the 25 MB public example')
    parser.add_argument('--ordered', action='store_true')
    trial(parser.parse_args())
