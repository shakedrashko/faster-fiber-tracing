# CPU tracing on 64 connected tiles

[Patch with tests](capped/with-tests.patch) | [Integration](INTEGRATION.md) | [Reproduce the measurements](region/REPLAY.md) | [Initial plan](region/PLAN.md) | [Upstream notices](sheetnormal/notices/ATTRIBUTION.md)

The same patch supports the full and capped searches. The full search follows the [PHercParis4 example](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/vesuvius/docs/examples/wgraph_unwrap_pipeline/trace.json), with lazy lookahead off and a 64-voxel sampling window. Fast search uses lazy lookahead, a 32-parent cap and a 24-voxel window. Each timing pair keeps the search fixed. Changing between searches may change the chosen paths.

## Elapsed and CPU time

| Search | Upstream mean | Patched mean | Time saved | Ratio of means |
|:--|--:|--:|--:|--:|
| Full | 72m 50s | 8m 21s | 88.5% | 8.73x |
| Fast | 8m 52s | 7m 02s | 20.5% | 1.26x |

The full-search ratios in the two orders were **8.39x and 9.08x**. For the fast search they were 1.75x and 0.94x. The fast search saved 42.8% in the first pair and took 5.8% longer in the second. Its mean met the 15% target, but it missed the requirement to improve in both orders. Full search met both the timing and geometric criteria of the plan.

![First runs in the same central slab, with mean times, individual time changes and path gaps for the entire cube](region/comparison.png)

Each run processed 78,680 candidate seeds on 64 connected tiles from PHercParis4, each 512 voxels per side. The seed and travel region was a 4.9152 mm cube, 2,048 base voxels per side. It contains the smaller connected test used during development. Paths end at the region boundaries. The region is a known dense site. Its performance may differ from sparse, damaged or very long paths elsewhere.

| Search | Run | Build | Command s | Native CPU s | CPU s/mm | Peak active | Pairs | Pieces | Length mm |
|:--|--:|:--|--:|--:|--:|--:|--:|--:|--:|
| Full | 1 | Patched | 510.58 | 2,020.23 | 0.565 | 40 | 27,624 | 2,005 | 3,574.9 |
| Full | 2 | Upstream | 4,281.49 | 17,088.93 | 4.777 | 40 | 27,742 | 2,024 | 3,577.1 |
| Full | 3 | Upstream | 4,458.37 | 17,795.06 | 4.975 | 40 | 27,702 | 2,010 | 3,577.0 |
| Full | 4 | Patched | 490.96 | 1,943.34 | 0.545 | 40 | 27,612 | 1,981 | 3,568.1 |
| Fast | 1 | Patched | 330.19 | 1,305.70 | 0.369 | 40 | 27,926 | 1,979 | 3,536.4 |
| Fast | 2 | Upstream | 576.80 | 2,285.03 | 0.645 | 40 | 27,908 | 1,968 | 3,540.5 |
| Fast | 3 | Upstream | 486.25 | 1,921.44 | 0.543 | 40 | 27,866 | 1,974 | 3,541.5 |
| Fast | 4 | Patched | 514.67 | 2,033.51 | 0.575 | 40 | 27,732 | 1,974 | 3,539.1 |

The [full](region/base.json) and [fast](region/limited.json) records contain the configurations, read logs summarized by object, page hashes and run totals. The Python launcher, cached inputs, precomputed predictions, width and reverse checks, eight seed workers, four tracing workers and up to 40 active fibers were the same within each comparison. We omitted the example's string-valued cache setting for both builds. Each command includes startup, native read logging and output. Input acquisition, hash checks, analysis and import were separate.

The machine was a shared Intel Core Ultra 9 285H running Linux under WSL with a four-core quota and a 5 GiB memory limit. Commands ran consecutively in the order shown within each search. The clock was Linux monotonic time. The first full upstream run crossed a host sleep interval of about 24 minutes. The clock excluded that gap. Its native start and finish files were about 95.5 minutes apart by calendar time. Both individual pairs are shown. Native CPU time, summed across threads, fell by 88.6% on average for full search. The small number of repetitions and changing host load limit precision.

## Comparing the paths

Parallel workers can admit different seeds even on repeated upstream runs. To place changes in context, compare the two runs of each build to each other and then all four pairings across builds.

| Search | Comparison | Gap at 1 voxel | Gap at 4 voxels | Gap at 8 voxels | Unmatched crossings at 8 voxels |
|:--|:--|--:|--:|--:|--:|
| Full | Upstream repeats | 7.304% | 0.490% | 0.415% | 1.262% |
| Full | Patched repeats | 12.676% | 0.611% | 0.490% | 2.296% |
| Full | Between builds | 10.364% | 0.592% | 0.493% | 1.777% |
| Fast | Upstream repeats | 12.482% | 0.602% | 0.503% | 1.634% |
| Fast | Patched repeats | 13.132% | 0.747% | 0.619% | 1.535% |
| Fast | Between builds | 11.149% | 0.618% | 0.503% | 1.313% |

A gap is the fraction of path length without an aligned match at that distance, pooled in both directions. Four voxels are 9.6 micrometers. The absolute tangent cosine must be at least 0.8, allowing reversed traces. Crossing checks use one-to-one matching on the three central planes. These comparisons measure repeatability. True fiber locations and the effect on readable text are still unknown.

Across the eight runs, the [wgraph reader](region/reader64.py) imported and reread 15,915 pieces with 1,508,666 vertices, including repetitions. For import only, a temporary copy used the public CT locator so that the reader recognized the correct coordinate frame.

[Full geometry](region/quality-base.json) | [Fast geometry](region/quality-limited.json) | [Full import](region/import-base.json) | [Fast import](region/import-limited.json)
## Checking the search decisions

A different seed schedule could obscure a change inside the scorer. In a separate instrumented run for each search, the original routine scored the same candidate tasks and used the same data window whenever the shortcut succeeded. The audit compared the retained values, then checked identities and order after distance suppression. **All 6,876,335 selected continuations matched** in the batches tested.

| Search | Batches checked | Candidate tasks scored by the original | Retained for exact comparison | Selected in order | Ordinary batches |
|:--|--:|--:|--:|--:|--:|
| [Full](region/replay-base.json) | 438,306 | 14,324,642,478 | 231,684,396 | 3,459,630 | 27,496 |
| [Fast](region/replay-limited.json) | 434,808 | 1,119,177,972 | 199,006,783 | 3,416,705 | 26,669 |

The original scorer received 14,324,642,478 candidate tasks in the full-search batches checked. The shortcut sent 237,280,656 points to expensive direction and normal sampling, even counting shortcut attempts that fell back. That is at most 1.66% of the original point count for the checked batches. For capped search the corresponding upper bound is 18.02%. These counts describe the work inside the shortcut. They exclude earlier search steps and ordinary scoring, and are separate from the timing measurements.

Ordinary batches used the original path. These [checks](region/REPLAY-PLAN.md) cover one trajectory per configuration and are separate from timing. The counts include repeated decisions along a path. They are neither independent samples nor distinct fibers.

## Follow-up on the fast setting

One initial pair reversed direction. In a [separate test](region/OVERLAP.md) the two builds ran at the same time, each confined to two different logical CPUs, with a smaller cache of 512 MiB per command and four tracing workers each. The second pair swapped CPU assignments and starting order. The patch changed elapsed time by -27.5% and -33.3% relative to the corresponding upstream runs. The patch finished first on both CPU allocations. See [all runs](region/overlap.json). Both commands shared memory bandwidth. This measures behavior under contention, and cannot explain the earlier variation. These times are excluded from the original comparison.

## Keeping the full search or switching settings

Someone who wants a shorter run could switch to the upstream capped setting. How closely would that reproduce the paths from the original full search? We used the two full upstream runs as a common reference, then compared each alternative against both. This is an [additional analysis](region/SEARCH.md) of the same eight timed runs.

| Comparison with original full | Gap at 1 voxel | Gap at 4 voxels | Range at 4 voxels | Gap at 8 voxels | Unmatched crossings at 8 voxels |
|:--|--:|--:|--:|--:|--:|
| Upstream full repeat | 7.304% | 0.490% | One pair | 0.415% | 1.262% |
| Patched full | 10.364% | 0.592% | 0.474% to 0.722% | 0.493% | 1.777% |
| Upstream capped | 16.440% | 1.577% | 1.521% to 1.627% | 1.336% | 2.452% |
| Patched capped | 16.483% | 1.598% | 1.523% to 1.666% | 1.367% | 2.599% |

Each alternative has four pairings from two runs of each build. Each run appears in multiple pairings. All four path gaps at four voxels for the patched full search were smaller than any of the four for switching to upstream capped search. The pooled crossing mismatch was lower too, with overlap between individual pairs. The capped option changes both the sampling window and lazy lookahead. [All comparisons](region/searches.json) and [calculation](region/searches.py).

![Three projections of length without a four-voxel match to the original full search](region/disagreements.png)

The maps average unmatched path length in both directions, with a common color scale. Matching is done in 3D. The brightness in the image is for display only.

## One patch on six other scrolls

These are separate **single-worker native tests** with two known sites per scroll. For each search we used the same integrated patch against its own upstream setting. Both studies used the same binaries. Each method ran twice per site in opposite orders after separate input audits. The entries sum the two site means for each scan. Each group of three columns compares its own pair of builds.

| Scroll | Full upstream s | Full patched s | Full ratio | Capped upstream s | Capped patched s | Capped ratio |
|:--|--:|--:|--:|--:|--:|--:|
| PHerc0139 | 74.447 | 11.475 | 6.49x | 7.812 | 5.209 | 1.50x |
| PHerc0332 | 41.592 | 5.666 | 7.34x | 3.857 | 2.305 | 1.67x |
| PHerc0814 | 42.653 | 5.358 | 7.96x | 6.009 | 3.656 | 1.64x |
| PHerc1451 | 56.026 | 7.061 | 7.94x | 6.862 | 4.108 | 1.67x |
| PHerc1667 | 28.442 | 5.483 | 5.19x | 3.958 | 2.455 | 1.61x |
| PHercMANB | 15.572 | 2.205 | 7.06x | 2.656 | 1.754 | 1.51x |
| Total | 258.732 | 37.247 | 6.95x | 31.153 | 19.488 | 1.60x |

For each search the integrated patch matched all 96 upstream pages including empty pages. Switching from the upstream full search to its capped setting changed 36 of the 96 page hashes. That comparison identifies a change in output, without attributing it to either parameter individually. The full test covered 110 retained pieces and 6,558 vertices per pass. The two full-search order ratios were 7.04x and 6.85x. Native CPU time in full search fell by 84.7% overall.

[Full protocol](capped/FULL.md) | [Full results](capped/full.json) | [Capped protocol](capped/PLAN.md) | [Capped results](capped/results.json) | [Rerun](region/REPLAY.md)

## Smaller tests and earlier versions

The following studies cover other scrolls, single-worker byte comparisons and the earlier patch for full search. For new work use the [extended patch](capped/with-tests.patch) alone.

## Users of the fast public search

| Workload | Time measured | Upstream | Extended | Reduction |
|:--|:--|--:|--:|--:|
| Paris 4, eight adjacent 512-voxel seed tiles, two workers | Python command | 96.774 s | 53.945 s | 44.3% |
| Paris 4, one 512-voxel seed tile with extended travel, one worker | Python command | 92.519 s | 48.148 s | 48.0% |
| 12 smaller sites across six more scrolls, one worker | Native tracing, sum of site means | 31.153 s | 19.488 s | 37.4% |

Each comparison uses fresh upstream controls with the same inputs, compiler setup and search configuration as its candidate, with one pair in each order. The Python times include process startup, reading the local inputs, writing the result and logging native reads. The six-scroll native timings use uninstrumented runs with separate input audits. Absolute times vary across experiments on this shared workstation. Use only within-row ratios.

![Single-worker tracing in Paris 4 and timing reductions across the six other scrolls](capped/comparison.png)

**One worker.** On the long Paris 4 run all four commands completed 474 pairs and wrote the same compressed page, with 111 pieces and 19,436 vertices. The two time ratios were 1.96x and 1.89x. On the six other scrolls all 96 pages matched their upstream capped results byte for byte, including empty pages. One of twelve sites contained no retained fibers and is included. Tracing time saved by scroll ranged from 33.3% to 40.2%. The capped search itself matched 60 of the 96 exhaustive pages. A separate [test with one extension](capped/bridge.json) reproduced the archived outputs of five upstream commands per configuration, covering both capped and full search.

[Long paired commands](capped/long-time.json) | [All 72 native launches](capped/results.json) | [Capped protocol](capped/PLAN.md) | [Native test records](capped/continuous-suite.json)

**Two workers.** The connected comparison used the same 10,994 seed candidates in each run. In order, the upstream, extended, extended and upstream commands took 96.21, 54.22, 53.67 and 97.34 s. Mean CPU use fell from 187.58 to 103.17 s. Retained length averaged 456.75 mm upstream and 456.21 mm with the extension. There were 297, 298, 303 and 299 pieces respectively. Even repeated upstream commands produce different bytes under concurrent scheduling.

| Compared runs | Length with no aligned path within 4 voxels | Unmatched crossings at 8 voxels |
|:--|--:|--:|
| Upstream vs its repeat | 1.100% | 2.574% |
| Extended vs its repeat | 0.619% | 0.552% |
| Upstream vs extended, all four pairings | 0.868% | 1.564% |

The path comparison weights 3D length in both directions, allowing reversed paths and requiring absolute tangent cosine of at least 0.8. At 2.4 micrometers per base voxel, four voxels correspond to 9.6 micrometers. At one voxel the same three gaps were 18.12%, 9.27% and 14.47%. The crossing check uses one-to-one correspondences at internal tile boundaries, with five positions along each path. These are stability checks on correlated observations. They provide no ground truth about the real fibers. All 96,845 vertices from 1,197 pieces across four runs survived import and rereading using the upstream wgraph tools.

**Did skipping work change a choice?** In a separate [instrumented run](capped/paired.json), the unmodified upstream scorer re-evaluated 187,695,306 candidate tasks from the same live states and sampling windows. In all 72,849 final batches that used the bound, all 573,982 selected continuations agreed in identity and order. The check also matched every retained task and its recorded score fields. Another 3,498 ordinary batches did not use the shortcut. This checks one recorded workload with the upstream parent limit. It is separate from the timed runs and cannot guarantee equivalence for every input or build. See [the protocol](capped/PAIRED.md) and [the injected checks](capped/paired.inc).

[Protocol](capped/CONNECTED.md) | [Commands](capped/connected.json) | [Import checks](capped/roundtrip.json) | [Geometry and sensitivity](capped/box-quality.json)

## Full search with the same extended patch

To check whether the single extension also helps in full search, we used a smaller seed sample in the same Paris 4 box. In the [published full-scroll run](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/vesuvius/docs/wgraph-unwrap-pipeline.md#measured-phercparis4), fiber tracing took 81.8 hours with 112 workers. The local comparison below measures only 194 candidate seeds on a shared machine with a two-core CPU quota. It tests the scheduler with different thread settings. It cannot estimate the duration on that 112-worker machine.

| Tracing threads | Peak active fibers across runs | Upstream mean | Extended mean | Ratio |
|:--|--:|--:|--:|--:|
| 2 | 5 to 6 | 45.53 s | 7.58 s | 6.01x |
| 8 | 9 to 15 | 54.89 s | 8.08 s | 6.79x |

Each method ran twice in opposite orders and produced 17 pieces each time. The scheduled capacity of 20 or 80 was never reached. Traces varied between runs. At a tolerance of four voxels, the pooled length gap was 0.61% between implementations vs 0% within upstream at two threads, and 0.64% vs 0.03% at eight. At one voxel, gaps were larger, including 19.70% across implementations, 11.52% within upstream and 37.87% within the extension at eight threads. This sample gives no basis for claiming whole-path equivalence. The earlier connected full-search timings below use the base patch on a much larger seed set.

[Scheduling protocol](scale/PLAN.md) | [Timings](scale/trial.json) | [Geometry](scale/distances.json) | [Replay](scale/REPLAY.md)

## Users of the full search

The first connected experiment used the [base patch](sheetnormal/code/with-tests.patch) for exhaustive search and three upstream configurations. The original default averaged 1,291.51 s, uncapped lazy search averaged 819.87 s and the base patch averaged 140.25 s, a **9.21x** ratio vs default and **5.85x** vs uncapped. The upstream capped configuration averaged 127.99 s and beat the base patch. This motivated the separate paired test above with the extension and fresh capped controls. The two patches overlap. Apply just one. The full-search timings here use the base patch.

![Same slice and full-region times in the initial four-way comparison](block/connected.png)

The 64 output pages across eight launches contained 2,402 pieces and 193,462 vertices, including repeated measurements. The [import check](block/read_stage.py) changes the CT locator in an isolated copy to identify the correct public scan frame. It verifies the coordinates and selected attributes against the native pages. At four voxels the length gap between the base patch and the default was 0.751%, compared with 0.725% for the default against itself. In [single-worker full-search tests](SEVEN.md) on six other scrolls the base patch matched all 96 pages and was 4.04x as fast as uncapped search.

[Connected plan](block/PLAN.md) | [Results](block/results.json) | [Path comparisons](block/geometry.json) | [Tile boundary checks](block/crossings.json) | [Base patch tests](block/continuous-suite.json)

## Scope and verification

The earlier eight-tile test covers one 2.46 mm cube overlapping a previously examined Paris 4 site. Three preliminary input inventories were discarded because some requested objects were absent. The final [inventory](block/guard.json) contains 2,100 objects. Only the final complete runs are reported. Timings use local CT and precomputed predictions with paper normals in channels 4 and 5. All results are specific to a tracing stage on a shared CPU machine, with two timed runs per method. The small sites and connected cube are bounded. Effects on production throughput, full-scroll cost and readable text remain unmeasured.

Run the following in the extracted package with Python 3.11 or newer, using the standard library with assertions enabled.

```sh
python -B verify_bundle.py
```

The verifier checks the file inventory, run records, order, configuration, page signatures, arithmetic, import records, native test reports and selected negative controls. A fresh test requires a native build and the external data listed in the [replay instructions](block/REPLAY.md). Both patch variants passed the 17 prediction-channel and 51 trace3d tests on the patched and corresponding reference builds. The archive contains code and compact records. The input volumes, raw trace pages and native binaries remain outside it.

Pinned [villa revision](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37). See [upstream notices](NOTICE.txt) and the [integration notes](INTEGRATION.md) before reuse.
