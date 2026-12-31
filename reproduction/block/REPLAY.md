# Replaying the connected Paris 4 experiment

Start with the package extracted into an immutable directory. Use Python 3.10 or newer with assertions enabled to check the archived evidence. A new trace requires a Linux native build and the pinned Python packages. The original runs used a local cache, two CPU cores and no GPU. Use a new absolute path for LAB, outside the source tree and the extracted package, on a local filesystem. Allow room for both builds, the inputs (1,409,745,792 bytes) and the output. Avoid spaces in build paths.

## Offline review

Set PACKAGE to the absolute path of the extracted directory.

```sh
cd "$PACKAGE"
python -B verify_bundle.py
python -B block/review.py
```

The first command checks the file inventory and recorded hashes, the previous results, the targeted test record and nine changes to the block data that must be rejected. The second prints the time ratios, geometric differences, import counts and outcome against [the plan](PLAN.md). The archive contains the measurements and recorded pairwise distances. Recomputing those distances from the original traces requires running the experiment. No input data or executable binaries are included.

## Build

Read the dependency and reader build sections of [the single-worker replay](../sheetnormal/REPLAY.md). Use a clean full checkout of [villa at 521da2e0](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37) and [vc-delta3d at 42724812](https://github.com/ScrollPrize/vc-delta3d/tree/427248122a088bad7d5b1209ea55c311de3378bb). Set VILLA and DELTA to their absolute paths. Build vc_reader as described there into the separate absolute path READER. Make the matching vc_reader and vc_object_store bindings importable in the active Python environment. Install the dependencies for the pinned vesuvius, lasagna and wgraph modules, NumPy, SciPy, msgpack, numcodecs, threadpoolctl and nanobind. The local build used GCC, GNU ld and Ninja. The link checker relies on these tools, on the GCC driver and on a reproducible link. Use LF source checkouts.

```sh
export WORK="$LAB/sheetnormal/work"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$VILLA/vesuvius/src:$VILLA${PYTHONPATH:+:$PYTHONPATH}"
python -B "$PACKAGE/block/prepare.py" --stage "$LAB" --villa "$VILLA"
cd "$LAB"
python -B sheetnormal/code/replay.py build --work "$WORK" --villa "$VILLA" \
    --reader "$READER" --delta "$DELTA"
cmake -S entrypoint -B entrypoint/build -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DPython_EXECUTABLE="$(command -v python)" \
    -DAPIS="$VILLA" -DVILLA="$VILLA" -DREADER="$READER" -DDELTA="$DELTA" \
    -DSHADOW="$WORK/patched"
cmake --build entrypoint/build --parallel 1
python -B block/linkcheck.py
```

The build produces two fiber_trace extensions and a common volume extension. The last step first verifies that relinking each original library reproduces its bytes, then relinks separate copies with open and open64 wrappers. The trace command uses those copies for every method, so the reported times include recording the observed local block reads. The wrappers cover the instrumented native calls only. The single-worker native timing controls in [the other report](../SEVEN.md) use separate uninstrumented timing binaries.

## Inputs

The [data conditions](https://scrollprize.org/data) apply. The block uses the Paris 4 acquisition 20260411134726 and predictions 20261018133330, with the paper normal in channels 4 and 5. The exact objects are pinned in [guard.json](guard.json). In LAB, run the following once to use the public objects.

```sh
python -B block/prepare.py --fetch
```

For an offline copy, replace `--fetch` with `--cache "$CACHE"` where CACHE contains original/ and ct.zarr/. Repeat the cache argument for multiple partial directories. Run `python -B block/prepare.py` with no arguments to verify the staged data. The local verification uses cached inputs. [PAD.md](PAD.md), [TAIL.md](TAIL.md) and [GUARD.md](GUARD.md) describe the three smaller input sets discarded during support discovery. Retain the final manifest as a unit. A missing requested block invalidates the affected comparison.

## Timed run and analysis

```sh
cd "$LAB"
python -B -u block/launch.py two
python -B -u block/evaluate.py
python -B block/review.py
```

The four commands in a pass run in sequence. The second pass reverses them. Use a fresh lab for independent repetitions. An intact finished job is reused if the launcher is restarted. An incomplete launch without a completion stamp requires a new output tree. The experiment uses the upstream launcher with the common example cache correction. All eight seed tiles have 512 base voxels per side. The search box is restricted to their union. The search allows up to 64,000 voxels of travel per direction, with two workers, 20 active fibers and the example's eight seed workers. The reference and bounded searches share the same configuration. Both other controls use the reference code with lazy lookahead, either uncapped with a window of 64 or capped at 32 parents with a window of 24.

Evaluation reads and checks the 64 pages and their recorded hashes, runs the upstream wgraph import, checks the decoded records and recomputes the path and crossing statistics. For import only it copies the launch metadata and replaces the local CT locator with the verified public URI for this acquisition. The importer needs that identity to resolve the scan. The tile bytes and the measured output directory stay intact. The result is in `block/results.json`. The figure is optional and requires Pillow and a supported font such as DejaVu Sans.

```sh
python -B block/plot.py
```

The two-worker scheduler can produce different traces on repeated runs of the same binary. Compare all repetitions, including the reference against itself. The measurements characterize this box and the tested hardware. They do not measure downstream text recovery or whole-scroll time.
