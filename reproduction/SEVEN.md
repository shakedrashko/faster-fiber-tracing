# Faster last-step search in fiber tracing

The claim is about the cost of producing a fixed tracing result from published CT and Lasagna predictions. This change targets a CPU stage of the [winding graph pipeline](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/vesuvius/docs/wgraph-unwrap-pipeline.md). It leaves prediction, graph construction, unwrapping and reading outside the timing. The closest public options we tested that preserve the same recorded outputs are much faster than the upstream defaults.

[Patch with tests](sheetnormal/code/with-tests.patch) | [Paris 4 report](sheetnormal/README.md) | [Source revision and setup](sheetnormal/REPLAY.md) | [Attribution and licenses](sheetnormal/notices/ATTRIBUTION.md)

## Main finding

| Workload | Clock | Upstream default | Upstream uncapped lazy | Bounded search | Control ratio |
|:--|:--|--:|--:|--:|--:|
| Six additional scrolls, 12 small sites | Native, s | 349.167 | 202.628 | 50.169 | 4.04x |
| Paris 4, two sites with 384 voxels of travel | Native controls, s | separate run | 617.042 | 125.558 | 4.91x |
| Paris 4, east with extended travel | Native controls, s | separate run | 436.034 | 83.085 | 5.25x |
| Paris 4, two sites with 384 voxels of travel | Upstream Python command, s | 997.886 | | 109.711 | 9.10x vs default |
| Paris 4, east with extended travel | Upstream Python command, s | 1288.593 | | 293.038 | 4.40x vs default |

One tracing worker. Each timing comparison uses separate binaries loaded with the same inputs for the pair. Sums of site means, with two timed repeats per method in the new native comparisons. Different runs on a shared workstation can have very different absolute times. The first three ratios use the fastest measured public option that preserved the reference bytes and counters over the workload. The last two compare the direct command to the default in the same command experiment. The original Python example's cache argument needed a [configuration fix](sheetnormal/entrypoint/examples.patch) for both versions. Follow the nested report for every launch and input restriction. The long east experiment has one seed tile, 512 voxels per side, in a bounded box with a nominal 64,000 voxel travel limit. Its longest measured piece is much shorter. It shares the eastern seed region with the short experiment.

### Mechanism and checks

The final expansion has many children but only a few will be kept. Cheap bounds postpone expensive direction scoring. Selection revisits a deferred alternative if it can still enter the answer, including ties. The original order matters because a winning direction can exclude neighbors. Read the proof conditions, fallbacks and tests in the [base report](sheetnormal/README.md) and patch. The corrected reader selects channels 4 and 5 for paper normals. The older direction-as-normal benchmark is excluded. All comparisons here use the corrected convention. New data were selected from CT before reviewing trace results at these sites.

![Separate renders of the measured upstream and bounded traces](sources/transfer.png)

[Transfer protocol](sources/TRANSFER.md) | [Per-scan outcomes](sources/comparison.json) | [Geometry](sources/geometry.json) | [Input object list](sources/inputs-scan1.json)

At two sites per additional scan, each with eight neighboring 128-voxel seed tiles and travel limited to 240 voxels, 110 retained pieces contain 6,558 vertices. The fixed candidate matches all 96 compressed pages and relevant counters. Eleven sites contain retained pieces. One site has none. Both are included. All six scan totals improve in each timed repeat. Mean across scans of the wall time fraction is 0.1441. Summed CPU time decreases from 375.972 s to 57.455 s. One earlier manifest was incomplete for a shortcut. We added the missing input and reran all five settings on all twelve sites. The final record has 60 input audits and 120 ordinary runs. Ten trials were also reproduced from a separate native build at one site.

The already available limited search (window 24, cap 32) took 40.452 s, faster than the patch, but matched 60 of 96 pages. It produced 112 pieces with 6,659 vertices. With orientation agreement up to reversal and a maximum four-voxel distance, 1.80% of reference length had no counterpart and 3.09% in reverse. This is a change in geometry. Its effect on text is unknown. On the long Paris 4 case the shortcut produced 111 pieces with 19,436 vertices instead of 110 with 19,827. See [long timings](long-controls/timings.json) and [geometry](long-controls/long-geometry.json). The optional change in cone generation saved a further 9.2% CPU in the six-scan comparison, short of its 10% target. Keep it separate from the main patch.

### Normal concurrent scheduling

[Two-worker test](live-decisions/PLAN.md) | [Scoring check](live-decisions/validate.inc) | [Comparison and sensitivity](live-decisions/geometry.json)

With 20 active fibers and two tracing workers on the short Paris 4 sites, native wall time decreased from 364.894 to 47.683 s, 7.65x vs the default. A separate instrumented build replayed the original scoring function on the same live candidate states. All 128,435 retained choices in the checked expansions agreed. Separate whole runs can pick different seeds as timing changes. Even the two upstream repeats differed. At a distance threshold of four voxels the length-weighted symmetric gaps were 2.97% within upstream, 2.55% within candidate and 2.62% between them. At one voxel they were 14.78%, 14.04% and 15.39% respectively. These few correlated comparisons do not establish equality in distribution. Byte identity in the main table refers to the single tracing worker.

## Verify the saved measurements

From the archive root, use Python 3.11 or newer with assertions enabled.

```sh
python -B verify_bundle.py
```

This checks the inventory, pinned inputs and programs by manifest, timings, counter and page comparisons, selection replay totals, saved geometric arithmetic and altered-record tests. It uses the standard library. The archive contains metadata, aggregate comparisons, code and rendered paths. The external sources, binaries, volumes and serialized pages stay outside the archive. To check the original bytes, produce fresh outputs.

## Fresh six-scan comparison

Prepare the upstream checkouts, build the static reader and set absolute VILLA, READER and DELTA paths as in [the Linux instructions](sheetnormal/REPLAY.md). Set PACKAGE to the extracted archive and LAB to a new empty directory outside it. The data terms at [scrollprize.org/data](https://scrollprize.org/data) apply. The fetch flag requests 937 specified public objects, 662,169,985 bytes. Use `--cache "$CACHE"` instead with the same relative paths as in the list, rooted at each scroll name. Cached inputs were used for the isolated replay.

```sh
python -B "$PACKAGE/more.py" stage "$LAB"
cd "$LAB"
python -B sources/repeat.py data --fetch
export WORK="$LAB/sheetnormal/work"
python -B sheetnormal/code/replay.py build --work "$WORK" --villa "$VILLA" --reader "$READER" --delta "$DELTA"
python -B cone/portable.py "$VILLA"
python -B sources/repeat.py run
```

Set MEASURE to the absolute measure.json printed by the run. The last command below needs NumPy, SciPy, numcodecs with Zstd and msgpack. Repeating the native runner in the same directory verifies and resumes the prior measurement. Use a fresh lab to make an independent comparison.

```sh
python -B "$PACKAGE/sources/audit.py" "$MEASURE" --tests
python -B "$PACKAGE/more.py" geometry "$MEASURE"
```

## Additional Paris 4 checks

The ordinary launcher experiment has a self-contained [recipe](sheetnormal/REPLAY.md). For extended native comparisons, use the lab above and run the input preparation commands from LAB/sheetnormal with the same WORK for the small, short and long profiles. Produce the one-worker long comparison there and put its absolute observations.json path in LONG_PRIOR. The halo command adds one verified object of 597,835 bytes for a control. Its cache path is rooted at original/. Stage the extra files before running the comparison.

```sh
cd "$LAB"
python -B "$PACKAGE/more.py" halo "$LAB" --fetch
python -B long-controls/long_modes.py run "$WORK" "$LONG_PRIOR" extra-1.json
python -B live-decisions/compile.py "$VILLA"
python -B live-decisions/run.py smoke
python -B live-decisions/run.py run
```

Each comparison checks the new inputs and observed results as it runs. The original geometry scripts refer to the authors' separate page layouts during analysis. Use more.py geometry on the new six-scan output directly. The archive verifier checks the saved Paris 4 summaries. The optional cone and live-decision programs are validation tools. Only the base patch is needed to use the bounded scoring method.
