# Faster tracing with the already capped option

[Protocol](PLAN.md) | [Alternative patch with tests](with-tests.patch) | [Measured runs](results.json) | [Targeted test record](continuous-suite.json)

The default comparison uses a conservative patch for exhaustive search. The alternative patch here contains overlapping changes plus support for an already capped, sorted batch. Apply only one patch to a clean checkout of the pinned revision. An incomplete prefix of a larger search stays on the original path. At a single complete batch, original global indices still decide ties. The capped comparison always uses lazy lookahead, 32 parents and a 24 voxel window on both sides. Its objective is to reproduce the user's existing capped trace.

The retained native test records cover two targets per implementation. The prediction-channel target has 17 cases including the added regression, and trace3d has 51. Earlier exploratory timings that used a different normal convention are excluded. This experiment uses the same corrected driver and data as the recorded six-scan comparison.

## Offline evidence check

Run from the extracted package directory. The command checks each of 72 new launches against its archived capped output, with 24 input audits and 48 uninstrumented runs. It also checks the exact run order and all summary arithmetic. The baseline data are from [the previous comparison](../SEVEN.md).

```sh
PRIOR="$PWD/sources/reports/transfer-6bee5412c136-640b9cef7c-measure.json"
python -B capped/pair.py check sources "$PRIOR"
```

## New local run

Use a fresh Linux lab with the checked native build from [the connected replay](../block/REPLAY.md). The paired native executables must be under LAB/sheetnormal/work/release. A separate build of the Python extensions and the connected-block data are optional for this test. The procedure replaces one compilation unit in a new build directory and checks the other two changed files against the original paired build. It leaves the paired binaries and the source checkout unchanged. Set PACKAGE, LAB and VILLA to absolute paths. Keep the package unmodified.

```sh
cd "$LAB"
mkdir capped
cp "$PACKAGE/capped/"{pair.py,PLAN.md,with-tests.patch} capped/
PRIOR="$PACKAGE/sources/reports/transfer-6bee5412c136-640b9cef7c-measure.json"
python -B sources/repeat.py data --fetch
python -B sources/repeat.py local
python -B capped/pair.py build sources "$VILLA"
python -B -u capped/pair.py run sources "$PRIOR"
python -B capped/pair.py check sources "$PRIOR"
```

Use Bash for the copy command. Use `--cache "$CACHE"` in place of `--fetch` to read the six-volume fixture from disk. Its pinned 937 objects are separate from the connected Paris 4 input. This test explicitly compares against saved signatures. Compiler, CPU or library differences that affect a compressed page or a checked counter can stop the check, even when the two fresh implementations agree with one another. Treat this as a difference to investigate before comparing timings.

## Test the same binary on both settings

The [integration check](BRIDGE.md) is independent of the timings above. Run `python -B capped/bridge.py check` in the package to verify the saved observations. To make fresh observations, finish the connected build through `block/linkcheck.py` and the capped build through `capped/pair.py build`. Keep the Linux environment and the same VILLA and WORK. The following commands need about 950 MB of separate Paris 4 inputs. The extended directory uses hard links within WORK. Leave these shared inputs unchanged.

```sh
cd "$LAB"
python -B "$PACKAGE/more.py" stage "$LAB"
python -B "$PACKAGE/capped/stage_bridge.py" "$LAB"
python -B sheetnormal/code/replay.py inputs --work "$WORK" --profile small --fetch
python -B sheetnormal/code/replay.py inputs --work "$WORK" --profile long --fetch
python -B "$PACKAGE/more.py" halo "$LAB" --fetch
python -B "$PACKAGE/capped/stage_bridge.py" "$LAB" --inputs
python -B capped/bridge.py build
python -B -u capped/bridge.py run
python -B capped/bridge.py check
```

The input and halo commands also accept the corresponding local cache roots. Already verified profile inputs can be reused. The bridge build relinks a new extension with the extended tracer, a checked common volume module and the same read counters as the connected experiment. It leaves the existing reference and candidate extensions intact. The result file is `capped/bridge.json`.

## Four timed launches on long east

The [timing protocol](LONG.md) starts after the ten compatibility launches. To check the archived data run `python -B capped/long_time.py check` in the original package directory. To reproduce the four launches, use the same fresh lab as above. Use Bash with the same Python environment.

```sh
cd "$LAB"
cp "$PACKAGE/capped/"{LONG.md,long_time.py} capped/
python -B -u capped/long_time.py run
python -B capped/long_time.py check
```

This uses the original tracer and extended module on exactly the same capped workload. The order is reference, extended, extended, reference. The `candidate` label in this record means the extended (D) binary. The base (C) timings are in distinct records. The long experiment rejects a pre-existing output file. The summary recomputes the two command ratios and the ratio of the arithmetic means. Both versions include the native read logger, and both commands are timed through process exit. Inputs are local and do not include the cost of preparing predictions.

For the [side-by-side plot](comparison.png), install NumPy, Pillow, numcodecs and msgpack. Set PAGES to the new `$LAB/capped/long-cli-...` directory containing the four job directories. With both the six-scan results and the four new long results in the lab, run the following.

```sh
cd "$LAB"
cp "$PACKAGE/capped/comparison.py" capped/
python -B capped/comparison.py --pages "$PAGES" --output "$LAB/capped/comparison.png"
```

Both images are decoded separately from the first measured pair. The script checks all four pages and the point and length totals. The six-scroll panels report the ratio of sums of site means for each scroll.

## Capped tracing across the same eight adjacent tiles

Use `python -B capped/connected.py check` and `python -B capped/box_quality.py check` in the extracted package for the archived comparison. The second command recomputes the decision from the recorded distances and checks the four import records. Follow [the protocol](CONNECTED.md) for a fresh run. Stage and verify the connected inputs with `block/prepare.py`, and finish the bridge build and ten compatibility launches above, including the new lab's `capped/bridge.json`. This test uses the two modules in that lab, with the same input logging, seed set and allowed paths. The four-way experiment and the single-worker timed experiment need not be rerun to use this pair. Use new output directories.

```sh
cd "$LAB"
cp "$PACKAGE/capped/"{CONNECTED.md,connected.py,import_box.py,box_quality.py} capped/
python -B -u capped/connected.py run
python -B -u capped/import_box.py
python -B -u capped/box_quality.py run
python -B capped/connected.py check
python -B capped/box_quality.py check
```

The results are written to `capped/connected.json`, `capped/roundtrip.json` and `capped/box-quality.json`. The temporary import copy uses the same locator substitution described in the [connected replay](../block/REPLAY.md). All comparisons pool length in both directions. The path tolerance is four base voxels and the absolute tangent cosine threshold is 0.8. The crossing check matches one event to at most one other event on the same internal face. All five samples along a 128-voxel path must lie within the specified distance in either orientation. The middle crossing tolerance is eight voxels. Avoid comparing elapsed times between separate experiments on a shared machine.

## Check the decisions within one worker schedule

The [audit protocol](PAIRED.md) uses the same build, verified connected input and checked bridge as the capped command experiment. It does not need the four timed runs. The instrumentation makes a separate translation unit from the extended source and a copy of the original scoring routine, checks the ordered choices at each use of the bound in the final lazy expansion, and writes the totals at process exit. The original scoring routine evaluates the complete set of candidates for the capped prefix. The audit includes extra work and its duration is excluded from all timings. The counter for sampled points also includes attempts that later fell back to ordinary evaluation.

```sh
cd "$LAB"
cp "$PACKAGE/capped/"{CONNECTED.md,connected.py,PAIRED.md,paired.inc,paired.py} capped/
python -B capped/paired.py build "$VILLA"
python -B -u capped/paired.py run
python -B capped/paired.py check
```

To check just the saved record without a native build, run `python -B capped/paired.py check` in the extracted package. It checks the source fingerprints, recorded run, configuration, read set and counter relationships. Rerunning the C++ comparisons requires the native build.
