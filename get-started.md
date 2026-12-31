# Try the patch on PHercParis4

The example uses **25,077,832 bytes in 35 public objects** and one tracing worker. It is a quick way to check a build against a known output. For timing and geometry on the larger region, use the [64-tile experiment](reproduction/region/REPLAY.md).

## Check the example inputs

From this repository's root, use Python 3.11 or newer. The first command prints the download size, location and expected result. The second fetches just the listed CT, prediction and metadata objects after you have reviewed the [data terms](https://scrollprize.org/data#licenses). It checks file sizes and SHA-256 digests before writing a local trace configuration.

```bash
python -B example.py
DEMO=$(mktemp -d)
python -B example.py --fetch --out "$DEMO"
```

To use existing files, replace `--fetch` with `--cache /absolute/path/to/input` where the input folder contains `ct.zarr` and `original`. Set `DEMO` outside this repository and keep the same shell for the remaining steps.

## Build the two versions

Use a Linux development environment with the Python dependencies of the [upstream launcher](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/volume-cartographer/scripts/run_fiber_stream_volume.py). Point `VILLA` at an unmodified checkout of that revision. Point `REFERENCE_BUILD` and `PATCHED_BUILD` at two distinct build directories already configured from this checkout with the same options and `VC_BUILD_PYTHON=ON`. All paths should be absolute. This example modifies the checkout after building the reference. Use a dedicated copy.

```bash
(
  set -eu
  test "$(git -C "$VILLA" rev-parse HEAD)" = 521da2e0150349d3cbff46c549b5cec9ed479a37
  test -z "$(git -C "$VILLA" status --porcelain --untracked-files=no)"
  test "$(realpath "$REFERENCE_BUILD")" != "$(realpath "$PATCHED_BUILD")"
  PATCH="$PWD/reproduction/capped/with-tests.patch"
  git -C "$VILLA" apply --check "$PATCH"
  cmake --build "$REFERENCE_BUILD" --target vc_volume vc_fiber_trace
  git -C "$VILLA" apply "$PATCH"
  cmake --build "$PATCHED_BUILD" --target vc_volume vc_fiber_trace
)
```

Continue only after both builds succeed. Each build directory should contain the `volume` and `fiber_trace` extensions under `python/vc`. The commands above illustrate integration into a configured build. The measurements here used [isolated native builds](reproduction/block/REPLAY.md).

## Compare both builds against the recorded output

```bash
python -B reproduction/region/compare_builds.py \
  --villa "$VILLA" --reference "$REFERENCE_BUILD" --patched "$PATCHED_BUILD" \
  --config "$DEMO/trace.json" --out "$DEMO/results" --require-equal
python -B example.py --check "$DEMO/results/report.json"
```

The first command runs the upstream launcher four times, swapping build order. It checks completion and compares the four compressed pages. The second compares each against the [recorded example](example.json). Expect 34 seed candidates, 14 completed pairs and 8 retained pieces in a single tile. Library versions, compression and floating-point arithmetic can affect exact bytes. If even the reference differs from the archived result, check the pinned revision, local reads and build environment before interpreting a difference.

## Try a region of your own

Use the same comparison command with your own complete local configuration and a fresh output path. Provide explicit tile keys and a travel box. For multiple workers omit `--require-equal` and compare changes against repeated runs of each build. The simple comparison reports timing and page identities. The [full replay](reproduction/region/REPLAY.md) also checks native reads, page geometry and the downstream wgraph importer.
