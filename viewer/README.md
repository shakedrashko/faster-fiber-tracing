# Compare the paths in 3D

Download [review.html](review.html) with GitHub's "Download raw file" button, then open that file in a browser. It works offline. Drag either view to rotate both. Use the arrow keys with a focused view or choose a plane. Thickness and depth change the visible slice. The reported gap always describes the entire comparison cube.

**Try PHercMANB / low in XZ.** The full patch and full upstream search give identical files here. Switch to "Full vs capped, both upstream". Both runs return seven pieces, yet the centerlines differ. The two examples below have the largest symmetric unmatched fractions among the 12 small full-versus-capped comparisons. All 12 sites are available, including the one where neither run retained a fiber.

![Two regions with upstream full and patched full on the left and center, and capped results on the right](examples.svg)

For Paris 4, select "Repeat the upstream full search". Workers can finish in different orders even when repeating the same build. In the central 1024-voxel cube, the first full-search comparison has 0.262% unmatched length. The repeat has 0.258%. Those are measurements on two individual pairs in one crop. The [whole-region measurements](../reproduction/README.md#comparing-the-paths) combine multiple pairings and include the outer seven eighths as well.

## What the comparison uses

The runs are from [the original December patch and records](https://github.com/shakedrashko/faster-fiber-tracing/tree/4134a9d4a21adff2f4564daa2950e5213e1f2305). Times use single runs so a duration and a visible trace always refer to the same command. For the smaller sites the times are native tracing times. For Paris 4 they cover the full launcher command. Use the repeated measurements in the main README to compare speeds.

The builder verifies the SHA-256 digest of every page, decodes the polylines and clips the displayed paths to the comparison cube. For each segment it places samples in the middle of intervals up to one base voxel long. A sample matches if a segment of the other run passes within four base voxels and the absolute cosine of their directions is at least 0.8. The search uses the whole opposite run so a cropped boundary cannot hide a match. The gap is the total unmatched length over the total sampled length in both directions. Orange highlights whole segments with at least one unmatched sample. The static figure colors the capped side only. The viewer colors both. Agreement measures consistency. Either trace could be wrong.

The viewer includes quantized drawing coordinates at 12 bits per axis, gap flags, lengths, times and counts. Measurements precede display rounding. The scans, prediction arrays and native output files are separate. [Data credits and terms](../NOTICE.md#data-and-illustrations) apply to the derived views. The viewer code is MIT licensed.

## Check or regenerate

From the repository root, Python 3.11 or newer suffices for the first check.

```bash
python -B viewer/viewer_check.py
```

This checks the displayed run identities, times, file comparisons and piece counts against the [64-tile records](../reproduction/region) and [small runs](../reproduction/capped). It validates the embedded arrays and recreates the SVG. Recomputing the geometry requires the exact original pages, NumPy, SciPy, numcodecs and msgpack.

```bash
python -B viewer/make_viewer.py --records reproduction \
  --region-pages /path/to/region-pages \
  --transfer-pages /path/to/transfer-pages --output scenes.json
python -B viewer/viewer_check.py scenes.json
```

The first input directory has base/job-00, base/job-01, base/job-02, limited/job-00 and limited/job-01. Each contains the compressed pages of one run. The second has full/case-NNN and results/case-NNN for the first timed cycle (cycle 0) in the two JSON records. The viewer builder requires the archived page hashes. A fresh multi-worker run may need its own records and can produce different pages.

The [Atventigo sampler comparison](https://github.com/Atventigo/herculaneum-fiber-speedup) and [Quaverflow thinning comparison](https://github.com/Quaverflow/vesuvius-cpu-thinning) inspired an offline comparison that readers can control. The viewer and its measurements were implemented here independently. The speed ratios on this page concern fiber tracing only.
