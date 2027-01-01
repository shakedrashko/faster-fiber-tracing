# Faster CPU fiber tracing for Volume Cartographer

Volume Cartographer follows papyrus fibers to help reconstruct the windings of a scroll. This C++ patch skips expensive direction estimates when a cheaper test can already rule out a candidate. Researchers can keep their search settings, input predictions, Python launcher and output format.

**[Try one build on 25 MB](next/REPLAY.md#try-one-build)** · [C++ patch](next/search.patch) · [How it works](next/METHOD.md) · [Measurements](next/README.md) · [Compare your own runs](next/REPLAY.md#compare-your-own-runs)

## Which search do you use?

On a 4.92 mm cube of PHercParis4, we timed the entire tracing command with 64 adjacent tiles, 78,680 candidate seeds and four tracing workers. Each row below comes from a separate comparison with two runs per build. The updated patch includes the original December changes. Apply it once to a fresh [villa checkout](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37).

| Search | Builds compared | Mean command time | Time saved |
|:--|:--|:--|--:|
| [Full](reproduction/region/base.json) | Upstream to original patch | 72m 50s to 8m 21s | 88.5% |
| [Full](next/second_full.json) | Original patch to update | 7m 09s to 5m 47s | 19.1% |
| [Capped at 32 parents](next/first_fast.json) | Upstream to update | 10m 40s to 2m 30s | 76.6% |

Timings varied with host load. Read each row independently. The full-search experiments do not give a direct upstream-to-update timing on this cube. The tests below include a direct comparison on six other scans.

## Does it choose the same paths?

In [two diagnostic runs](next/README.md#did-it-select-the-same-fibers), the updated selection agreed with the upstream scorer on 6,917,530 continuations at the same search states. Parallel runs can still start different fibers because workers can claim a location in different orders.

For an exact replay of single-worker output, the [optional ordered mode](next/order/README.md) matched **all 64 compressed tile files** with two and four tracing workers in the capped test. The four-worker replay averaged 5m 21s. In a [full-search test](next/order/README.md#can-i-reproduce-full-search-too), the ordered output matched all 64 tiles from the updated single-worker build.

**[Inspect all 139 pieces on CT](next/order/README.md#inspect-the-paths-on-ct)** · [Replay a region with one build](next/order/README.md#replay-one-site-with-one-build)

In [six regions on six other scrolls](next/order/README.md#does-ordered-tracing-match-upstream-on-six-other-scrolls), four ordered workers reproduced all 48 capped tiles from the one-worker upstream search. In full search the builds matched on all 48 tiles at the same six sites. The illustration below uses capped search. The same CT section appears twice in each row, with the shared path on the right. We chose the piece whose middle sample was closest to the center of each region. These images show where the paths run. They cannot establish whether a fiber stays on the correct sheet.

![Capped traces from six real scans, shown on oblique sections through the paths](next/order/sections.png)

On [12 smaller sites across the same six scrolls](next/README.md#does-the-speedup-carry-over-to-other-scrolls), the update matched all output tiles in one-worker comparisons. Summed native tracing times fell by 88.7% in full search and 58.7% in capped search.

![Measured native times and verified path examples at all twelve test sites](next/sites.svg)

## Results with the original December patch

On a **64-tile region of PHercParis4**, the published full search took **72m 50s upstream and 8m 21s with the patch** on average. The two runs of each build used the same search settings, four tracing workers and 78,680 candidate seeds. The patch also supports an already faster, capped search. Its results were more variable.

[Apply the C++ patch](reproduction/capped/with-tests.patch) · [Try a 25 MB example](get-started.md) · [How it works](METHOD.md) · [All measurements](reproduction/README.md) · [Reproduce the large test](reproduction/region/REPLAY.md)

The [winding pipeline](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/vesuvius/docs/wgraph-unwrap-pipeline.md#measured-phercparis4) traces paths through a predicted fiber field before estimating which turn of the scroll each fiber belongs to. The team reports 81.8 hours for tracing a full PHercParis4 scan with 112 workers. The local experiment below measures that stage on a bounded region. It gives no reliable whole-scroll time or estimate of how much additional text will be readable.

## What changes for a tracing run?

To save time, a researcher could already switch to a capped search. Here, the full search with the patch averaged 8m 21s, compared with 8m 52s for the existing capped search. The full search can consider continuations the cap excludes. Both builds use the same Python launcher, local CT and precomputed fiber predictions, and produce the same compressed tile format.

Compared with the original full search, the patch left **0.592%** of path length without an aligned match within four voxels. Switching to the existing capped setting left **1.577%** unmatched. Repeating the original full search gave 0.490%. In this region the full patch kept the paths closer to the originals at a similar observed cost to the existing capped search. This measures agreement with a known output. The accuracy of that output remains an open question.

![Unmatched paths in orange for an upstream repeat, the patched full search and a switch to capped search](reproduction/region/disagreements.png)

The tracer tests many possible continuations of each fiber. On its last lookahead step, a cheap bound on the best possible score lets it skip expensive direction and normal calculations. The subtle part is that one new point can displace two existing winners. The patch keeps deferred candidates available until the final ordering is settled. [See the five-point example](METHOD.md).

## Comparing like with like

| Search used by both builds | Upstream mean | Patched mean | Time saved | Ratio of means |
|:--|--:|--:|--:|--:|
| [Full, published settings](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/vesuvius/docs/examples/wgraph_unwrap_pipeline/trace.json) | 72m 50s | 8m 21s | 88.5% | 8.73x |
| Fast, lazy lookahead with a 32-parent cap | 8m 52s | 7m 02s | 20.5% | 1.26x |

**Full search** ran faster with the patch in both orders (8.39x and 9.08x). **Fast search** saved 42.8% in one pair and took 5.8% longer in the other. These are complete command times on a shared machine with local inputs. The Linux monotonic clock excluded a host sleep interval during the first full upstream run. See [individual times and CPU use](reproduction/README.md#elapsed-and-cpu-time).

In a [separate follow-up](reproduction/README.md#follow-up-on-the-fast-setting), the two fast-search builds ran concurrently on separate pairs of logical CPUs. The patch saved 27.5% and 33.3% after swapping the CPU assignments between pairs. These runs used a smaller cache and shared memory bandwidth.

[Open the 3D comparison guide](viewer/README.md) · [Downloadable offline viewer](viewer/review.html) · [Central slice](reproduction/region/comparison.png)

The viewer uses synchronized cameras for Paris 4 and all 12 smaller regions. Download the HTML file and open it locally. For Paris 4, compare two upstream runs to see the effect of parallel scheduling.

## Does it change the traces?

With one tracing worker, **all 96 output pages matched the corresponding upstream pages byte for byte in each search** across 12 smaller sites in PHerc0139, PHerc0332, PHerc0814, PHerc1451, PHerc1667 and PHercMANB. Across these sites, the [sum of mean native tracing times](reproduction/README.md#one-patch-on-six-other-scrolls) fell from 258.73 to 37.25 seconds for full search (6.95x) and from 31.15 to 19.49 seconds for capped search (37.4% less time). One site had no retained fibers. A separate single-worker test in Paris 4 produced the same page in all four runs.

With four workers, even repeated upstream commands can produce different paths. At a stricter tolerance of **one voxel**, the full-search gap was 10.364% across builds and 7.304% between upstream repeats. The [path comparisons](reproduction/README.md#comparing-the-paths) measure repeatability without ground-truth labels. The upstream wgraph importer read all 15,915 pieces across the eight timed commands, after a temporary update to the local CT locator.

A separate test ran both scorers on the **same live search states**. All 6,876,335 selected continuations agreed in identity and order across the two searches. This tests the scoring shortcut independently of the scheduling differences. See the [decision checks](reproduction/README.md#checking-the-search-decisions).

### Two examples where changing the search matters

The two sites with the largest differences between the upstream full and capped searches are shown below. Each full-search patch result matches its full upstream output byte for byte. Orange highlights capped segments with at least one unmatched sample. Times are for the first timed run. [All sites, controls and measurement details](viewer/README.md)

![Side-by-side XZ projections for PHercMANB and PHerc1667](viewer/examples.svg)

## Use and verify

For a new installation, use the [updated patch](next/search.patch) on [villa at 521da2e0](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37) and start with the [25 MB example](next/REPLAY.md#try-one-build). You can then [compare builds on your own region](next/REPLAY.md#compare-your-own-runs) or add the [optional ordering patch](next/order/README.md#replay-one-site-with-one-build) for repeatable output on the tested cases.

For the initial December measurements, use the [original patch](reproduction/capped/with-tests.patch) on a separate clean checkout and follow the [original comparison](get-started.md). Both search patches change the same files. Choose one per checkout. The four affected source files, launcher and example recipe also have [identical Git blobs](upstream.json) at [9ee16ebe](https://github.com/ScrollPrize/villa/tree/9ee16ebed686ee367225fb700c64758f603a9459). Measurements use the first revision.

With Python 3.11 or newer, check the standalone selection rule and the archived records offline from the root of this repository.

```bash
python -B selection.py
python -B reproduction/verify_bundle.py
python -B next/bounds.py
python -B next/check.py
```

The second command checks the original archive. The last two check the updated search bounds, recompute the new comparisons and exercise negative controls. Fresh traces require native builds and data. See the [64-tile replay](reproduction/region/REPLAY.md) for the exact inputs, commands and checks.

**Credits.** Shaked Rashkovits used OpenAI Codex extensively for design, implementation, experiments, analysis and writing. The original contributions are [MIT licensed](LICENSE). Volume Cartographer remains under GPL v3 or later. The scans and predictions come from the Vesuvius Challenge. See [data attribution and licenses](NOTICE.md).
