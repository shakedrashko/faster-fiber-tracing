# Faster tracing with the existing 32-parent cap

The [updated C++ patch](search.patch) cut mean command time from **10m 40s to 2m 30s** on 64 adjacent tiles of PHercParis4. Both builds used the same capped search, the same 78,680 candidate seeds and four tracing workers. The speedups in the two timing pairs were **5.06x and 3.43x**. This is a measurement on a 4.92 mm cube with local input data.

[Try it on 25 MB](REPLAY.md) · [How the search works](METHOD.md) · [Check the numbers](check.py) · [Compare your own traces](REPLAY.md#compare-your-own-runs)

**Need the exact one-worker output?** An [optional scheduling change](order/README.md) reproduced every one of the 64 upstream tile files with two and four tracing workers. With the cap, the one-worker upstream command took 33m 33s. The updated search took 13m 19s with one worker. Ordered runs with four workers averaged 5m 21s. The faster 2m 30s result above uses ordinary parallel scheduling and can produce different paths on repeats.

[Inspect 139 pieces on six scans](order/README.md#inspect-the-paths-on-ct) · [Test one build against a saved upstream run](order/README.md#replay-one-site-with-one-build)

The fast search tries many directions from each point but only extends the best 32 first steps. The update identifies which first steps can still qualify before paying for a full direction and sheet-normal estimate. It also recognizes when nearby candidates cannot displace earlier winners. Both shortcuts keep ties in play.

This is a follow-up to the [original December patch](../reproduction/capped/with-tests.patch). Use **one** patch on [unmodified villa at 521da2e0](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37). The updated patch includes the earlier changes. In the records below, U is unmodified upstream, D is the initial December patch and E is the update.

![Two upstream runs and the updated search in a central XZ slab of Paris 4](capped.svg)

The center and right panels show the second timing pair. Orange marks segments with at least one sample lacking a match in the left run. The display is a projection of a central slab. Matching uses 3D coordinates and the entire opposite run. [Recreate this view](REPLAY.md#recreate-the-figure).

## How much time did it save?

The [four complete commands](first_fast.json) ran in the order shown. Each used lazy lookahead, a 32-parent cap, a 24-voxel sampling window, 40 active fibers and eight seed workers. The process had a four-core CPU quota on a shared machine. Times include Python startup, local read logging and saving the compressed tiles.

| Build | Command | CPU seconds | Path length | Pieces |
|:--|--:|--:|--:|--:|
| E, updated | 155.19 s | 594.15 | 3,539.9 mm | 1,964 |
| U, upstream | 784.60 s | 3,081.44 | 3,545.2 mm | 1,973 |
| U, upstream | 496.22 s | 1,960.02 | 3,543.5 mm | 1,977 |
| E, updated | 144.59 s | 565.49 | 3,548.3 mm | 1,981 |

The ratio of the means was 4.27x, or **76.6% less elapsed time**. CPU time per millimeter fell from 0.711 to 0.164 seconds. The two upstream timings differed substantially. Use both pairs to judge the range. This experiment measures the tracing command on a reused region. It gives no whole-scroll estimate.

## Did it select the same fibers?

**At the same search state.** Two instrumented runs compared the shortcut with the upstream scorer on the same dense field. All **6,917,530 selected continuations** matched in identity and order in the batches using the shortcut. At a stop we checked the failure reason. The full search has no intermediate cap.

| Replay on 64 tiles | First-step selections under the cap | Final continuations | Stop decisions |
|:--|--:|--:|--:|
| [Full](audit_full.json) | Not applicable | 3,471,356 | 24,348 |
| [Capped](audit_fast.json) | 14,674,119 | 3,446,174 | 51,511 |

These counts include many dependent steps within the same paths. The replay checks choices at a given state. Separate runs can reach different states.

**In separate four-worker runs.** The order in which workers claim seeds and publish paths can vary. To measure that effect, compare each build with itself as well as with the other build. Values below are the fraction of path length lacking an aligned match within the stated distance. Smaller gaps mean closer agreement.

| Comparison | 1 voxel | 4 voxels | 8 voxels |
|:--|--:|--:|--:|
| Upstream repeat | 12.720% | 0.594% | 0.469% |
| Updated repeat | 16.256% | 0.775% | 0.619% |
| Between builds, four pairings pooled | 14.346% | 0.669% | 0.544% |

At all three tolerances the between-build gap fell between the two repeat gaps. Individual compressed pages can differ. The pinned wgraph importer read all 7,895 pieces and 751,664 points, with matching coordinates and attributes. We replaced the local CT locator with the public scan URL in a temporary metadata copy so the importer could identify the scan.

**At annotated starts.** In a [separate directed test](controls/README.md), E reproduced the upstream traces and step records at 32 starts in each search. Both settings reached the same 21 of 32 marked targets within 16 base voxels. This test checks replication and also exposes existing misses. It does not measure legibility.

## Does the speedup carry over to other scrolls?

We [ran upstream and the update directly](control.json) at 12 sites on six other scrolls. Each site ran in both orders with one tracing worker. All eight compressed tiles per site matched byte for byte in every comparison. The recorded counts and decoded trace summaries matched too. These were short runs on sites used during development.

| Search | Upstream | Updated | Time saved | Faster in individual pairs |
|:--|--:|--:|--:|--:|
| Full | 556.97 s | 62.67 s | 88.7% | 23 of 24 |
| Capped | 70.99 s | 29.34 s | 58.7% | 24 of 24 |

Times sum the mean native tracing time at each site. E was faster on average at every site in both settings. The only slower pair was on the empty site. On the 11 nonempty sites, full-search speedups ranged from 6.81x to 10.86x and capped speedups from 1.93x to 3.05x.

To check whether one scroll drove the savings, we removed both sites from each scroll in turn and recomputed the totals for the other five. Savings ranged from 88.2% to 89.2% in full search and 56.9% to 59.4% in capped search. These ranges describe the six exclusions. They do not estimate uncertainty on unseen scrolls.

![Mean timing and shared path geometry at each of 12 sites](sites.svg)

Each thumbnail depicts one set of byte-identical tiles. The two columns test different searches. [Recreate these views](REPLAY.md#recreate-the-figure).

## What does this add to the first patch?

On the same 64 tiles of Paris 4, [full search](second_full.json) took **7m 09s with D and 5m 47s with E** on average, saving an additional 19.1%. Each used four tracing workers. The individual command times were 311.31 s (E), 415.84 s (D), 442.84 s (D) and 383.51 s (E). CPU seconds per millimeter fell from 0.477 to 0.385. The gap at four voxels was 0.587% between builds, 0.567% for D alone and 0.653% for E alone. The importer read all 8,055 pieces and 758,579 points.

On the capped search, we also [ran D and E side by side](swap_cap.json) on the same region. This gives both commands a chance to experience the same host load. Each process had two logical CPUs, four tracing workers and a 512 MiB cache. We swapped CPU assignments for the second pair. E finished first both times, taking 572.79 s against 895.06 s and 543.07 s against 812.12 s. The mean reduction was 34.6% in command time and 35.3% in CPU time per millimeter. These are different resource limits from the four-core tests above.

The gap at four voxels was 0.755% between builds, 0.797% for D alone and 0.694% for E alone. All 7,836 pieces and 750,470 points passed the import check.

In a separate experiment at those 12 sites we timed both D and E with one tracing worker. Each row sums the two-run mean for each site. Every run matched the corresponding upstream pages and nontiming counters. One site had no retained paths.

| Search | D | E | Time saved | Sites faster with E |
|:--|--:|--:|--:|--:|
| Full | 52.31 s | 40.25 s | 23.1% | 9 of 12 |
| Capped | 27.88 s | 18.96 s | 32.0% | 12 of 12 |

These are native tracing times. Each site ran the builds in both directions. The [screen](screen.json) included a [third variant](test-after.patch) that physically loaded smaller windows. It took 36.39 s for full search and 19.17 s for capped search. We kept the original loading policy in E to isolate the search changes. The window experiment is separate. Its small-site result does not establish that it will save time on larger regions. A [read audit](reads.json) checked 963 requested keys across the small runs, and a [small replay](replay-small.json) checked both searches on three sites.

## What informed the update?

[Atventigo's cell selection](https://github.com/Atventigo/herculaneum-fiber-speedup) for spiral fitting suggested eliminating redundant candidates early. Choosing one point per fixed cell would be unsafe here. An exclusion ball can straddle several cells, so the patch waits for a winner that no unscored point can displace. [Spatial bounds](https://github.com/ScrollPrize/villa/pull/2868) and [skipping redundant voxel samples](https://github.com/ScrollPrize/villa/pull/3183) were useful related examples. Experiments with [grouping nearby reads](https://github.com/ScrollPrize/villa/pull/3246) gave too little benefit here to include. The implementation builds directly on the pinned villa source. None of these other projects' timings are counted in the results.

[TAUIL-Abd-Elilah's fiber evaluation](https://github.com/TAUIL-Abd-Elilah/fibre-fit) motivates testing against marked points as well as measuring speed. The [site comparisons in Cinderleaf](https://github.com/jwendyr/cinderleaf-progress) prompted the additional check for sensitivity to individual scrolls. The directed control set here predates the update. It tests a different stage from spiral fitting. [Quaverflow's thinning comparison](https://github.com/Quaverflow/vesuvius-cpu-thinning) and Atventigo's visual examples also helped shape the [offline viewer for the original comparison](../viewer/README.md).

[AfterVesuvius](https://github.com/maestrosatyam/AfterVesuvius) highlights how much data a replay can take. The [compact option](order/README.md#replay-one-site-with-one-build) uses our own read logs to select only the data blocks opened in the three capped runs, plus metadata. At PHerc0332 that reduced the input from 275 MB to 74 MB with the same output.

## Verify offline

Use Python 3.11 or newer in the repository root.

```bash
python -B next/bounds.py
python -B next/check.py
```

The [native suites](tests.json) passed 17 prediction-channel and 51 tracing cases on each build. The offline checker verifies the archived records. The [replay instructions](REPLAY.md) explain how to run fresh builds, including a diagnostic check of the pruning decisions.

Shaked Rashkovits used OpenAI Codex extensively for design, implementation, experiments, analysis and writing. See the [source, data and licensing notices](../NOTICE.md).
