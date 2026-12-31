# Reducing the cost of tracing fibers on PHerc. Paris. 4

The comparison uses the native stream and real published CT and prediction fields. The reference and candidate start from the same inputs and seed tile. Both read the paper normal from channels 4 and 5 of the packed prediction. We confirmed the same pages with the upstream Python launcher and the native harness. An earlier exploratory harness used the wrong normal channels. Its results are excluded. The metric is time to obtain the reference output. No inference, unwrapping, letter evaluation or claim about a full scroll is included.

[Reproduction instructions](REPLAY.md) | [Per-site numbers](summary.json) | [Source notices](notices/ATTRIBUTION.md) | [File hashes](SHA256SUMS)

## Change

For the last exhaustive step of a supported search, the patch uses a lower bound on the cost of each possible continuation. First check the parent cost, then the cheaper scalar fields. A continuation that can still win receives the usual direction and normal calculation. Distance suppression can change the cutoff in either direction, so the algorithm keeps deferred bounds and revisits candidates, including ties. The original enumeration order breaks ties. Unsupported searches and failed generations can use the existing path. See [the patch and regression tests](code/with-tests.patch).

The optional [worker experiment](code/ordered-workers.patch) is separate. It preserves the order in which decisions are committed in the tested workloads. Timing it against a single worker measures an additional use of parallelism.

## Measurement

The reference uses the 41 trace settings in the [Paris 4 example](code/paris4-trace.template.txt) and the initial direction default in the binding at [villa 521da2e0](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37). One seed worker, one open tile, admission batches of 16 and a local cache are used. The workload bounds, active fiber counts and distances for each profile are in [REPLAY.md](REPLAY.md). The tests overlap within one scroll. Treat them as different workloads, with the same east seed tile in the two larger profiles.

Sum of site means, in seconds. Speedup is the ratio of these wall times. CPU measures process CPU consumed. Process elapsed includes startup and exit. Probes for missing blocks run separately. Matched pages use the full SHA-256 of the compressed bytes. The last column also requires matching geometry and work counters, including stop reasons, after excluding timing, transient queue state and worker settings. Each site counts once across repeats.

## 128 seed tiles, short paths

[Recorded trials](reports/run-small-1798629054697440837.json) | [Geometry and timings](figures/run-small-1798629054697440837.png) | [Downstream import](readback/run-small-1798629054697440837.json)

4 sites, 72 invocations including probes, 2 timed repeats per site and main build. The reference produced 35 finished pairs, 54 reverse checks, 17 pieces and 1,042 vertices across sites.

| Configuration | Timed runs per site | Wall | Speedup | CPU | Process elapsed | Same pages | Also same counters |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Upstream recipe | 2 | 66.729 | 1.00x | 77.324 | 67.028 | 4/4 | 4/4 |
| Bounded final generation | 2 | 8.327 | 8.01x | 11.535 | 8.619 | 4/4 | 4/4 |
| Bounded, two ordered workers | 2 | 6.656 | 10.03x | 11.817 | 6.922 | 4/4 | 4/4 |
| Upstream lazy, uncapped | 1 | 36.198 | 1.84x | 42.758 | 36.631 | 4/4 | 4/4 |
| Upstream lazy, cap 64 | 1 | 14.716 | 4.53x | 18.845 | 15.024 | 3/4 | 3/4 |
| Upstream lazy, cap 32 | 1 | 9.308 | 7.17x | 12.949 | 9.688 | 3/4 | 2/4 |
| Bounded, window 24 | 1 | 9.255 | 7.21x | 11.220 | 9.579 | 4/4 | 4/4 |
| Upstream lazy, cap 32, window 24 | 1 | 8.156 | 8.18x | 10.073 | 8.374 | 3/4 | 2/4 |

The single-worker candidate took 8.327 s against 36.198 s for upstream lazy search without a parent cap (4.35x).

For each site the first timed page from each build was passed through the upstream wgraph import stage using a separate run manifest. Both decoded stores were checked against their own pages, down to each coordinate and fiber attribute.

## 512 seed tiles, short paths

[Recorded trials](reports/run-short-1798629482895390186.json) | [Geometry and timings](figures/run-short-1798629482895390186.png) | [Downstream import](readback/run-short-1798629482895390186.json)

2 sites, 16 invocations including probes, 2 timed repeats per site and main build. The reference produced 1,017 finished pairs, 1,135 reverse checks, 223 pieces and 17,396 vertices across sites.

| Configuration | Timed runs per site | Wall | Speedup | CPU | Process elapsed | Same pages | Also same counters |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Upstream recipe | 2 | 976.691 | 1.00x | 1074.679 | 976.996 | 2/2 | 2/2 |
| Bounded final generation | 2 | 110.882 | 8.81x | 126.657 | 111.227 | 2/2 | 2/2 |
| Bounded, two ordered workers | 2 | 70.300 | 13.89x | 132.370 | 70.734 | 2/2 | 2/2 |

For each site the first timed page from each build was passed through the upstream wgraph import stage using a separate run manifest. Both decoded stores were checked against their own pages, down to each coordinate and fiber attribute.

## 512 seed tile, extended paths

[Recorded trials](reports/run-long-1798632912996960530.json) | [Geometry and timings](figures/run-long-1798632912996960530.png) | [Downstream import](readback/run-long-1798632912996960530.json)

1 site, 4 invocations including probes, 1 timed repeat per site and main build. The reference produced 470 finished pairs, 723 reverse checks, 110 pieces and 19,827 vertices across sites.

| Configuration | Timed runs per site | Wall | Speedup | CPU | Process elapsed | Same pages | Also same counters |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Upstream recipe | 1 | 1326.917 | 1.00x | 1492.836 | 1327.192 | 1/1 | 1/1 |
| Bounded final generation | 1 | 191.579 | 6.93x | 221.820 | 191.978 | 1/1 | 1/1 |

For each site the first timed page from each build was passed through the upstream wgraph import stage using a separate run manifest. Both decoded stores were checked against their own pages, down to each coordinate and fiber attribute.

## Launch through the public Python command

Run the same workload with the two Python extension builds via the [launcher comparison](entrypoint/compare_cli.py). Each run creates one real tile. The measured process includes startup, loading, tracing, writing and exit. The records verify the effective trace settings. The wrapper omits the string cache_bytes value in both configurations due to a [template issue](REPLAY.md#example-configuration-issue). The public command itself is unmodified.

| Workload | Tiles | Runs per tile per build | Stream, reference | Stream, patched | Stream ratio | Process, reference | Process, patched | Process ratio |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| [small](entrypoint/reports/launch-small-1798629178873946527.json) | 4 | 2 | 69.319 | 8.342 | 8.31x | 101.193 | 35.814 | 2.83x |
| [short](entrypoint/reports/launch-short-1798629488021817969.json) | 2 | 2 | 987.992 | 99.421 | 9.94x | 997.886 | 109.711 | 9.10x |
| [long](entrypoint/reports/launch-long-1798631716940178359.json) | 1 | 1 | 1282.364 | 280.371 | 4.57x | 1288.593 | 293.038 | 4.40x |

Seconds are summed after averaging repeats for each site. [The cross-check](crosscheck.py) compares every compressed page and all stable work counters to the native benchmark and runs eight negative tests. See [the time breakdown](launch-summary.json) for CPU seconds and individual tiles.

## Eight neighboring tiles and parallel execution

Each site contributes six timing runs per configuration. The reference is the first standard one-worker result at that site and open-tile limit. All eight compressed pages must match for a run to count. Stable counters include all decisions checked in the one-tile test. A different seed schedule can change the result even when the search gives the same answer for a fixed input. See the [protocol](REPETITIONS.md) and [complete data](stability.json).

| Open tiles | Implementation | Wall s | CPU s | Pages match / 24 | Also counters / 24 | Sites with repeatable pages / 4 |
|---:|---|---:|---:|---:|---:|---:|
| [1](neighbors/neighbors-1-1798632243560311398.json) | Upstream, one worker | 68.396 | 77.402 | 24 | 24 | 4 |
| [1](neighbors/neighbors-1-1798632243560311398.json) | Bounded, one worker | 11.976 | 15.310 | 24 | 24 | 4 |
| [1](neighbors/neighbors-1-1798632243560311398.json) | Upstream, two workers | 46.417 | 76.272 | 24 | 19 | 4 |
| [1](neighbors/neighbors-1-1798632243560311398.json) | Bounded, two workers | 10.299 | 16.792 | 20 | 18 | 3 |
| [1](neighbors/neighbors-1-1798632243560311398.json) | Bounded, two workers, ordered | 10.047 | 14.315 | 24 | 24 | 4 |
| [2](neighbors/neighbors-2-1798633278252203911.json) | Upstream, one worker | 60.763 | 68.762 | 24 | 24 | 4 |
| [2](neighbors/neighbors-2-1798633278252203911.json) | Bounded, one worker | 10.751 | 13.437 | 24 | 24 | 4 |
| [2](neighbors/neighbors-2-1798633278252203911.json) | Upstream, two workers | 42.436 | 74.652 | 24 | 0 | 4 |
| [2](neighbors/neighbors-2-1798633278252203911.json) | Bounded, two workers | 7.925 | 13.432 | 18 | 7 | 4 |
| [2](neighbors/neighbors-2-1798633278252203911.json) | Bounded, two workers, ordered | 9.804 | 14.033 | 24 | 24 | 4 |

Times are sums of the four site averages. Reproducibility refers to the recorded repetitions. Ordered execution is a separate patch and does not establish determinism at all worker counts. To isolate the change to direction search, use one worker.

## Existing speed options on the 512 seed tiles

The two short-travel regions were repeated with the [alternative settings](CONTROL.md) and the same executables. Reference pages and counters are from the paired standard experiment. Timings are sums of two site averages. See [measurements](controls/controls-1798633095468631595.json).

| Search | Wall s | CPU s | Page matches / 2 | Also counters / 2 |
|---|---:|---:|---:|---:|
| Bounded | 125.558 | 145.307 | 2 | 2 |
| Upstream lazy, no cap | 617.042 | 692.922 | 2 | 2 |
| Upstream lazy, cap 32 | 139.872 | 161.214 | 0 | 0 |
| Upstream lazy, cap 64 | 192.831 | 219.465 | 0 | 0 |
| Upstream lazy, cap 32, window 24 | 110.580 | 127.236 | 0 | 0 |
| Bounded, window 24 | 113.938 | 131.174 | 2 | 2 |

## What changed in the non-identical pages

In 10 of 48 patched two-worker executions without ordered scheduling, the south region had one different page. Two unlinked 62-vertex records exchanged order and IDs. After matching the records, all other fields agreed, including coordinates and attributes. That observation does not establish downstream invariance to a change of IDs. With the separate ordered patch all 48 executions reproduced every page and stable counter on this panel. These are six repeats at each of four sites for each of two open-tile settings. See [the decoded comparison](decoded.json) and [the page comparison code](decode_groups.py).

## Scope and limitations

Existing options that reduce the parent budget or window can be very fast. Some change the output. A changed page is not evidence of worse tracing quality. The purpose here is to reduce cost while keeping the original result. The consistency checks cover these inputs and builds. They do not establish mathematical equivalence under every floating-point environment or seed order.

The [published pipeline](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/vesuvius/docs/wgraph-unwrap-pipeline.md) uses many workers and a much larger dataset. Local Release builds used a Linux environment on a Windows laptop with a two-CPU quota per run. Other jobs shared the machine. Differences in host load and caching affect absolute times, especially with few repeats. The fresh build reused an existing static reader. Bootstrap, network transfer, full-scale parallel throughput and production use remain separate questions.

The reports contain hashes and counts. The original arrays and binary result pages are outside the archive. Recompute them using [the replay guide](REPLAY.md). Replaying and inspecting the recorded outputs are different levels of verification.

The implementation, experiment design and technical notes were developed with extensive AI assistance.
