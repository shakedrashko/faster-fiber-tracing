"""Run the separate validation build on a local configuration and check its replay counters."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'reproduction' / 'region'))
import compare_builds as cli

FIELDS = 'parents final deferred terminal possible kept winners chosen_parents'.split()


def counters(log):
    rows = [line for line in log.splitlines() if line.startswith('Complete replay:')]
    cli.check(len(rows) == 1 and re.fullmatch(r'Complete replay:(?: \d+){8}', rows[0]),
              'missing replay summary, check the build and the search mode')
    counts = dict(zip(FIELDS, map(int, rows[0].split()[2:]), strict=True))
    cli.check(counts['final'] > 0 and counts['winners'] > 0, 'no final decisions exercised')
    cli.check(counts['kept'] >= counts['chosen_parents'] + counts['winners'], 'retained count')
    cli.check(counts['possible'] >= counts['kept'], 'input count')
    return counts


def main(args):
    script = args.villa / 'volume-cartographer/scripts/run_fiber_stream_volume.py'
    cli.check(script.is_file(), 'missing launcher')
    modules = cli.libraries(args.build)
    data = args.config.read_bytes()
    cfg = json.loads(data)
    names = cli.bounded(cfg)
    args.out.mkdir()
    frozen = args.out / 'config.json'
    frozen.write_bytes(data)
    env = dict(os.environ, VC_BUILD_DIR=str(args.build))
    start = time.monotonic()
    log = args.out / 'stderr.txt'
    with log.open('xb') as err:
        subprocess.run([sys.executable, '-B', script, frozen, args.out / 'out'],
                       cwd=args.out, env=env, stderr=err, check=True)
    observed = cli.observe(args.out, names, cfg, time.monotonic() - start)
    cli.check(cli.libraries(args.build) == modules, 'build changed')
    checked = counters(log.read_text(encoding='utf-8', errors='replace'))
    if args.expect_parents:
        cli.check(checked['chosen_parents'] > 0, 'no capped parent decisions exercised')
    with (args.out / 'audit.json').open('x', encoding='utf-8') as f:
        json.dump(dict(modules=modules, replay=checked, observation=observed), f,
                  indent=1, allow_nan=False)
        f.write('\n')
    print('Checked decisions', checked)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('villa', 'build', 'config', 'out'):
        parser.add_argument('--' + key, type=lambda p: Path(p).expanduser().resolve(), required=True)
    parser.add_argument('--expect-parents', action='store_true',
                        help='require the intermediate ranking to have fired')
    main(parser.parse_args())
