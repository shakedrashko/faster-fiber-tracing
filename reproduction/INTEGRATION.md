# Integrating the tracing change

The [extended patch](capped/with-tests.patch) changes the native search in Volume Cartographer. The public Python launcher, configuration keys, input volumes, prediction manifest and compressed output schema stay the same. The primary use case is a lab that wants to run its existing tracing configuration faster. Switching the user between exhaustive and capped search can change the fibers they get.

## Try a clean source build

The following is an integration example for an existing Linux development setup. Start from a separate clean [villa checkout at 521da2e0](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37) with a configured [Volume Cartographer build](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/volume-cartographer/README.md) using VC_BUILD_PYTHON. Use absolute paths. VILLA points to that checkout. BUILD is the build directory for this checkout containing the [vc_volume and vc_fiber_trace targets](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/volume-cartographer/python/CMakeLists.txt). PACKAGE points to the extracted archive. CONFIG is a previously tested, fully resolved local run configuration, with input locations and a fresh output directory selected by the caller. Capture a reference before applying a change. For byte comparisons, use a single tracing worker, a single seeding worker, a fixed seed tile set and the same compiler, inputs and runtime throughout.

```sh
set -eu
test "$(git -C "$VILLA" rev-parse HEAD)" = 521da2e0150349d3cbff46c549b5cec9ed479a37
test -z "$(git -C "$VILLA" status --porcelain --untracked-files=no)"
PATCH="$PACKAGE/capped/with-tests.patch"
git -C "$VILLA" apply --check "$PATCH"
export VC_BUILD_DIR="$BUILD"
RUNNER="$VILLA/volume-cartographer/scripts/run_fiber_stream_volume.py"
cmake --build "$BUILD" --target vc_volume vc_fiber_trace
python -B "$RUNNER" "$CONFIG" "$NEW_REFERENCE_OUTPUT"
git -C "$VILLA" apply "$PATCH"
cmake --build "$BUILD" --target vc_volume vc_fiber_trace
python -B "$RUNNER" "$CONFIG" "$NEW_PATCHED_OUTPUT"
diff -qr "$NEW_REFERENCE_OUTPUT/tiles" "$NEW_PATCHED_OUTPUT/tiles"
```

Use two distinct unused output paths. Compare completed pair counts, pieces and stop reasons as well as page bytes. The run metadata and timers can vary. The upstream launch script explicitly [loads the two modules from VC_BUILD_DIR](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/volume-cartographer/scripts/run_fiber_chunk_volume.py). The example's string value for cache_bytes needed a separate correction in the pinned binding. Apply the same correction to both configurations if needed. See the [example fix](sheetnormal/entrypoint/examples.patch).

Both tracing patches passed `git apply --check` on this revision. The local tests used isolated builds of the relevant native objects and Python extensions and the original launcher. The complete application build sequence above is an integration example. To recreate the measured experiments, use the [paired builds and CLI replay](capped/REPLAY.md). The smaller [base patch](sheetnormal/code/with-tests.patch) is an alternative against the same original checkout. The two patches overlap.

## How the bound works

Consider the last generation of an untargeted beam lookahead. For a fixed parent let L be its accumulated loss. Each continuation contributes one minus a modulated presence score, plus nonnegative smoothness penalties. In the supported configuration the modulated presence is a product of clamped presence, width agreement and six nonnegative alignment factors bounded by one. Three alignment factors depend on the new predicted direction. Multiplying the remaining factors gives an upper bound U. The patch includes a small arithmetic margin and caps U at one. The child's loss is therefore at least L + (1 - U) in this model. A parent with loss already too high can wait before even sampling the width. The [original scoring and selection functions](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/volume-cartographer/core/src/fiber_tracer/FiberTrace.cpp) define the comparison.

The search first evaluates a promising batch using the original scoring functions. Greedy exclusion by distance complicates pruning. A newly found winner may suppress several previously selected points and increase the cost of the last accepted point. The routine retains the deferred lower bounds and the unopened parent cursor, then tests both again after each batch. It only finishes early with a full selection when every deferred candidate is strictly more expensive than the current last winner. At that point the sorted prefix up through the last winner is complete. Greedy exclusion on that prefix gives the same winners as the full ordering. The code keeps original indices for ties. With fewer winners than requested the threshold is infinite. A completely unsuccessful generation falls back so that the original stopping logic decides the reason.

The base patch uses this logic for the final exhaustive generation. The extension also allows a preordered set of parents when the entire selected set is available in a single batch. Splitting the selection across multiple batches keeps the upstream procedure. The extension preserves the existing parent limit, even when that limit excludes a continuation that exhaustive search would have kept. The implementation checks for supported dense fields, enabled width and modulated presence, normal-aware smoothing and a single scoring thread within an expansion. Other cases can follow the ordinary path.

The mathematical argument assumes the sampled scalar channels match, the factors stay in their declared ranges and the arithmetic preserves the bounds. The tests check those assumptions on specific builds. The implementation uses a floating-point margin of 32 float epsilons on the presence bound. Compiler-specific contraction, fast-math builds and other data layouts warrant rechecking. Profiling counters for the number of computations can change. With multiple trace workers the ordering of seed admission and coverage decisions can also change. Identical choices at a fixed expansion do not imply identical whole-run output under concurrent scheduling.

## Source notices

The reproduction directory includes the upstream [NOTICE](NOTICE.txt), [attribution and license texts](sheetnormal/notices/ATTRIBUTION.md) and a record of the upstream revision. Upstream material remains subject to its own terms. The changes and evaluation tooling were developed with AI assistance.
