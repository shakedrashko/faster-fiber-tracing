# Try the updated search

For a quick check, you only need **one build**. For a speed comparison, keep a second unmodified build. The [updated patch](search.patch) contains the entire search change and the regression test.

## Try one build

Use a fresh [villa checkout](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37) in a Linux development environment with the [upstream launcher's dependencies](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/volume-cartographer/scripts/run_fiber_stream_volume.py). Set `VILLA` to that dedicated checkout and `PATCHED_BUILD` to a build directory configured from it with `VC_BUILD_PYTHON=ON`. Use absolute paths. The commands below modify the checkout and build the two required Python extensions.

Run `python -B example.py` in this repository first to see the expected output, download size and [data terms](https://scrollprize.org/data#licenses). The example uses 35 public objects totaling 25,077,832 bytes. To work offline replace `--fetch` with `--cache /path/to/data`, where that folder contains `original/` and `ct.zarr/`.

```bash
(
  set -eu
  test "$(git -C "$VILLA" rev-parse HEAD)" = 521da2e0150349d3cbff46c549b5cec9ed479a37
  test -z "$(git -C "$VILLA" status --porcelain --untracked-files=no)"
  git -C "$VILLA" apply --check "$PWD/next/search.patch"
  git -C "$VILLA" apply "$PWD/next/search.patch"
  cmake --build "$PATCHED_BUILD" --target vc_volume vc_fiber_trace
  python -B next/single.py --villa "$VILLA" --build "$PATCHED_BUILD" \
    --out "$(mktemp -d)/example" --fetch
)
```

Expected output is one matching compressed tile, 34 candidate seeds, 14 traced pairs and eight pieces. The [helper](single.py) checks source digests, invokes the pinned CLI and writes a local report. With the [additional ordering patch](order/README.md) already applied and rebuilt, pass `--ordered` to run this example with four workers.

We [tested both options](single.json) using the cached inputs and existing isolated Linux builds. We also tried unpatched sources and the wrong library for ordered mode. Both attempts stopped before tracing. Source checks cannot prove which sources produced a local binary. Use a fresh build. A match on this tiny input tests installation and output compatibility. For timing, use the larger workload below.

## Check a known output first

For a **two-build** comparison, start from a fresh checkout and two separate configured build directories. Follow [the 25 MB example](../get-started.md). Use the same command sequence with one substitution in the build section.

```bash
PATCH="$PWD/next/search.patch"
```

Keep the unmodified reference extension. In a fresh trial, the pinned launcher produced the [expected compressed page](../example.json) in all four commands. See the [run records](demo_e.json). A successful small example checks the build and input handling. Use a larger workload for timing.

## Compare your own runs

From this repository's root, choose a fresh folder for `RUNS`. The resolved local config should specify the seed tiles, travel box, prediction manifest and CT source with absolute local paths. Use compatible builds, data you trust and a nonempty region with the published minimum piece length of 48 points.

```bash
python -B reproduction/region/compare_builds.py \
  --villa "$VILLA" --reference "$REFERENCE_BUILD" --patched "$PATCHED_BUILD" \
  --config "$CONFIG" --out "$RUNS"
python -B next/paths.py "$RUNS" --out "$RUNS/paths.json" --half
```

The second command requires NumPy, SciPy, numcodecs and msgpack. It checks the four sets of compressed pages against the first command's report. It measures unmatched path length and center-plane crossings for repeats of each build and all four comparisons between builds. The [geometric procedure](../reproduction/region/REPLAY.md) accepts parallel or antiparallel segments with absolute direction cosine at least 0.8. Each step of the distance integration is at most one voxel long. The optional half-voxel pass checks sampling sensitivity.

For byte equality, choose one tracing worker, one seeding worker, identical capacity and configuration and pass `--require-equal` to the first command. With several workers, seed order can change, so compare the cross-build gap with both repeat gaps.

## Recreate the figure

With the recorded, SHA-checked pages available locally under `job-00` through `job-03`, run the following command. The page files should be directly inside each job folder. This script verifies the file hashes against the measured runs. Use `paths.py` for a new experiment.

```bash
python -B next/figure.py --record next/first_fast.json \
  --pages "$RECORDED_PAGES" --out "$NEW_SVG"
```

The center is the midpoint of the travel box. The slab is 1,024 by 1,024 base voxels in XZ and 160 voxels deep in Y. The left image shows job 1, the fixed reference for both comparisons. The center and right images show jobs 2 and 3. A segment is orange if any of its samples lacks an aligned match within four base voxels in job 1. The marks are one-way comparisons on a crop. The tables measure length in both directions across whole runs.

To regenerate the [12-site comparison](sites.svg), use the page layout for the [original offline viewer](../viewer/README.md). Each thumbnail uses the first recorded upstream output for that search at the site. The script checks all four new page sets against those same hashes before drawing from the saved output. Its projection is the same at every site.

```bash
python -B next/sites.py --pages "$SMALL_PAGES" --out "$NEW_SITE_SVG"
```

## Audit the pruning decisions

Only in a **third** checkout already patched with `search.patch`, apply [replay-after.patch](replay-after.patch) and rebuild the native tracer. This is a slow diagnostic. The pinned upstream scoring body uses the same dense field as the optimized branch. It reconstructs deferred groups and scores the complete batch to check retained values, original task indices, selected order and the failure reason when no point survives. A mismatch aborts the run. The counters cover the cases where the shortcut returned a result. This does not independently verify how the sampler loads the window or how workers choose the next seed.

```bash
git -C "$AUDIT_VILLA" apply --check "$PWD/next/replay-after.patch"
git -C "$AUDIT_VILLA" apply "$PWD/next/replay-after.patch"
cmake --build "$AUDIT_BUILD" --target vc_volume vc_fiber_trace
python -B next/audit.py --villa "$AUDIT_VILLA" --build "$AUDIT_BUILD" \
  --config "$DEMO/trace.json" --out "$DEMO/replay" --expect-parents
```

On the [example](demo_a.json), this checked 11,630 selected parents, 2,824 final continuations and 13 terminal decisions. Use a new directory for each audit. Omit `--expect-parents` for full search. Other configurations can bypass the shortcut altogether. The wrapper reports a missing replay summary in that case.

## Reuse the experiment fixtures

The [large-region instructions](../reproduction/region/REPLAY.md) give the exact 64-tile input, including all extensions used in the original full experiment. The first capped trial used that same 6,032-object cache. An initial full trial tried to read two prediction keys outside that cache. We discarded the timing, fetched 67 nearby objects including both keys, and started the full comparison again. Each new large record also lists any additional objects under `more_blocks`, relative to the same two roots. Match every listed size and digest before comparing. Both the prediction and CT readers logged the keys they opened in the recorded tests. Treat any missing input as a failed attempt. The quick command above does not add native read logging to your build.

To replicate the published order using the quick command, pass the new build as `--reference` and the comparison build as `--patched`. This gives new, comparison, comparison, new. The quick report will then label the builds in reverse and its ratio will be inverted. For a comparison in the conventional direction, keep the example command as written. The records here always report comparison time divided by new time.

For the [concurrent comparison](swap_cap.json), use the same capped input and set `cache_bytes` to `536870912`. Start one patched process per pair of logical CPUs, one with D and one with E. Use separate empty output folders. On Linux, `taskset -c 0,1` and `taskset -c 2,3` before the respective commands reproduce the recorded assignments if these CPUs are available. Reverse the assignments in the second pair. The elapsed time for each process includes its launcher. In the record the overlapping pairs are jobs 0 and 1, then jobs 2 and 3.

For the [six-volume fixture](../reproduction/capped/REPLAY.md), keep the 937 input files, use the native driver in `main` and `mini-lazy` mode and rebuild using the appropriate patch for each comparison. The archive's original scripts pin their build identities. They verify the original results. Use [small.py](small.py) for the updated records. The supplemental [marked-point experiment](controls/README.md) uses a separate probe.

The [offline checker](check.py) reads saved values, recomputes the comparisons and runs negative controls without downloading scans. It cannot recreate missing raw data. No full-scroll timing is inferred.
