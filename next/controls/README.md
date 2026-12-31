# Does the accelerated trace still reach a marked point?

On 32 directed starts from 16 public annotation files, the updated tracer reproduced all upstream trace results, including the per-step scores, in each of the two searches. Each build came within 16 base voxels of the target in 21 of 32 cases. The misses matter. Speeding up the search leaves existing tracing errors in place.

| Maximum distance to the target | Full search | Capped search | Starts where the two settings disagreed on a hit |
|:--|--:|--:|--:|
| 8 voxels | 15 | 15 | 0 |
| 16 voxels | 21 | 21 | 0 |
| 32 voxels | 21 | 21 | 0 |

A case starts at one published control point. Give the tracer the tangent from 32 base voxels of preceding path, the starting point and a maximum travel distance. The harness samples the initial width. It never passes the target coordinates to the tracer. For evaluation, measure the shortest distance from that target to **any segment** of the returned path. An early stop can miss the target even if the direction was initially correct.

At the main tolerance of 16, the paths reached 13 of 24 targets on PHerc1451 and 8 of 8 on PHercParis4. Switching between search settings changed coordinates for two starts. It did not change any of the hit decisions. These results concern directed tracing from an existing annotation. The large stream test separately exercises automatic seeding, CT checks, reverse consistency and collisions.

## Cases and limitations

The control set predates this update. It was used in earlier experiments with the same prediction fields. Consider at most 48 files per volume in order of the SHA-256 of their public filenames, prioritizing PHerc1451 filenames dated after 18 October 2026 and restricting Paris 4 to the reviewed group. Take up to 12 eligible files per volume. Controls must use the matching acquisition and be within eight base voxels of the annotated polyline. Choose one interval in each direction of 160 to 512 base voxels, preferring length near 384, with straight-line separation at least 75% of its arc length. The travel budget is the arc length rounded up to a multiple of 16 plus 32. See the exact intervals in [observations.json](observations.json).

The starts can be correlated. Annotations can themselves use tracing tools. The target contributes to selecting the cases, setting a travel budget and preparing the local prediction cache. We cannot rule out overlap with model development. Treat the comparison as a regression test. It cannot establish reading accuracy or show that one search gives more accurate fibers.

Public annotations come from [PHerc1451](https://dl.ash2txt.org/other/annotators/1451_fibers/) and [reviewed Paris 4 files](https://dl.ash2txt.org/other/annotators/paris4_refine/). [Vesuvius Challenge data credits and conditions](../../NOTICE.md#data-and-illustrations) apply to the derived points and traces.

## Check the numbers

From the repository root, run `python -B next/controls/check_points.py`. The file contains path coordinates and paired digests of the full native result, which includes step records. The check recalculates distances and counts and checks the recorded digest pairs. Recomputing those digests requires native traces.

## Repeat with native builds

Use the Linux [fixture build](../../reproduction/sheetnormal/code/CMakeLists.txt) and compiler settings from the [small paired experiment](../../reproduction/capped/REPLAY.md). Prepare a fresh shadow tree from the pinned upstream sources using [search.patch](../search.patch). Use the normal stream and input logging. In a separate copy of the fixture CMake project, substitute [probe.cpp](probe.cpp) for `driver.cpp` in the `small` object target and compile that harness with `-O1`. Leave `native_run.cpp`, the tracer compilation flags and the logging wrappers unchanged. Build `small_reference_probe` and `small_candidate_probe`. The recorded test used a shared harness object and relinked the tracer objects.

The public prediction input amounts to 160,423,482 bytes. For each scan in [observations.json](observations.json), use the listed `inputs` under `CACHE/SCAN/original/`. Replace `original/` in each key with that scan's `root` for its location in the [open data bucket](https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/). Only the listed metadata and prediction objects are needed. The replay checks every size and digest and requires a fresh output folder.

```bash
python -B next/controls/check_points.py --cache "$CACHE" \
  --reference "$BUILD/small_reference_probe" --new "$BUILD/small_candidate_probe" \
  --out "$FRESH_OUTPUT"
```

The replay compares every field in the fresh results except timing and checks them against the archived digests. The native harness has a legacy field named `length` that encodes twice a completion flag. The distance calculation uses only coordinates.
