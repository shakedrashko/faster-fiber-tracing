# Parallel tracing that reproduces a one-worker run

When an extra seed finds a fiber that another worker has already claimed, it may stop early. That makes the final paths sensitive to the order of collision checks. To reproduce a reference run, we keep those checks in the order used by a single worker and parallelize the work that can be done before the checks.

In the [64-tile capped test](policy64.json), **all 64 compressed tile files matched upstream byte for byte** across five runs. Each contained 2,009 pieces with 188,647 points in total. The [search patch](../search.patch) brought command time down from 33m 33s to 13m 19s with one tracing worker. Using the [additional ordering patch](ordered.patch) with four tracing workers brought it down to 5m 21s on average.

| In execution order | Tracing workers | Command seconds | Process CPU seconds |
|:--|--:|--:|--:|
| Upstream | 1 | 2,012.66 | 2,190.66 |
| Updated search | 1 | 798.74 | 876.02 |
| Updated search, ordered | 4 | 289.59 | 840.84 |
| Updated search, ordered | 2 | 382.65 | 755.14 |
| Updated search, ordered | 4 | 352.67 | 1,016.24 |

All five runs used the same 78,680 candidate seeds, eight seed workers, a limit of 40 active fibers and a four-core CPU quota. All opened the same 1,331 logged data keys. Every summary field except the worker count and timers matched. The pinned wgraph reader imported all five outputs and validated every point and attribute. The flag changes the run identity and hence the imported IDs. Compare the tile files themselves when testing equality.

**Tradeoff.** Reproducing a single worker's decisions costs some throughput. In a [separate test with ordinary scheduling](../first_fast.json), four workers on the updated search averaged 2m 30s and produced slightly different paths between runs. Parallel ordered runs also use extra processor time in some cases. Only the first two rows above isolate the search change at one worker. The other rows change the worker count. These timings are on a shared host, with one observation per setting except the ordered four-worker repeat.

## Can I reproduce full search too?

In a [separate full-search run](policyfull.json) on the same region, we used the updated search with one tracing worker as the baseline to isolate the scheduling change. A single worker took 45m 34s. The two ordered four-worker runs averaged **17m 14s**. The 64 compressed pages were identical across all four runs, with 2,032 pieces and 189,968 points apiece. All passed the import check.

| Updated full search, in execution order | Command seconds | Process CPU seconds |
|:--|--:|--:|
| One tracing worker | 2,734.00 | 3,061.66 |
| Four, ordered | 1,029.91 | 3,060.73 |
| Two, ordered | 1,686.90 | 3,372.35 |
| Four, ordered | 1,038.63 | 3,019.61 |

This compares policies with the same updated search on a shared host. The one-worker run here used E. Only the capped table above includes a one-worker unmodified upstream run on all 64 tiles.

## How it works

Each active seed has a forward and a backward direction. Between collision checks a direction needs only its own cursor, fixed input fields and the seed's original settings. A helper can advance that cursor and prepare a reverse check. There is at most one pending advance per direction.

One worker follows the usual queue order for admitting seeds, sampling CT, checking ownership and committing completed paths. At each advance it consumes the prepared result, even if a later result was ready earlier. While waiting it can do pending work itself. Reverse distances are added in that same order to preserve the floating-point sum. The cost of waiting can grow when there are few independent directions.

The flag is off by default. The affected upstream [stream source](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/volume-cartographer/core/src/fiber_tracer/FiberStreamVolume.cpp) also has the same Git blob at [9ee16ebe](https://github.com/ScrollPrize/villa/blob/9ee16ebed686ee367225fb700c64758f603a9459/volume-cartographer/core/src/fiber_tracer/FiberStreamVolume.cpp). An [eight-tile check](policy8.json) also covers the extension installed with the flag absent. These observations cover fresh CPU runs on the recorded inputs and builds. We have not established equivalence across restarts, machines, worker counts beyond those tested or other input sources. The per-tier timers refer to the policy queue. Use process CPU time for the cost including helpers.

## Test it on a local example

First follow the [updated example](../REPLAY.md#check-a-known-output-first) with a dedicated checkout, leaving the search patch applied. Keep the reference and search builds. Use a separate configured Linux build directory `ORDERED_BUILD` for this addition. From this repository's root run the following commands in the same shell.

```bash
(
  set -eu
  git -C "$VILLA" apply --check "$PWD/next/order/ordered.patch"
  git -C "$VILLA" apply "$PWD/next/order/ordered.patch"
  cmake --build "$ORDERED_BUILD" --target vc_volume vc_fiber_trace
  python -B next/order/compare.py \
    --villa "$VILLA" --baseline "$REFERENCE_BUILD" --ordered "$ORDERED_BUILD" \
    --config "$DEMO/trace.json" --out "$DEMO/ordered-runs" --workers 4 2 4
)
```

The [recorded example](example.json) matched the expected tile in all four commands. We also checked that the script rejected the search-only library passed in the ordered slot. This is a sanity check for a missing option name in the binary. The upstream launcher can echo a setting it did not implement. Verify the build you actually load.

For your own comparison, use a trusted local config with explicit seed keys, travel box, absolute input paths and nonempty output. Specify `stream.active_fibers` and `stream.seed_workers` explicitly. Use a fresh output directory. The script sets one tracing worker for the baseline, then turns on `stream.ordered_workers` and varies `stream.workers` on the ordered build. To isolate the scheduling change alone, use `$PATCHED_BUILD` as the baseline. The script records a local `report.json` and exits with status 2 on changed page digests or nontiming counters. Local config files include data paths.

For the Paris 4 case use the [large-region inputs](../REPLAY.md#reuse-the-experiment-fixtures), including the extra keys in the record. In the offline [checker](../check.py), U denotes upstream, E the search update, O the ordered option and N the ordering build with that option absent. The number gives the tracing worker count.
