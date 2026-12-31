# Faster existing configurations in the larger regions

Use exactly the two native 512 tile inputs from the short workload, with the same binaries. Freeze the standard single-worker run, pages and counters. Compare the candidate, the candidate with a 24 voxel window, public lazy search without a cap, public lazy search with a parent limit of 32 or 64, and public lazy search at 32 with a 24 voxel window. No other changes. At each location, collect one file-access probe per method and two timed trials in opposite order. Use every case and both repeats. Probe and timing runs must agree. Include page and counter comparisons to the frozen reference for each variant.

A faster alternative which reproduces both reference pages and counters is a direct comparison. Treat a different output as a separate speed versus quality decision. Avoid drawing quality conclusions from changes in the bytes. Two regions are not representative of a complete scroll.
