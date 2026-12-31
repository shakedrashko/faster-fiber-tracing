# Try the updated search

Use a fresh [villa checkout](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37) and two Linux build directories configured with the Python bindings. The [updated patch](search.patch) contains the entire search change and the regression test. Apply it once to the pinned upstream tree. It replaces the patch in the original instructions.

## Check a known output first

Follow [the 25 MB example](../get-started.md). Use the same command sequence with one substitution in the build section.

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

The [large-region instructions](../reproduction/region/REPLAY.md) give the exact 64-tile input, including all extensions used in the original full experiment. The new capped trial used that same 6,032-object cache. Each new large record also lists any additional objects under `more_blocks`, relative to the same two roots. Match every listed size and digest before comparing. Both the prediction and CT readers logged the keys they opened in the recorded tests. Treat any missing input as a failed attempt. The quick command above does not add native read logging to your build.

To replicate the published order using the quick command, pass the new build as `--reference` and the comparison build as `--patched`. This gives new, comparison, comparison, new. The quick report will then label the builds in reverse and its ratio will be inverted. For a comparison in the conventional direction, keep the example command as written. The records here always report comparison time divided by new time.

For the [six-volume fixture](../reproduction/capped/REPLAY.md), keep the 937 input files, use the native driver in `main` and `mini-lazy` mode and rebuild using the appropriate patch for each comparison. The archive's original scripts pin their build identities. They verify the original results. Use [small.py](small.py) for the updated records. The supplemental [marked-point experiment](controls/README.md) uses a separate probe.

The [offline checker](check.py) reads saved values, recomputes the comparisons and runs negative controls without downloading scans. It cannot recreate missing raw data. No full-scroll timing is inferred.
