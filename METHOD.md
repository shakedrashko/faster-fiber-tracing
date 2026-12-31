# When is it safe to stop scoring directions?

A tracer has a short list of ways to continue a fiber. Each can branch into many directions. On the last step, only a few endpoints survive. Computing every direction and sheet normal is expensive. We can often certify which endpoints win after scoring only a fraction of them.

## The trap in keeping the cheapest endpoints

The search takes candidates in order of loss, using depth and then original index to break ties. It rejects a point if it is too close to any earlier winner. Suppose we need two points at least 3 units apart.

| Position | Lower bound on loss | Actual loss |
|--:|--:|--:|
| 0 | 0 | 2 |
| 4 | 0 | 3 |
| 2 | 1 | 1 |
| 10 | 5 | 5 |
| 20 | 9 | 9 |

If we have scored positions 0 and 4, both qualify. The last winner costs 3. It is tempting to discard position 10 because it costs at least 5. But scoring position 2 changes the selection. It comes first and excludes **both** previous winners. Now we need position 10.

## A stopping rule

Keep the lower bounds of all unscored candidates. Score a promising batch and repeat the distance selection on **all** scored candidates, including any that previously lost. If the selection is short, its cutoff is infinite. Otherwise use the loss of its last winner.

Stop when no candidates remain, or when every remaining lower bound is **strictly greater** than the cutoff. At that point all entries through the last winner in the fully sorted list have been scored. Greedy distance rejection consults only earlier winners, so nothing later in the list can change that prefix. A tie at the cutoff still needs evaluation.

In the example, position 10 waits until the cutoff rises, and is then scored. Position 20 can be skipped. Run `python -B selection.py` to try this example and compare the stopping rule with complete scoring in 34,992 small cases. This [standalone model](selection.py) uses integer losses and positions on a line. The [C++ implementation](reproduction/capped/with-tests.patch) works in 3D and can defer whole groups of children.

## Getting a cheap bound from the scan

For a parent of loss `L`, the added loss is `1 - S` plus nonnegative penalties for turning. The modulated presence `S` multiplies a presence value, a width factor and six alignment factors. Three alignment factors require the expensive direction estimate. Each is between zero and one. Omitting them gives an upper bound `U` on presence. A child's total loss is therefore at least `L + (1 - U)`. The parent loss alone is a coarser bound available before sampling.

The patch applies this rule to a complete final set of parents. For capped search it respects the existing limit on which parents are eligible. The [integration notes](reproduction/INTEGRATION.md) cover fallback cases, the numerical margin and the original search code. The argument requires valid lower bounds. Checks on measured data matter because the native sampler and arithmetic use floating point. Matching a choice for the same search state also leaves room for the concurrent scheduler to start different fibers.

The explanation and standalone model are available under the [MIT license](LICENSE). See [source credits](NOTICE.md) for the native code.
