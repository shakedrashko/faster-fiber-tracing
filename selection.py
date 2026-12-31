"""Executable explanation of the stopping rule. Independent of the C++ tracer.

This small model assumes a valid lower bound on each final loss. Each proposal
has a fixed position on a line, depth and unique original index. A score of
None means that the candidate is invalid. See METHOD.md for the CT application.
SPDX-License-Identifier: MIT
"""
from dataclasses import dataclass
from itertools import product
from math import inf


@dataclass(frozen=True)
class Proposal:
    index: int
    position: int
    depth: int
    bound: int


def select(evaluated, capacity, spacing):
    """Process valid proposals in loss, depth, original index order."""
    chosen = []
    for loss, depth, index, position in sorted(evaluated):
        if all(abs(position - item[3]) >= spacing for item in chosen):
            chosen.append((loss, depth, index, position))
            if len(chosen) == capacity:
                break
    return tuple(item[2] for item in chosen), chosen[-1][0] if len(chosen) == capacity else inf


def bounded(proposals, score, capacity, spacing, batch_size):
    """Score promising proposals, keeping all remaining bounds until termination."""
    assert capacity > 0 and batch_size > 0 and spacing >= 0
    pending = sorted(proposals, key=lambda p: (p.bound, p.index))
    evaluated = []
    winners, limit = (), inf
    cursor = 0
    while cursor < len(pending) and pending[cursor].bound <= limit:
        for _ in range(batch_size):
            if cursor == len(pending) or pending[cursor].bound > limit:
                break
            proposal = pending[cursor]
            cursor += 1
            value = score(proposal)
            if value is not None:
                assert value >= proposal.bound
                evaluated.append((value, proposal.depth, proposal.index, proposal.position))
        winners, limit = select(evaluated, capacity, spacing)
    return winners


def check():
    # After the first two scores, positions 0 and 4 fill the selection.
    # Position 2 displaces both. Position 10 is now needed despite its cost.
    proposals = [Proposal(i, x, 0, b) for i, (x, b) in
                 enumerate([(0, 0), (4, 0), (2, 1), (10, 5), (20, 9)])]
    calls = []

    def sample(p):
        calls.append(p.index)
        return [2, 3, 1, 5, 9][p.index]

    assert bounded(proposals, sample, 2, 3, 1) == (2, 3)
    assert calls == [0, 1, 2, 3]
    print("Deferred winner recovered. Four of five proposals scored.")

    # Every combination of these bound/score pairs at four fixed positions.
    # Neighbors can tie on cost but differ in depth. The last two share an endpoint.
    options = [(0, 0), (0, 1), (1, 1), (1, 2), (2, 2), (0, None)]
    tested = 0
    for choices in product(options, repeat=4):
        proposals = [Proposal(i, x, depth, choices[i][0]) for i, (x, depth)
                     in enumerate([(0, 2), (2, 1), (4, 1), (4, 1)])]
        truth = [(choices[p.index][1], p.depth, p.index, p.position)
                 for p in proposals if choices[p.index][1] is not None]
        for width, distance in product([1, 2, 3], [0, 2, 3]):
            expected, _ = select(truth, width, distance)
            for size in [1, 2, 4]:
                actual = bounded(reversed(proposals), lambda p: choices[p.index][1],
                                 width, distance, size)
                assert expected == actual
                tested += 1
    print(f"{tested:,} small cases agreed with scoring every proposal.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    check()
