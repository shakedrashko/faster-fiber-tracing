# Which continuations can the tracer skip?

The tracer extends a fiber by trying many directions from a seed. In a two-step search it looks one step further from each proposed endpoint before picking a continuation. Each of those second steps can require expensive interpolation of the fiber direction and the sheet normal. Our [first tracing patch](../METHOD.md) uses a cheap cost estimate to skip some of those second steps.

The existing fast configuration limits the second step to the 32 best first-step endpoints. **Can we find those 32 without fully scoring every first step?** The key is that the tracer makes two different choices. It ranks first-step endpoints purely by cost and original order. When it picks the final continuations, it also rejects points that are too close together.

## The intermediate ranking

Each first-step endpoint is a possible parent of second-step candidates. Lower loss is better. In the capped search without a target plane, even two nearly coincident parents can both qualify. Suppose there are already 32 fully scored valid endpoints and the worst costs 0.6. A lower bound of 0.7 rules a new candidate out. A bound of 0.6 leaves it in play because an earlier index might win the tie.

Adding more valid parents can only lower that threshold or leave it unchanged. The patch scores a batch with the smallest available lower bounds, updates the threshold and repeats while any parent can still qualify. It puts the fully scored survivors back into their original slots. This preserves the ordering among retained states and keeps the best intermediate state available if the next generation fails. This shortcut requires a positive parent cap of at most 256, more than twice that many tasks, a single tracing thread per search, compatible dense prediction and sheet-normal fields, and the remaining scoring guards in [search.patch](search.patch). An uncapped search takes the ordinary intermediate path.

## Why the last step needs a different rule

In the last generation the tracer wants several distinct continuations. It greedily rejects a point if it is too close to an earlier winner. A new, better point can displace two winners at once, raising the cost of the last winner. The [five-point example](../METHOD.md) shows why deleting everything above a temporary cutoff can lose a necessary point.

Instead, find the cheapest lower bound among **all** unscored children and unopened parent groups. Any selected point strictly below that bound already has all its possible predecessors in the scored list. Greedy rejection only looks backward. Those early winners are fixed, so a future child strictly inside one of their exclusion balls can be discarded before interpolation. Other candidates remain available if the threshold rises. Exact ties still use the native ordering.

A child's loss is its parent's loss plus a nonnegative cost. The parent's loss therefore bounds the whole group before we construct its children. If the next parent in cost order is strictly more expensive than the last selected continuation, its children can wait. We stop only after checking that every pending bound also exceeds the cutoff. Until the selection fills up, the cutoff is infinite and no group can be skipped on cost.

For full search, deferring construction has a subtle consequence. The ordinary code determines which block of data to load from the extent of **all** proposed children. We use a padded box enclosing every possible endpoint and defer construction only when the existing sampling window already covers it. Otherwise the ordinary window-selection logic runs.

## A tighter bound from a common direction

Let $a$, $b$ and $c$ be the unit directions of the previous step, current fiber estimate and proposed step. The unknown direction $x$ at the new point influences three factors in the modulated presence. Each factor is a dot product with $x$, clipped to $[0,1]$. Bounding them separately by one loses information whenever the three known directions disagree.

If any factor is zero, the product is zero. Otherwise the arithmetic-geometric mean inequality and Cauchy-Schwarz give, for a unit $x$,

$$
(a \cdot x)(b \cdot x)(c \cdot x)
\le \left(\frac{(a+b+c)\cdot x}{3}\right)^3
\le \left(\frac{\lVert a+b+c\rVert}{3}\right)^3.
$$

Clipping positive factors from above can only reduce their product. Use the smaller of this bound and one. Combine it with the known factors and the cheap presence and width samples to get an upper bound $U$ on modulated presence. The turning penalties are nonnegative, so a child of a parent with loss $L$ costs at least $L + (1-U)$.

The native implementation pads the common-direction factor by 0.0002 and the final upper bound by 32 float epsilons, capped at one. The inequality above concerns real arithmetic. The margins and native checks give empirical protection against rounding on the tested builds. Different compiler settings and floating-point behavior deserve a new check.

## What if every child fails?

Failure can mean a width rejection, a presence rejection or no valid prediction. These have different effects on the trace. When no valid child survives, the cutoff stays infinite and there are no fixed winners. Every group is opened. Individual candidates may still have failed a cheap width or presence test. A full sample can then confirm a rejection. Presence takes priority. A width-only witness is used when all width-eligible candidates were evaluated and none signalled a presence rejection. Uncertain cases fall back to ordinary scoring.

Run `python -B next/bounds.py` from the repository root to compare the prefix rule with exhaustive selection in 28,812 small cases and check the inequality on 456,976 combinations of unit vectors. These tests isolate the two arguments. The separate native replay uses the actual tracer, real inputs and floating-point operations.

[Code, measurements and limitations](README.md) · [Data, source and license credits](../NOTICE.md)
