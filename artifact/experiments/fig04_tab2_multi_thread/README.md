# Fig. 4 and Table 2 (Findings 5-6): 16-threaded lookup and worst-case insert

**Claim.** With 16 threads the lookup picture is the same as single-threaded, with larger gaps. B+tree-OLC and ART-OLC scale in their worst insert case, while ALEX-OLC and SALI do not, on some datasets dropping to or below the single-threaded worst cases of Table 1.

**What to look at.** The same ordering as Fig. 3; B+tree-OLC / ART-OLC worst-insert cells far above the single-threaded ones on every dataset, ALEX-OLC (Linear, Face) and SALI cells at the single-threaded level.

**How to check your runs.** On Linear, ALEX-OLC's slowest 16-thread insert is below ALEX's slowest single-threaded insert (run `fig03_tab1_single_thread` too) and far below B+tree-OLC's.

| | command | time |
| --- | --- | --- |
| subset | `bash artifact/experiments/fig04_tab2_multi_thread/run.sh` | claims tier, ~5 min |
| full grid | `bash artifact/experiments/fig04_tab2_multi_thread/run.sh --full` | test_ro_thp_multi_thread, ~13 h |
| released data only | `bash artifact/experiments/fig04_tab2_multi_thread/run.sh --plots-only` | ~1 min |

The 16-threaded cases run on 16 physical cores of one NUMA node, with memory bound to
the same node (the scripts set this up; see "CPU and NUMA binding" in
[`artifact/README.md`](../../README.md)). Cross-socket effects are excluded,
so the fluctuation comes from the index and the workload.

Results: `multi_thread_thp.csv`, `multi_thread_fail_case.log` in `artifact/results/`.
Figures: `multi_thread_overall_thp.pdf` in `artifact/figures/paper/` (released
data) and `artifact/figures/results/` (your runs); Table 2 in `artifact/SUMMARY.md`.

Table 2's SALI and FINEdex cells have a "your result" only after
`--tier extended` (their extremes; FINEdex mostly crashes, as in the paper) or
`--full`; the default subset leaves them `-`.

## DyTIS lookup

The released `conf_rel` CSV lacks DyTIS rows for Fig. 4. The original figure
shows one point each on Linear, Covid and OSM, and a timeout on Face.
The available CSV cannot establish the construction parameters of those points.
We provide a separately verifiable full-build experiment (suite 10):
the DyTIS adapter inserts all 200M keys serially, followed by 16 concurrent
lookup workers. The pinned implementation does not synchronize concurrent
insertions. We therefore exclude partial builds with parallel writes and
do not report a DyTIS insert baseline or a synthetic timeout.

The full grid and extended tier include these four cases. To supplement an
earlier run, keep the original results mount and run from the repository root:

```bash
bash artifact/experiments/fig04_tab2_multi_thread/run_dytis.sh osm
# Or attempt all four datasets, resuming from the previous command:
bash artifact/experiments/fig04_tab2_multi_thread/run_dytis.sh
```

Use the same Docker mounts as for the subset, with an updated image.
The runner uses a 30-minute benchmark timeout per dataset. Check
`artifact/results/dytis/status.json` and `logs/` for actual outcomes.
No released throughput is available for time estimation, so disregard the
zero operation estimate. Completed attempts including timeouts are cached.
Use a fresh ROBIN_RESULTS directory to start over.

The script writes a **copy** of the combined measurements to
`artifact/results/dytis/combined/multi_thread_thp.csv` and draws the PDF in
a new `figures.*/` directory there. It also works without a prior CSV.
Only completed lookup points are added. The original results, failure logs,
and paper reference data remain untouched. A full-build line uses the same
index's measurement even if that index has no baseline. Shading requires a
measured baseline.

Only datasets selected for a new run need to be present. Successful lookups
accumulate across invocations. When none of the requested datasets has a
successful lookup, the command exits nonzero even if another dataset was
previously measured. A partial run names missing datasets on stderr.
