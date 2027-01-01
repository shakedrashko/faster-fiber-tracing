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

## Does ordered tracing match upstream on six other scrolls?

The [capped comparison](six_cap.json) covers eight adjacent seed tiles on each of six scrolls, with at most 32 parents per search step. The upstream build with one tracing worker, the updated search with one worker and the ordered build with four produced the same **48 compressed files, 139 pieces and 8,845 points**. We compared the SHA-256 digest of every compressed file. All summary fields matched except worker counts and timers. That includes reverse travel and stop reasons. Several runs shared a CPU quota. Use this experiment for output agreement only.

In [full search](fixed_full.json), the three builds also matched on **all 48 compressed files** at the same six sites, with 144 pieces and 9,147 points per build. We compare each build to upstream within the same search setting. Switching the cap on can change the paths.

| Scan | Seeds | Capped pieces | Capped points | Full pieces | Full points |
|:--|--:|--:|--:|--:|--:|
| PHerc0139 | 1,373 | 33 | 2,009 | 33 | 2,051 |
| PHerc0332 | 837 | 23 | 1,459 | 24 | 1,531 |
| PHerc0814 | 1,094 | 22 | 1,432 | 22 | 1,417 |
| PHerc1451 | 993 | 23 | 1,469 | 25 | 1,568 |
| PHerc1667 | 718 | 15 | 1,020 | 16 | 1,067 |
| PHercMANB | 994 | 23 | 1,456 | 24 | 1,513 |

These are the six low centers from the [earlier 12-site test](../README.md#does-the-speedup-carry-over-to-other-scrolls). They are development data. Each seed tile is now 256 voxels per side instead of 128. The travel box shrank from 768 to 512 per side and the per-direction travel limit rose from 240 to 64,000 base voxels. The box still limits the paths. We used the pinned Python launcher, eight seed workers and a limit of 40 active fibers. Run order varied across sites.

We logged data reads. The local cache initially lacked some neighboring blocks. Whenever a requested block was missing, we discarded the comparison for the whole site. We expanded the cache and reran all three builds at the affected sites. The capped record documents the last retry at PHerc0332. The full record lists attempts by site starting with the first full pass, including the earlier missing keys and an extra retry for PHerc1667. All input keys opened by the retained runs were verified.

### Inspect the paths on CT

![Six oblique CT sections, each with and without a projected fiber path](sections.png)

[Save the offline viewer](https://github.com/shakedrashko/faster-fiber-tracing/raw/refs/heads/main/next/order/explore.html) and open it in a browser to step through **all 139 pieces**. A local clone includes the same file at `next/order/explore.html`. Toggle the path to see the underlying scan. The traces on the right are shared by all three builds. These sections show where a path lies relative to nearby layers. A correct replay can still reproduce a tracking error. See the [directed checks against marked points](../controls/README.md).

The first piece per site has its middle sample nearest the site center. Each plane passes through the middle sample. The horizontal axis follows the chord between samples ten steps either side. The vertical axis follows the strongest local CT gradient variation perpendicular to that chord. The [renderer](sections.py) samples level 2 CT by trilinear interpolation and maps the first and 99th percentiles of each section to black and white. Only line segments within eight base voxels of the plane are projected. The line can end at this cutoff. The coordinates are in base voxels. [Data terms and credits](../../NOTICE.md#data-and-illustrations) apply.

### Replay one site with one build

Start with the Linux environment and paths in [Try one build](../REPLAY.md#try-one-build). For an ordered build, set `ORDERED_BUILD` to a dedicated build directory configured with `VC_BUILD_PYTHON=ON` and `VILLA` to its checkout. Use absolute paths. From this repository's root, run the following once on the clean pinned checkout. If the search patch is already present, skip its two lines. If both patches are built, go straight to the replay.

```bash
(
  set -eu
  test "$(git -C "$VILLA" rev-parse HEAD)" = 521da2e0150349d3cbff46c549b5cec9ed479a37
  git -C "$VILLA" apply --check "$PWD/next/search.patch"
  git -C "$VILLA" apply "$PWD/next/search.patch"
  git -C "$VILLA" apply --check "$PWD/next/order/ordered.patch"
  git -C "$VILLA" apply "$PWD/next/order/ordered.patch"
  cmake --build "$ORDERED_BUILD" --target vc_volume vc_fiber_trace
)
```

The first command after setting `RECORD` reports the download size. For PHerc0332, `--compact` reduces the capped input set from 451 objects (275 MB) to **115 objects (74 MB)**. The smaller set contains every object read in any of the three recorded runs, plus the Zarr metadata. It is specific to the exact capped configuration. For full search or different settings, omit `--compact` and check the inputs needed for that run. For a local scan cache, replace `--fetch` with `--cache "$SCAN"` where the directory contains `original/` and `ct.zarr/`.

```bash
RECORD=next/order/six_cap.json
python -B next/order/prepare.py --record "$RECORD" --site PHerc0332 --compact
RUN="$(mktemp -d)/trial"
python -B next/order/prepare.py --record "$RECORD" --site PHerc0332 \
  --out "$RUN" --fetch --compact --villa "$VILLA" --build "$ORDERED_BUILD" --ordered
```

You can choose any site in the table. For full search, set `RECORD=next/order/fixed_full.json`, omit `--compact` in both commands and choose a fresh output directory. That record includes the extra blocks needed at PHerc1667. The CT viewer below uses the capped record.

With the search patch alone, replace `--build "$ORDERED_BUILD" --ordered` with `--build "$PATCHED_BUILD"` on the corresponding checkout. We tried both configurations on PHerc0332 with the larger local cache and again with just the 115 compact objects. In [all four trials](compact.json), the output matched the eight upstream files and all nontiming counters for 837 seeds and 23 pieces. The [helper](prepare.py) writes `report.json` and exits with status 2 on a comparison mismatch. The stored hashes describe the measured builds. Library or platform differences may affect byte equality.

To inspect your matched capped run, use NumPy, SciPy, Pillow, numcodecs and msgpack. Open the resulting HTML locally.

```bash
python -B next/order/sections.py --case "$RUN" --html "$RUN/review.html"
```

If you also have a separate unmodified `REFERENCE_BUILD`, compare the two local builds with the same inputs. The replay above leaves the one-worker configuration at `$RUN/trace.json`. To prepare only those inputs and the configuration, omit `--villa`, `--build` and `--ordered` from the preparation command.

```bash
python -B next/order/compare.py \
  --villa "$VILLA" --baseline "$REFERENCE_BUILD" --ordered "$ORDERED_BUILD" \
  --config "$RUN/trace.json" --out "$RUN/compare" --workers 4
```

To regenerate the six-site figure, use `sections.py` with `--pages` pointing to the recorded upstream job folders with tile files directly inside each, `--inputs` to the parent of the six scan caches, and `--regular` and `--bold` to TrueType fonts. Supply `--output` for a new PNG or `--html` for a new viewer.

## How it works

Each active seed has a forward and a backward direction. Between collision checks a direction needs only its own cursor, fixed input fields and the seed's original settings. A helper can advance that cursor and prepare a reverse check. There is at most one pending advance per direction.

One worker follows the usual queue order for admitting seeds, sampling CT, checking ownership and committing completed paths. At each advance it consumes the prepared result, even if a later result was ready earlier. While waiting it can do pending work itself. Reverse distances are added in that same order to preserve the floating-point sum. The cost of waiting can grow when there are few independent directions.

The flag is off by default. The affected upstream [stream source](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/volume-cartographer/core/src/fiber_tracer/FiberStreamVolume.cpp) also has the same Git blob at [9ee16ebe](https://github.com/ScrollPrize/villa/blob/9ee16ebed686ee367225fb700c64758f603a9459/volume-cartographer/core/src/fiber_tracer/FiberStreamVolume.cpp). An [eight-tile check](policy8.json) also covers the extension installed with the flag absent. These observations cover fresh CPU runs on the recorded inputs and builds. We have not established equivalence across restarts, machines, worker counts beyond those tested or other input sources. The per-tier timers refer to the policy queue. Use process CPU time for the cost including helpers.

## Test it on a local example

This alternative starts with the 25 MB [two-build example](../REPLAY.md#check-a-known-output-first). Keep the prepared `DEMO`, reference and search builds. Use the [ordered build above](#replay-one-site-with-one-build), applying each patch only once. In the same shell, run the following from this repository's root with a fresh output path.

```bash
(
  set -eu
  python -B next/order/compare.py \
    --villa "$VILLA" --baseline "$REFERENCE_BUILD" --ordered "$ORDERED_BUILD" \
    --config "$DEMO/trace.json" --out "$DEMO/ordered-runs" --workers 4 2 4
)
```

The [recorded example](example.json) matched the expected tile in all four commands. We also checked that the script rejected the search-only library passed in the ordered slot. This is a sanity check for a missing option name in the binary. The upstream launcher can echo a setting it did not implement. Verify the build you actually load.

For your own comparison, use a trusted local config with explicit seed keys, travel box, absolute input paths and nonempty output. Specify `stream.active_fibers` and `stream.seed_workers` explicitly. Use a fresh output directory. The script sets one tracing worker for the baseline, then turns on `stream.ordered_workers` and varies `stream.workers` on the ordered build. To isolate the scheduling change alone, use `$PATCHED_BUILD` as the baseline. The script records a local `report.json` and exits with status 2 on changed page digests or nontiming counters. Local config files include data paths.

For the Paris 4 case use the [large-region inputs](../REPLAY.md#reuse-the-experiment-fixtures), including the extra keys in the record. In the offline [checker](../check.py), U denotes upstream, E the search update, O the ordered option and N the ordering build with that option absent. The number gives the tracing worker count.
