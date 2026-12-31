"""Small executable examples for the two-stage search. SPDX-License-Identifier: MIT"""
from itertools import product
from math import inf, sqrt
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from selection import select, Proposal


def prefix_search(tasks, price, k, radius, batch):
    """Keep a permanently settled prefix of the greedy result."""
    candidates = list(tasks)
    examined, fixed = [], []
    by_id = {p.index: p for p in tasks}
    limit = inf
    ignored = 0
    while True:
        ready = [v for v in candidates if v.bound <= limit]
        if not ready:
            break
        for q in ready[:batch]:
            candidates.remove(q)
            value = price(q)
            if value is not None:
                assert value >= q.bound
                examined.append((value, q.depth, q.index, q.position))
        chosen, limit = select(examined, k, radius)
        assert list(chosen[:len(fixed)]) == fixed
        floor = min((p.bound for p in candidates), default=inf)
        values = {p[2]: p[0] for p in examined}
        fixed = [ix for ix in chosen if values[ix] < floor]
        if len(fixed) == k:
            break
        prev = len(candidates)
        candidates = [q for q in candidates
                      if all(abs(q.position - by_id[i].position) >= radius for i in fixed)]
        ignored += prev - len(candidates)
    return select(examined, k, radius)[0], ignored


def check_prefix():
    # Ties on price and bound, invalid tasks, late cheap arrivals and overlapping exclusions.
    # Radius zero is the intermediate cap. All tasks there are at the same depth.
    count = skips = 0
    for values, bounds, radius, batch in product(product([0, 1, 2, None], repeat=4),
                                                  product([0, 1], repeat=4), [0, 3], [1, 2, 3]):
        if any(x is not None and x < b for x, b in zip(values, bounds)):
            continue
        tasks = [Proposal(i, pos, i % 2 if radius else 0, bounds[i])
                 for i, pos in enumerate([0, 4, 2, 9])]
        expected = select([(values[t.index], t.depth, t.index, t.position)
                           for t in tasks if values[t.index] is not None], 2, radius)[0]
        for order in (tasks, tasks[::-1]):
            got, ignored = prefix_search(order, lambda t: values[t.index], 2, radius, batch)
            assert got == expected
            count += 1
            skips += ignored
    assert skips > 0
    print(count, 'integer cases matched exhaustive ranking,', skips, 'neighbors skipped')


def check_angles():
    """Check the real-arithmetic inequality on a small set of unit vectors."""
    unit = []
    for p in product([-1., 0., 1.], repeat=3):
        n = sqrt(sum(x*x for x in p))
        if n:
            unit.append(tuple(x/n for x in p))
    count = 0
    for a, b, c in product(unit, repeat=3):
        length = sqrt(sum((x+y+z)**2 for x, y, z in zip(a, b, c)))
        bound = min(1., (length / 3.) ** 3)
        for x in unit:
            value = 1.
            for y in (a, b, c):
                dot = x[0]*y[0] + x[1]*y[1] + x[2]*y[2]
                value *= min(1., max(0., dot))
            assert value <= bound + 1.e-12
            count += 1
    print(count, 'vector combinations respected the common-direction bound')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    check_prefix()
    check_angles()
