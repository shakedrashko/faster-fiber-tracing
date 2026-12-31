# Replaying the scheduling check

This addendum tests the same compiled extended module (D) in the full search used in [the public tracing example](https://github.com/ScrollPrize/villa/blob/521da2e0150349d3cbff46c549b5cec9ed479a37/vesuvius/docs/examples/wgraph_unwrap_pipeline/trace.json). It changes the number of tracing threads and associated active-fiber limit while keeping a two-core CPU quota. The [protocol](PLAN.md) records the smaller central seed sample, the previously used travel box and the timing and geometry checks.

## Verify recorded results

Run from the extracted archive. The summary includes the paired ratios from both orders. A successful check means that the arithmetic agrees with the records. The separate `meets_criteria` field describes the outcome.

```sh
python -B scale/trial.py check
python -B scale/distances.py check
```

## Make a fresh comparison

Start with the [connected input and paired build](../block/REPLAY.md). Complete the [extension build and bridge test](../capped/REPLAY.md) through the new lab's `capped/bridge.json`. Keep the same environment and a 2-core quota for comparison with this experiment. The original lab used 5 GiB of memory as its limit. From Bash, with LAB and PACKAGE defined as in that guide, run the following.

```sh
cd "$LAB"
mkdir scale
cp "$PACKAGE/capped/connected.py" capped/
cp "$PACKAGE/scale/"{trial.py,distances.py,PLAN.md} scale/
nice -n 19 python -B -u scale/trial.py run
python -B scale/distances.py run
python -B scale/trial.py check
python -B scale/distances.py check
```

The timing and geometry records are written to `scale/trial.json` and `scale/distances.json`. A new lab produces new module fingerprints and may give different seed schedules. The file signatures apply to the supplied records. The sample contains eight small seed tiles on previously checked inputs, and `crossing` in the raw timing record refers to the original 512-voxel grid. Check `peak_active_fibers` to tell how much of the configured capacity was reached.
