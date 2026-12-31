# Reproduce a paired CPU run

Use a clean checkout of [ScrollPrize/villa at 521da2e0](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37) and [vc-delta3d at 42724812](https://github.com/ScrollPrize/vc-delta3d/tree/427248122a088bad7d5b1209ea55c311de3378bb). The source tree needs vc_reader, vc_object_store and the volume-cartographer core headers, sources and tests. The runner checks the revision, compares the relevant files with their original hashes, applies the two patches to isolated copies and checks the changed files. The directory in WORK must be outside the source and package trees. Use an empty directory for a new build. Use a Linux machine with enough free memory for a C++23 build and the chosen workload.

## Read the saved record

Run these commands from the extracted folder. Python 3.10 or newer works for this part. For the native experiment, Python 3.14 was used locally.

```sh
python -B check.py
python -B verify.py
python -B verify.py --json
python -B crosscheck.py --full
```

The first command compares the file inventory with SHA256SUMS, checks the original records against the stored summary, and runs ten tests including changes to page hashes, counters, input keys, workload, run order and instrumentation times. The second prints the per-profile timings. The third exposes individual repeats. The last one compares the saved Python launches to all native results and tests eight altered records. These are consistency checks of the recorded evidence. Recompute the underlying data by following the instructions below.

## Build the reader

The local environment used Ubuntu 26.04, GCC 15.2, glibc 2.43, CMake 3.28 or newer, Ninja, Git, Python, nanobind, NumPy, GNU ld with --wrap support, and the distribution development packages for Blosc, Blosc2, Boost, concurrentqueue, curl, lz4, OpenCV, sqlite3, JPEG, PNG, TIFF, zstd, zlib, SSL, xxhash and nlohmann-json. Use a Python environment with the dependencies required by the pinned reader. Prepare VILLA and DELTA as absolute checkout paths, READER as a separate static build directory and WORK as the absolute test directory.

```sh
    cmake -S "$VILLA/vc_reader" -B "$READER" -G Ninja -DCMAKE_BUILD_TYPE=Release \
        -DPython_EXECUTABLE="$(command -v python)" \
        -DVC_READER_ENABLE_CUDA=OFF -DVC_READER_SHARED_READER=OFF -DVC_READER_BUILD_C_API=OFF \
        -DVC_READER_BUILD_PYTHON=ON -DFETCHCONTENT_SOURCE_DIR_VC_DELTA3D="$DELTA" \
        -DFETCHCONTENT_FULLY_DISCONNECTED=ON
    cmake --build "$READER" --parallel 1
    python -B code/replay.py build --work "$WORK" --villa "$VILLA" --reader "$READER" --delta "$DELTA"
```

The native build reuses an existing static vc_reader and builds the paired tracing binaries in WORK/release. The paired runner itself uses only the Python standard library. If changing the patches, use a separate tree with updated provenance and checksums. The supplied script deliberately refuses different source files.

## Prepare input

The [data catalog](https://scrollprize.org/data_browser/PHercParis4) and [data conditions](https://scrollprize.org/data) apply. The public CT scan is 20260411134726, level 2. The six-channel Lasagna predictions use 20261018133330 on the same acquisition. The exact remote paths and signatures are in code/source.json, code/cases.json and code/ct-files.json, plus code/extended.json and code/extra.json for the larger cases. Additional input support found by instrumented runs is pinned in code/supplemental.json. The predictions are read as inputs. Both builds bind sheet_nx and sheet_ny in slots 4 and 5 using fiberSheetNormalDataset, and check the two indices explicitly. Slots 1 and 2 carry fiber directions. This procedure runs no model training.

```sh
python -B code/replay.py verify --work "$WORK"
python -B code/replay.py inputs --work "$WORK" --profile small --fetch
```

The second command contacts the data host to fetch only the listed objects. Alternatively use `--cache "$CACHE"` in place of `--fetch` with a verified local directory containing original/ and ct.zarr/. The clean local experiment used the cache route. The --fetch path is included for reproducibility. The runner requires every declared byte count and SHA-256, and checks that the resulting destination stores do not contain extra objects. Prepare each requested profile once. The runner uses separate input directories, including overlaps.

| Profile | Files | Compressed and metadata bytes | Seed tile edge | Travel limit per direction | Active fibers | Sites |
|:--|--:|--:|--:|--:|--:|:--|
| small | 302 | 228,505,581 | 128 | 240 | 8 | east, west, north, south |
| short | 500 | 379,986,905 | 512 | 384 | 8 | east, north |
| long | 921 | 718,413,890 | 512 | 64,000 | 10 | east |

The distances are in base voxels. A seed tile restricts the origin of the traces. A separate box bounds the search. The short and long east tiles share their seed region. The small and short sites also overlap. Treat them as a change of scale or configuration on a single scroll.

## Run the comparison

After preparing the inputs, the remaining steps are offline. Define a convenience function in a Linux shell.

```sh
paired_trace() {
    python -B code/replay.py run --work "$WORK" --villa "$VILLA" --reader "$READER" --delta "$DELTA" "$@"
}
paired_trace --profile small --repeats 2 --scheduler --controls
```

For a basic check use `paired_trace --profile small --sites east`. For the other workloads, first run the inputs command with the desired profile. The commands below select the remaining comparisons.

```sh
paired_trace --profile short --repeats 2 --scheduler
paired_trace --profile long
```

The last line of each successful run names the observations file. Set OBS to that absolute file path. This command now reopens the native outputs in their original directories, including the compressed pages, per-call summaries, checked geometry and input probes.

```sh
python -B verify.py "$OBS"
```

Each site starts with an instrumented candidate run and a separate instrumented reference run. The linker wraps read-only open and open64 requests for local, numbered blocks of the two Zarr inputs. The instrumentation reports the successfully opened keys and rejects missing or undeclared requests on those calls. This checks the sparse fixture as observed in this build. The timing binaries do not contain those wrappers. Measurements are taken with a populated local cache. Repeat order reverses both between cycles and between sites. Controls use one measurement each, after the main measurements. The scripts record CPU time, wall time inside the native stream, and elapsed time of the entire process separately.

During package assembly the [Paris 4 trace template](code/paris4-trace.template.txt) was checked against the 41 fields transcribed in code/native_run.cpp. The driver uses these compiled settings. The direction-preservation flag absent from the binding starts at its native default. The stream can enable it internally. The evaluator uses one seed worker and one open tile at a time, an admission batch of 16, reverse consistency, a policy grid of 8, a decision distance of 64 and local CT. The long east test keeps the public z interval of 19,000 through 21,000 and narrows x and y. A limit of 64,000 does not imply that a trace reached that distance. Run configuration, tile coordinates, CPU and platform details are retained in each report.

## Recreate the comparison images

Install NumPy, Pillow, msgpack and numcodecs in the analysis environment and make a supported font, such as DejaVu Sans, available. Choose an unused PNG path. Both panels decode the files from the corresponding native runs, check geometry and plot the first timed pair. Bars show the average of the timed repetitions at that site.

```sh
python -B draw.py "$OBS" --out "$WORK/paired.png"
```

## Check downstream compatibility

Use the pinned villa Python packages and their dependencies, including vc_reader, vc_object_store, vesuvius, lasagna, NumPy, SciPy, PyTorch, Numba, numcodecs, msgpack and threadpoolctl. Set PYTHONPATH to include the pinned source directories. A complete source checkout is the easiest way to get the transitive imports. The test uses the upstream import stage and reads back the fiber catalog. It needs no network, model weights or GPU. Set DEST to a new local directory. The optional pytest step runs the project's two importer tests.

```sh
export PYTHONPATH="$VILLA/vesuvius/src:$VILLA${PYTHONPATH:+:$PYTHONPATH}"
python -B -m pytest -q "$VILLA/vesuvius/tests/test_fiber_stream_import.py"
python -B import_check.py "$(dirname "$OBS")" --output "$DEST"
```

The C++ harness bypasses the Python launcher that normally creates run.json. The compatibility check writes a distinct, import-only manifest using the public CT locator and a deterministic test identity in a fresh directory. It copies the measured summary and one unaltered page per site and build, then calls the same [wgraph import stage](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/vesuvius/src/vesuvius/wgraph.py) used by the pipeline. It reads the resulting vcobj store and compares every fiber identifier, coordinate, link, endpoint reason, seed, seed direction and fiber attribute against the original page. It also checks the volume identifier and scale. A new store has its own database identity. The comparison concerns the decoded records. These test directories are unsuitable for resuming a production run.


## Run the upstream command and bindings

Start in the extracted folder after building the native binaries and preparing each named fixture. Use the same reader and the pinned Python packages from the downstream check. Install msgpack and make the vc_reader Python bindings and the pinned villa packages importable. Use a clean output directory per launch. The local comparison used a common build of the volume extension and separate reference and candidate builds of the fiber_trace extension, with the same Python launcher and configuration. Their source files are pinned in entrypoint/source.json. The replay command creates the patched sources in "$WORK/patched". The assembler checks those sources against code/patch.json at build time.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$VILLA/vesuvius/src:$VILLA${PYTHONPATH:+:$PYTHONPATH}"
cmake -S entrypoint -B "$WORK/bindings" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DPython_EXECUTABLE="$(command -v python)" \
    -DAPIS="$VILLA" -DVILLA="$VILLA" -DREADER="$READER" -DDELTA="$DELTA" \
    -DSHADOW="$WORK/patched"
cmake --build "$WORK/bindings" --parallel 1
paired_launcher() {
    python -B entrypoint/compare_cli.py --source "$VILLA" --replay "$PWD" \
        --pin entrypoint/source.json --work "$WORK" \
        --reference "$WORK/bindings/reference" --candidate "$WORK/bindings/candidate" \
        --profile "$1" --repeats "$2" --out "$WORK/launch-$1"
}
paired_launcher small 2
paired_launcher short 2
paired_launcher long 1
```

For one site only, use --sites east on the comparison command. The wrapper loads and authenticates the inputs and modules, prepares the same configuration for both builds, checks the observed effective options and alternates order across repeats and sites. The child process invokes volume-cartographer/scripts/run_fiber_stream_volume.py directly. Its elapsed time includes Python startup, data access, tracing, output and exit. Preparing the fixture, compiling and checking saved files are separate. The recorded comparisons are in entrypoint/reports. The new observations are in the launch directories under "$WORK". Compare their page hashes and counters on the same machine before comparing timings. Different compiler, CPU and library versions can change compressed bytes.

### Example configuration issue

In the upstream [example](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/vesuvius/docs/examples/wgraph_unwrap_pipeline/trace.json), the string "auto" reaches ft.configure_caches as memory_bytes. The pinned binding accepts an integer or None. This occurred on the first local invocation before tracing began. Both builds in the recorded comparison use a copy of the configuration with this key omitted, selecting the default. The two-line [example patch](entrypoint/examples.patch) makes the same edit to both upstream templates. It can be checked independently of the performance patch.

```sh
python -B entrypoint/verify_examples.py "$VILLA"
```

The check applies the changes in a temporary copy, verifies the source blob IDs and confirms that the two dictionaries change by exactly one entry each. It checks the full and slab templates. The recorded launches use the full template with explicit workload limits. The example patch is optional for this wrapper, which implements the omission itself.


## Neighboring tiles and speed options

After preparing the small input, building the binaries and recording the short comparison, run the following from the extracted directory. Use the native observations path of your own completed short run in `SHORT_OBSERVATIONS`. The two neighbor experiments differ only in the open tile limit and cover entirely separate timing runs from the one-tile tests. The control experiment uses its short reference for output identity. Run with one seed worker. Keep the same binaries throughout.

```sh
python -B neighbors.py run "$WORK" 1
python -B neighbors.py run "$WORK" 2
python -B controls.py run "$WORK" "$SHORT_OBSERVATIONS"
python -B stability.py
```

The last command audits the supplied records, verifies the standard build identities, checks the recorded trial orders and rejects deliberately corrupted copies in memory. The first three commands produce new results under `$WORK`. Inspect the new neighbors files individually with `python -B neighbors.py "$GROUP_FILE"` where `GROUP_FILE` points to a new `groups.json`. The control runner compares the new launches to the specified short native report before marking it complete. `python -B stability.py --json` prints the complete per-site statistics of the archived comparisons.

To inspect new neighbor pages, run `python -B decode_groups.py "$GROUP_FILE"` with NumPy, numcodecs and msgpack installed. The decoder verifies each file against the group's recorded hash before unpacking it. Its order-independent check is limited to unlinked segments. The original binary pages are not included.
