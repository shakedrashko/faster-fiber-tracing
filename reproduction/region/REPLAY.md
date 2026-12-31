# Reproduce the larger connected comparison

The [plan](PLAN.md) compares the same upstream and extended builds as the [earlier capped test](../capped/REPLAY.md). There are two separate workloads, both with 64 adjacent 512-cubed tiles. In each workload only the native tracing build changes. The outer travel box is 2,048 base voxels per side. The commands use a local cache, width and reverse checks, four tracing workers, up to 40 active fibers and eight seed workers. A four-core CPU quota and a 5 GiB memory limit applied in the original lab. Times include Python startup, native input logging and writing pages. They exclude preparing inputs, validating files, computing the path metrics and importing the result.

## Quick comparison on your own region

If you already have two trusted Linux builds and a working local configuration with explicit tile keys and a travel box, run the following in a fresh output location. Use the same source revision, build options and machine for both. See [integration](../INTEGRATION.md) for the patch. Make sure the inputs use absolute paths. This command launches four traces and stores all outputs. Keep the configuration local because it contains your paths.

```sh
python -B "$PACKAGE/region/compare_builds.py" \
  --villa "$VILLA" --reference "$REFERENCE_BUILD" --patched "$PATCHED_BUILD" \
  --config "$CONFIG" --out "$FRESH_DIRECTORY"
```

Read `report.json` in the output folder. It compares mean command time, both orders and compressed tile hashes. Jobs 0 and 3 use the reference, jobs 1 and 2 use the patch. Add `--require-equal` for a one-worker, one-seeding-worker byte check. This returns status 2 if any tile differs. On multiple workers the scheduling of seeds can change. Inspect both within-build and cross-build changes before interpreting quality. The helper expects the pinned output schema and normal, nonempty traces. It was exercised on a small single-worker cached case. It does not instrument your build or perform the geometry or input audits described below.

## Check the archived experiment

From an unmodified archive, run with standard Python 3.11 or newer and assertions enabled.

```sh
for mode in limited base; do
  python -B region/run_region.py check "$mode"
  python -B region/report.py check "$mode"
done
```

The checks recalculate timing ratios, occupancy, weighted geometry summaries and import totals from the supplied records. Raw trace pages, input volumes and executables are external. To recompute distances or test new builds, make fresh traces.

## Recreate the experiment

Use the [connected replay](../block/REPLAY.md) through acquisition of the original 2,100 files and the instrumented reference build. Complete the [extended build](../capped/REPLAY.md) through the local `capped/bridge.json` before proceeding. Keep the activated Python environment and the import paths for the pinned reader. Install the NumPy, SciPy, msgpack and numcodecs packages used in the connected replay for analysis. Work from a separate lab with absolute paths in PACKAGE and LAB.

```sh
cd "$LAB"
mkdir region
cp "$PACKAGE/capped/connected.py" capped/
cp "$PACKAGE/region/"{region.py,prepare_region.py,run_region.py,reader64.py,report.py,PLAN.md,index.json} region/
for mode in limited base; do
  python -B region/prepare_region.py "$PACKAGE/region/$mode.json" --fetch
  nice -n 19 python -B -u region/run_region.py run "$mode"
  python -B region/reader64.py "$mode"
  python -B region/report.py run "$mode"
  python -B region/report.py check "$mode"
done
```

For offline replay, replace `--fetch` with `--cache "$ADDITIONAL_INPUTS"` containing the extra objects under their paths relative to the two cache roots. This option can be repeated. Cache preparation checks byte counts and SHA-256 values, and only fetches missing objects when requested. Each trace also checks the two native logs for failed reads or unexpected keys. If a new trajectory reaches a missing object, reject the affected comparison, extend its recorded support and repeat it. Preserve a fresh copy for an independent run.

The original input held 4,411 objects. The first fast-search probe tried to open [four missing objects](excluded-limited-05b91b195ad8.json). The comparison was restarted with 729 additional objects in and around the paths that reached the edges. An initial full-search probe requested [another four objects](excluded-base-eb770ddd462a.json) on the opposite side. Its restart added 892 objects. Neither probe enters a timing. In the recorded sequence, the base search inherits all the fast-search inputs. Replay the searches in the order shown or stage each one separately.

The raw report for each search gives the same effective configuration and input identity for all four launches. The importer replaces only the local CT locator in a temporary copy so that the pinned wgraph reader can identify the public volume. It reads every imported polyline back and checks coordinates and attributes against the decoded pages. Geometry uses [the existing oriented distance procedure](../block/geometry.py) in both directions at spacings of one and half a voxel. The [crossing test](../block/CROSSINGS.md) here uses only the three central planes, clipped to the larger cube. It compares crossings one to one, allowing reversed traversal. These checks compare paths against other runs, without a ground truth label for individual fibers.

## Compare two scorers at the same decision

Follow the [replay protocol](REPLAY-PLAN.md) only after the timings. Use the [capped audit build](../capped/REPLAY.md) through `python -B capped/paired.py build "$VILLA"`. These are separate instrumented extensions. The pinned source scorer runs alongside the extended one. A mismatch in retained values or winner order aborts the corresponding test.

```sh
cd "$LAB"
mkdir -p live-decisions
cp "$PACKAGE/live-decisions/validate.inc" live-decisions/
cp "$PACKAGE/region/"{shadow.py,REPLAY-PLAN.md} region/
python -B region/shadow.py build "$VILLA"
for mode in limited base; do
  python -B region/shadow.py run "$mode"
  python -B region/shadow.py check "$mode"
done
```

The saved records can be checked without compiling using the two `check` commands from the extracted package. They report the counter totals and verify the recorded build and input identities. Rerunning the comparison of the individual decisions requires both native builds.

## Follow-up on shared-host timing

The [follow-up protocol](OVERLAP.md) is restricted to the public fast search. Use the same data and builds with at least four available Linux CPUs and run `python -B region/overlap.py run` after copying `overlap.py` and `OVERLAP.md` into the lab's region folder. The two commands run concurrently with separate output directories, two different pairs of logical CPUs and a smaller cache per command. Both run with four worker threads. Each physical core may be shared by multiple logical CPUs. The second pair swaps affinity and command order. Check the recorded comparison with `python -B region/overlap.py check`. Interpret this result separately from the original sequential commands.

## Does changing the search preserve the full-search paths?

The [additional comparison](SEARCH.md) uses the two original full runs as a common point of reference. All eight commands required for it have already run by the end of the main timing experiment. Copy `searches.py` and `SEARCH.md` into the lab's region directory after producing both quality reports. Run `python -B region/searches.py run` to compute the extra path comparisons. In the extracted package use `python -B region/searches.py check` to verify the saved aggregates. The two configurations differ in both lazy lookahead and sampling window. No effect is attributed to either option in isolation.

To regenerate the images from those traces, copy `figure.py` and `disagreements.py` to the lab's region directory with `block/plot.py` in the lab's block directory. Install Pillow and a font listed in `block/plot.py`, for example DejaVu Sans. From the lab root, run `python -B region/figure.py` and `python -B region/disagreements.py`. The latter rechecks the directional distance totals for all displayed pairs before drawing their XY projections. The orange layer uses length-weighted samples, a common Gaussian display kernel and a shared intensity scale. The fractions are computed on the original 3D paths before projection or smoothing.

## Full search with the same integrated patch on the six other scrolls

Start from the [six-scroll capped experiment](../capped/REPLAY.md) through the creation of `capped/results.json`. It creates the two native binaries that this [follow-up](../capped/FULL.md) reuses. From that lab, copy `full.py` and `FULL.md` from the package's capped folder to the lab's capped folder, then run the following commands using Bash.

```bash
cd "$LAB"
PRIOR="$PACKAGE/sources/reports/transfer-6bee5412c136-640b9cef7c-measure.json"
python -B -u capped/full.py run sources "$PRIOR"
python -B capped/full.py check sources "$PRIOR"
```

From the package root, verify the saved report offline with `python -B capped/full.py check sources sources/reports/transfer-6bee5412c136-640b9cef7c-measure.json`. Exact checks against the earlier reference signatures may detect compiler or library differences. Investigate such changes before interpreting new times.
