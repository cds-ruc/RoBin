# RoBin Artifact Evaluation

Artifact of the SIGMOD 2026 paper *Understanding Robustness Issues of
Updatable Learned Indexes: [Experiments & Analysis]*
([PACMMOD, DOI 10.1145/3749188](https://dl.acm.org/doi/abs/10.1145/3749188)),
prepared for the [SIGMOD ARI guidelines](https://reproducibility.sigmod.org/#Guidelines).
This guide is self-contained: it starts from an empty directory and every
command after the clone runs from the repository root.

* Repository: https://github.com/cds-ruc/RoBin
* Benchmark: `run.py` driving `./build/microbench` (C++17), with the compared
  indexes as git submodules from https://github.com/cds-ruc/IndexRepo.
* The paper's measurements: the repository's `conf_rel` branch. The scripts
  use them to redraw the paper's figures and as the comparison point for your
  runs. Nothing else in the checkout is a measurement; your runs fill
  `artifact/results/`.

**New experiments.** After setup, try the [quick custom sweep](#custom-experiments)
or [supplement Fig. 4 with DyTIS](experiments/fig04_tab2_multi_thread/README.md#dytis-lookup).
Both workflows preserve existing results.

## Docker (Linux x86-64)

The image includes a release benchmark, all index sources, the compiler and
libraries needed to rebuild for profiling, the pinned Python plotting packages,
and the `conf_rel` Git reference used by the existing artifact scripts. Datasets
are downloaded at runtime, not included in the image. This is a locally built
image; no registry download is required or provided here. Docker Engine (or
Docker Desktop/Colima) is required. From an empty directory, clone and build.
`docker build` takes the `conf_rel` branch, and the index sources vendored on
it, from a bundle of the clone; besides the base image, it downloads only
Ubuntu and PyPI packages:

```bash
git clone https://github.com/cds-ruc/RoBin.git
cd RoBin
git bundle create conf_rel.bundle origin/conf_rel   # from the clone, no download
docker build --platform linux/amd64 --build-arg BUILD_JOBS=2 -t robin:reproduce .
docker volume create robin-datasets
mkdir -p docker-output/{results,figures}

# Download and verify the full datasets once (~8 GB).
# A named volume preserves the dataset helper scripts bundled in the image.
docker run --rm --platform linux/amd64 \
  -v robin-datasets:/opt/robin/datasets \
  robin:reproduce bash artifact/data/fetch.sh

# Redraw the released figures; no datasets or NUMA permissions needed.
docker run --rm --platform linux/amd64 \
  -v "$PWD/docker-output:/output" \
  -v "$PWD/docker-output/results:/opt/robin/artifact/results" \
  -v "$PWD/docker-output/figures:/opt/robin/artifact/figures" \
  robin:reproduce bash -ec 'bash artifact/run_small.sh --plots-only; cp artifact/SUMMARY.md artifact/summary.json /output/'

# Run the subset and preserve measurements and figures on the host.
docker run --rm --platform linux/amd64 --cap-add=SYS_NICE \
  -v "$PWD/docker-output:/output" \
  -v robin-datasets:/opt/robin/datasets \
  -v "$PWD/docker-output/results:/opt/robin/artifact/results" \
  -v "$PWD/docker-output/figures:/opt/robin/artifact/figures" \
  robin:reproduce bash -ec 'bash artifact/run_small.sh; cp artifact/SUMMARY.md artifact/summary.json /output/'
```

No submodule step is needed: the build does not use the host's submodule
directories. A shallow or `--single-branch` clone lacks `origin/conf_rel`; add
it with `git fetch origin conf_rel:refs/remotes/origin/conf_rel` before
bundling. Where the default package sources are slow, add mirrors to
`docker build` (`APT_MIRROR` is a host serving `/ubuntu` over HTTP):

```bash
docker build --platform linux/amd64 --build-arg BUILD_JOBS=2 \
  --build-arg APT_MIRROR=mirrors.tuna.tsinghua.edu.cn \
  --build-arg PIP_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple \
  -t robin:reproduce .
```

For Section 5, replace `bash artifact/run_small.sh` inside the last command
with `bash artifact/experiments/fig10_15_root_cause/run.sh`; for the full set,
use `bash artifact/run_all.sh`. Keep the same mounts and NUMA options.
Section 5 alone produces profiling logs and figures, not a new summary, so
omit the `cp` command for that invocation. Profiling rebuilds inside the
container and restores the release build afterwards. `BUILD_JOBS` also limits
those rebuilds; override with `docker run -e BUILD_JOBS=4 ...` if desired. To
reuse datasets already on the host, see
[Reusing a host dataset directory](#reusing-a-host-dataset-directory). Do not
mount the whole checkout over `/opt/robin`, which would hide the image's
compiled binary and Git reference.

After the container exits, `docker-output/SUMMARY.md` and `summary.json` retain
the claim verdicts and Tables 1-2; `docker-output/results/` retains measurements,
`status.json` and profiling logs; `docker-output/figures/` retains PDFs and their
manifests. Rerunning with these same mounts reuses the saved results. Dataset
files remain in `robin-datasets`. The image retains its bundled release binary
and reference Git data; container-local rebuilds are discarded with `--rm`.

`--cap-add=SYS_NICE` lets `numactl --membind` work under Docker's default
seccomp profile; no seccomp override is needed.
Do not restrict the container's CPU set: the scripts select cores using the
host topology. The hardware requirements below still apply. ARM hosts may use
amd64 emulation for functional checks, but not for paper performance numbers.
The image requires an x86-64-v3 CPU (including AVX2, BMI and POPCNT, used by
the index implementations). It compiles with `ROBIN_ARCH=x86-64-v3` rather
than the build machine's `-march=native`; native builds keep their current
default. This improves image portability but can change absolute throughput.

### Reusing a host dataset directory

Datasets already on the host can replace the named volume. Mount the directory
read-only at exactly `/opt/robin/datasets` (`run.py` opens `datasets/<name>`
relative to `/opt/robin`) and skip `artifact/data/fetch.sh`, which writes there:

```bash
docker run --rm --platform linux/amd64 --cap-add=SYS_NICE \
  -v /path/to/datasets:/opt/robin/datasets:ro \
  -v "$PWD/docker-output:/output" \
  -v "$PWD/docker-output/results:/opt/robin/artifact/results" \
  -v "$PWD/docker-output/figures:/opt/robin/artifact/figures" \
  robin:reproduce bash -ec 'bash artifact/run_small.sh; cp artifact/SUMMARY.md artifact/summary.json /output/'
```

The directory must hold `linear`, `covid`, `fb-1` and `osm`; otherwise the run
stops with `missing datasets: ... - run: bash artifact/data/fetch.sh`. If it also
holds `fb`, `bash artifact/data/fetch.sh --verify-only` checks all five against
`artifact/data/SHA256SUMS` through the same read-only mount.

### Tiny functional smoke test

This creates a separate 10,000-key linear dataset, bulkloads 5,000 keys into
ALEX, inserts the remaining keys and reads them back through `run.py`. It does
not run the paper's fixed-size case grid and must not replace the full datasets:

Do not mount `robin-datasets` or a host dataset directory for this smoke test:
it overwrites `datasets/linear` and would truncate the verified full dataset.

```bash
docker run --rm -i --platform linux/amd64 --cap-add=SYS_NICE \
  robin:reproduce bash -e <<'SH'
python3 - <<'PY'
import struct
with open('datasets/linear', 'wb') as f:
    f.write(struct.pack('<Q', 10_000))
    f.write(struct.pack('<10000Q', *range(1, 10_001)))
PY
python3 run.py --index alex --dataset linear --concurrency 1 \
  --sampling_method uniform --insert_pattern sorted --bulkload_size 5000 \
  --dataset_size 10000 --table_size 10000 --output_path /tmp/smoke.csv
python3 - <<'PY'
import csv
with open('/tmp/smoke.csv') as f:
    rows = list(csv.DictReader(f))
assert {row['measurement_phase'] for row in rows} == {'insert', 'lookup'}
assert all(int(row['init_table_size']) == 5000 and float(row['throughput']) > 0
           for row in rows)
print('PASS: insert and lookup CSV records')
PY
SH
```

Expected benchmark counters: `success_insert: 5000` in the insert phase and
`success_read: 10000` in the lookup phase.

Validated on an x86-64 host with two NUMA nodes (2x Xeon Gold 5220), from a
fresh clone with the steps above and the mirror example: `docker build --no-cache`;
the above workload on ALEX, PGM, B+tree, LIPP and Masstree; a profiling rebuild
with both profiling flags, the workload on ALEX and LIPP, and the release
rebuild afterwards; `--plots-only` produced the 11 paper PDFs and reported
`reference claims: 31/31 within tolerance (2 informational), 0 mismatch`.
With a host dataset directory mounted read-only, `fetch.sh --verify-only`
matched all five checksums, and one full-scale case (`fig03_tab1_single_thread`,
ALEX on covid, bound to NUMA node 0) completed. The dataset download and the
paper-scale experiments were not run in this check.


## Custom experiments

Run from the repository root after building the release binary and fetching
the datasets. For Docker, use the subset command above with the same mounts
and replace everything after `robin:reproduce` with one command below.
Rebuild the local image from this revision if it predates these scripts.

```bash
# Quick example: ALEX and LIPP, first 2M Linear keys, 1M initially loaded.
bash artifact/run_custom.sh

# Compare eight combinations without editing source files.
bash artifact/run_custom.sh --indexes alex lipp --datasets linear \
  --sampling uniform segmented --insert sorted shuffled --repeat 2

# Preview a full-size SALI sweep. Remove --dry-run to measure it.
bash artifact/run_custom.sh --indexes sali --datasets osm --threads 4 8 16 \
  --dataset-size 200000000 --bulkload-sizes 10000000 100000000 --dry-run
```

The default uses one thread, uniform sampling and shuffled inserts. The quick
example tests the workflow only. Smaller inputs change tree shape and cannot
validate full-scale claims. Use `--help` for all choices. Each list contributes
one dimension of the Cartesian product. A full build has no insert phase and
zero initial keys need no sampling, so redundant variants are skipped.
Choose a concurrent index for multiple threads. Set `numanode` as for the
standard experiments.

Each invocation writes a new `artifact/results/custom-*/` directory with
`config.json`, raw CSVs and logs by zero-based configuration and repetition,
and `summary.csv` with successful lookup counts, mean Mops/s, sample standard
deviation (when available) and per-attempt status. A failed or missing lookup
returns a nonzero exit code after the remaining cases finish. The benchmark
timeout is 1800 seconds per attempt. Malformed lookup records and measurements
whose actual table or initial size differs from the request are marked as
failures and excluded from the mean. Check the raw CSV for actual sizes.

## At a glance

**Key results.** Figures 3-17 and Tables 1-2 (Findings 1-12, Sections 5 and
6). Figures 1 (design diagram) and 2 (dataset CDFs) are descriptive and back
no claim. §1 maps every key result to its experiment directory.

**Software.** Linux x86-64 (developed on Ubuntu 22.04), `git`, `bash`,
Python ≥ 3.11 with `pip`. To build and run cases also: CMake ≥ 3.14, GCC
11.4.0 to 13 as `/usr/bin/gcc` and `/usr/bin/g++` (`CMakeLists.txt` uses those
paths and stops on an older GCC; the paper used 11.4.0, the Docker image 13.3),
`apt` for the libraries `build.sh` installs, `wget` and `sha256sum` for the
datasets, and optionally `numactl`. GCC 15 fails to compile the FINEdex and
XIndex sources; on a system with GCC 15, use the Docker image.

**Setup.**

Choose either the [Docker workflow](#docker-linux-x86-64) above or the native
setup below; container users do not need to install the benchmark or Python
dependencies on the host. Both use the same experiment entry points and data.

```bash
# 1. clone the repository (every entry point)
git clone https://github.com/cds-ruc/RoBin.git
cd RoBin

# 2. Python packages (every entry point)
pip install -r artifact/requirements.txt  # pandas, numpy, matplotlib, seaborn, pinned

# 3. build and datasets (entry points that run cases)
bash build.sh release                     # fetches the 15 index submodules, installs libtbb, libmkl,
                                          # libjemalloc, libboost with apt (run as root or preinstall
                                          # them), then builds ./build/microbench
bash artifact/data/fetch.sh               # the datasets (five files, 8.0 GB; the cases use linear, covid,
                                          # fb-1, osm; fb only builds fb-1), checksums verified
```

A full clone already includes the `conf_rel` branch, and the scripts read it
from there; there is nothing to download separately. A shallow (`--depth`)
or `--single-branch` clone lacks it; add it with
`git fetch origin conf_rel:refs/remotes/origin/conf_rel`. The index
submodules are needed only to build, so step 3 fetches them; cloning with
`--recursive` instead is equivalent.

**Entry points.** Every case loads all 200M keys, so the paper's full grid is
~150 h of single-core work. Pick one:

| command | what it reproduces | time | needs |
| --- | --- | --- | --- |
| `bash artifact/run_small.sh --plots-only` | the paper's figures (Fig. 3-9, 16, 17), Tables 1-2 and the headline number of each finding, recomputed from the released measurements | ~1 min | setup steps 1-2 |
| `bash artifact/run_small.sh` | subset: the key cases of every throughput, latency, space and mitigation claim (Fig. 3-9, 16, 17), at full scale, on your machine | ~4 h | setup steps 1-3, hardware below |
| `bash artifact/experiments/fig10_15_root_cause/run.sh` | Section 5 root-cause figures (Fig. 10-15) from an instrumented build; not part of `run_small.sh` | ~2-3 h | setup steps 1-3, hardware below |
| `bash artifact/run_small.sh --tier figures` | after the default subset: the reference cases (baseline, full build, bulkload 0) Fig. 5 and 6 draw and the Fig. 8 panels, on all four datasets | ~11 h | setup steps 1-3, hardware below |
| `bash artifact/run_all.sh` | full set: every grid of the paper and the Section 5 profiling | ~1 week | setup steps 1-3, hardware below |
| `bash artifact/experiments/<claim>/run.sh [--full]` | one claim, subset or full grid | §3 | setup steps 1-3, hardware below |

**Hardware.**
* Minimum: Linux x86-64, ≥ 16 physical cores on the NUMA node the runs bind to
  (17 to leave the node's first core to the OS, which the runs then skip), ≥ 48 GB
  RAM on that node for the default, `figures` and `core` tiers (their largest
  case is ALEX at ~37 GB), ~9 GB disk for the subset; ~25 GB for Section 5 and
  the full set, whose profiling logs take ~16 GB.
* Recommended: ≥ 64 GB RAM, needed for `--tier extended` and the full set
  (both include SALI at ~55 GB), 2 NUMA nodes with `numactl`, SMT
  (hyper-threading) off as in the paper.

**CPU and NUMA binding.** The scripts pin every case themselves; do not wrap
them in `taskset` or `numactl`. They bind to NUMA node 0; to use another
node, set it for the run, e.g. `numanode=1 bash artifact/run_small.sh`.
* `run_cases.py` and `reproduce.sh` pass `--taskset=1-N` to `run.py` for an
  N-thread case (N = 1 or 16).
* With `numactl` installed, `run.py` starts microbench under
  `numactl --cpunodebind=$numanode --membind=$numanode taskset -c <cpus>`.
  The CPUs are taken from that node, one logical CPU per physical core (SMT
  siblings are never paired), skipping the node's first core; when they
  differ from the request, run.py prints `taskset 1-N -> <cpus>`.
* Without `numactl`, run.py pins to N physical cores of the machine and binds
  no memory.
* A node with fewer than N physical cores falls back to SMT siblings and
  prints a `warning:`; the 16-thread numbers then differ from the paper's.

The 16-threaded cases (Fig. 4, 6, Table 2) therefore run on **one NUMA node**,
on 16 physical cores: all threads and all memory on the same socket. The study
measures how much each index fluctuates across workloads, so cross-socket
memory traffic and SMT sharing, which would add their own variance, are kept
out. These runs do not measure multi-socket scaling.

**Repetitions.** The paper averages repeated runs of each case (Section 3).
The subset runs each case once by default; `--repeat N` (`run_small.sh` and
every experiment `run.sh`) runs it N times and records the mean of the N runs,
at N times the cost. One run per case is enough for the trends: repeated runs
of the same case usually agree within a few percent, a few differ by more, and
averaging N runs narrows that.

**What success looks like.**
* `run_small.sh --plots-only` prints
  `reference claims: 31/31 within tolerance (2 informational), 0 mismatch`
  and ends with `=== produced ===`.
* `run_small.sh` (default subset) prints the same line, then
  `your results vs released, same cases: k/m within 20%`. That table is
  advisory: it compares single runs on another machine, and some rows (e.g.
  latency tails, which a single slow phase dominates) move by more than 20%;
  judge a claim by its trend (§1). A
  `MISSING` line means a claim's cases ran but gave no result; rerun them.
* Each case prints `[n/N] <case> (~eta, ~eta left)`, then
  `ok -> <result file> (+k records)` (with `--repeat N`: `+k records, mean of N runs`).
* `artifact/results/status.json` marks each case `ok`, apart from the
  crashes and timeouts listed below.

**Benign messages.**
* `binding with numa node: 0`, and compiler warnings from the index
  submodules during `build.sh`.
* `taskset 1-1 -> 2: physical cores of numa node 0, where memory is bound`:
  `run.py` moved the pinning onto one CPU per physical core of the bound node
  (see "CPU and NUMA binding").
* `RuntimeWarning: invalid value encountered in scalar divide` from
  `analysis_preload.ipynb` in results mode: a CDF of Fig. 16 whose cases you
  have not run (e.g. after `--datasets fb-1`, which has no ALEX uint64 case);
  that curve's label reads `nan`.
* `cell N: failed-case table skipped, *_fail_case.log not released` in
  `artifact/figures/paper/MANIFEST.md`: the paper's failed-case logs were not
  released, so those two notebook cells are skipped. The figures are
  unaffected, and your runs write the logs into `artifact/results/`.
* `cell N: not drawn yet, its cases are not in artifact/results` in
  `artifact/figures/results/MANIFEST.md`, for figures whose cases you have
  not run yet.
* In `--tier extended`, DyTIS, DILI and FINEdex cases recorded as `failed` or
  `timeout`. These crashes and timeouts are the paper's own result (Fig. 3/4
  captions, Table 1, Finding 6), not an artifact problem.
* In `--tier figures`, the four ALEX-OLC `<bulkload 0>` 16-thread latency
  cases (one per dataset) recorded as `timeout` after 30 minutes each: ALEX-OLC
  deadlocks when it starts from an empty index. This matches the paper's
  ALEX-OLC timeouts due to deadlocks (Section 4.2); the released data has no
  such row either, so Fig. 6 has no bulkload-0 line for ALEX-OLC.
* Covid/LIPP `<segmented, 2M, sorted>`, the slowest subset case, can reach
  run.py's 30-minute per-case limit on a slow machine. It is then recorded as
  `timeout`, with its finished phases kept.

**Disk.** The datasets are raw uint64 binaries, 1,600,000,008 bytes each, with
no decompression step: `covid`, `osm` and `fb` are downloaded, `linear` and
`fb-1` are generated. 8.0 GB in total, plus 45 MB for the build and a few MB
of results. Section 5 (`fig10_15_root_cause`, and `run_all.sh`) adds ~16 GB of
profiling logs in `artifact/results/profiling_log/`.

**Resuming.** Every step can be rerun:
* `artifact/data/fetch.sh` keeps complete dataset files, resumes an
  interrupted download, and deletes and fetches again a file whose checksum
  does not match.
* The subset runner skips every case recorded in
  `artifact/results/status.json`, so it resumes at the interrupted case.
* `run_all.sh` marks each finished grid in `artifact/results/.full/`; an
  interrupted grid runs again from its start.
* `fig10_15_root_cause/run.sh` always runs its ten cases from the start.

`--force` runs finished cases again.

**What depends on the hardware.** Absolute throughput and latency depend on
the hardware. Relative statements must hold on any machine, and those are
what the claims are:
- which index is faster;
- how far a worst case falls below its baseline;
- whether a parameter helps or hurts.

Space does not depend on the CPU. Suspect a real problem if:
- an ordering flips (e.g. LIPP's worst insert above B+tree's);
- a lookup with an outlier is not below the same lookup without it;
- a space value differs from the case's `reference` in `artifact/cases.json`
  by more than ~10%.

**Contact.**
* Yuanhui Luo (losk@ruc.edu.cn).
* Corresponding authors: Minhui Xie (xieminhui@ruc.edu.cn) and Yunpeng Chai
  (ypchai@ruc.edu.cn).
* Or open an issue at https://github.com/cds-ruc/RoBin.

## 1. Claims map

Throughput, latency and space change from machine to machine and from run to
run, so a reproduction is judged on the **trend** each figure shows, not on
its numbers: which index is above which, which configuration falls below its
baseline, which way a parameter moves the result. Each experiment directory's
`README.md` states the claim, what to look at in the figure and how to check
your runs.

| paper | experiment | trend the paper claims |
| --- | --- | --- |
| Fig. 3, Table 1 | [`fig03_tab1_single_thread`](experiments/fig03_tab1_single_thread/) | learned indexes fluctuate far more than B+tree and ART and are often slower than ART; except ALEX, their worst-case insert falls far below B+tree's |
| Fig. 4, Table 2 | [`fig04_tab2_multi_thread`](experiments/fig04_tab2_multi_thread/) | the same picture with 16 threads, larger gaps; ALEX-OLC and SALI do not scale in their worst insert case, B+tree-OLC and ART-OLC do |
| Fig. 5, 6 | [`fig05_06_tail_latency`](experiments/fig05_06_tail_latency/) | the worst insert tail latency of learned indexes is far above the traditional indexes', more so with 16 threads |
| Fig. 7 | [`fig07_space`](experiments/fig07_space/) | learned-index space varies widely; LIPP uses many times the data size; ALEX has an abnormal case on Face; SALI needs about twice LIPP's space |
| Fig. 8a-c | [`fig08_sensitivity`](experiments/fig08_sensitivity/) | one changed variable moves learned indexes a lot: ALEX reacts to the insert pattern, LIPP to bulkload size and sampling |
| Fig. 9 | [`fig09_out_of_bound`](experiments/fig09_out_of_bound/) | one outlier in the bulkload lowers ALEX's lookup in most cases (75%), and by half or more in about one in five (20%) |
| Fig. 10-15 | [`fig10_15_root_cause`](experiments/fig10_15_root_cause/) | overfitted root models, unbalanced trees, SMOs that do not fix the models, gap- and metadata-dominated space |
| Fig. 16 | [`fig16_data_augmentation`](experiments/fig16_data_augmentation/) | 1% augmented keys mostly help LIPP and can hurt ALEX |
| Fig. 17 | [`fig17_reconstruction`](experiments/fig17_reconstruction/) | with most of the data bulkloaded, LIPP beats ART and B+tree everywhere; ALEX needs more and still fails on hard datasets |

**Notation.** A case is written `<sampling, bulkload size, insert pattern>`,
e.g. `<uniform, 100M, shuffled>`, the paper's baseline:
- the index is built (bulkloaded) on 100M keys sampled uniformly from the
  200M-key dataset;
- the other 100M are then inserted in shuffled order;
- a lookup pass over all 200M keys follows.

`full` builds on the whole dataset and inserts nothing; `segmented` samples a
contiguous key range. The result files name these cases by
`test_suite`:

| `test_suite` | sampling | insert pattern |
| --- | --- | --- |
| 10 | full | none |
| 21 | uniform | sorted |
| 22 | uniform | shuffled |
| 41 | segmented | sorted |
| 42 | segmented | shuffled |

`preload_suite` 33 and 34 add 1% keys from the uint64 or the dataset key
space (Fig. 16).

## 2. Layout

```text
LICENSE                     MIT (the index submodules keep their own licenses)
reproduce.sh                every measurement grid of the paper (used by run_all.sh)
run.py, build.sh, src/      the benchmark
run_case_profiling.sh       the Section 5 profiling cases
artifact/
  README.md                 this guide
  requirements.txt          pinned Python packages
  run_small.sh              subset: key cases of every claim
  run_all.sh                full set: every grid + profiling
  data/
    fetch.sh, SHA256SUMS    datasets into datasets/, verified
    fetch_reference.sh      the released measurements into artifact/reference/
  experiments/<claim>/      one directory per paper result: README.md + run.sh
  plot/
    plot.py                 runs the paper's notebooks on reference/ or results/
    notebooks/              the paper's plotting notebooks (copies of result/, profiling_result/)
  lib/
    gen_cases.py            builds the case set (cases.json) from the released measurements
    run_cases.py            runs cases, one at a time, into results/
    analyze.py              recomputes the paper's quoted numbers and Tables 1-2 (SUMMARY.md)
    layout.py, common.sh    shared paths and shell steps
    vendor_submodules.sh    extracts the index sources from conf_rel: the Docker build, or natively when submodules cannot be fetched
generated by the scripts (not in git):
  artifact/reference/       the released measurements
  artifact/results/         your measurements
  artifact/figures/         paper/, results/, profiling/ (each with MANIFEST.md)
  artifact/cases.json       the case set
  artifact/SUMMARY.md       recomputed numbers and Tables 1-2 (+ summary.json)
```

**Results** are written under the file names the paper's notebooks read:
one file per measurement grid, never one file per run.

| file in `artifact/results/` | records |
| --- | --- |
| `single_thread_thp.csv`, `multi_thread_thp.csv` | lookup and insert throughput, with space |
| `single_thread_tail_lat.csv`, `multi_thread_tail_lat.csv` | 99.9th-percentile latency |
| `memory_consumption.csv` | space, derived from the two throughput files |
| `single_thread_thp.alex_oob.csv` | ALEX with one outlier in the bulkload |
| `single_thread_thp.alex_lipp_preload_1_100_{uint64,dataset}.csv` | bulkload with 1% augmented keys |
| `single_thread_thp.alex_lipp_extended.csv` | bulkload sizes outside the main grid (Fig. 17; the subset writes the 60% and 90% fractions) |
| `*_fail_case.log` | run.py's `Failed command:` lines |
| `status.json`, `logs/` | per-case status and stdout |

The subset runner appends each case to its file and replaces earlier records
of the same case on `--force`. The full set writes whole files. Both use the
same names, so the full set supersedes the subset.

**`artifact/SUMMARY.md`** is written by every entry point except
`fig10_15_root_cause/run.sh` (profiling only). It recomputes from
the released measurements the headline number of each finding (31 rows) plus
Tables 1 and 2, and compares them with the printed values; per-dataset
breakdowns and the Section 5 statistics, which need the full profiling logs,
are not recomputed. This checks the scripts; it is not a measurement of your
machine. Once `artifact/results/` holds your runs, it adds a table that
compares them with the released measurements of the same cases.

## 3. Running

**Subset.** `run_small.sh` runs the cases one at a time, each pinned to one
physical core (16 for 16-thread cases) of the NUMA node its memory is bound to
(see "CPU and NUMA binding" above). Concurrent cases slow each other down by
different amounts, so there is no parallel mode.

`artifact/lib/gen_cases.py` derives the cases from the released
measurements. The `core` and `extended` tiers take, for every (dataset,
index):
- the baseline `<uniform, 100M, shuffled>`;
- the full build `<full, 200M>`;
- the extremes each figure plots: the best and worst lookup case, the worst
  insert case, the worst 99.9th-latency case of lookup and of insert, and the
  largest space case.

To those it adds the one-variable sensitivity cases, the worst released
outlier pairs, the largest augmentation gain and loss, and for Section 6:
- Fig. 16: one case with both key spaces, ALEX `<uniform, 100M, shuffled>` on
  Linear, augmented with uint64 keys and with dataset keys;
- Fig. 17: on Linear (easy) and Face (hard), `<uniform, shuffled>`, LIPP at
  the 90% bulkload fraction and ALEX at 60% and 100%, the fractions the text
  names, plus the B+tree and ART cases its thresholds average over.

The default `claims` tier is a fixed slice of those (`claims_selection` in
`gen_cases.py`): per claim, a few (dataset, index) pairs, mostly all four
indexes on Linear plus the datasets the extreme cases come from, not every
pair. A configuration two experiments need is one case.

| experiment | default (`claims`) | `--tier figures` adds | `--full` runs (reproduce.sh) |
| --- | --- | --- | --- |
| `fig03_tab1_single_thread` | 28 runs, ~1 h | 10 runs, ~45 min | `test_ro_thp_single_thread`, 62 h |
| `fig04_tab2_multi_thread` | 14 runs, ~5 min | - | `test_ro_thp_multi_thread`, 13 h |
| `fig05_06_tail_latency` | 10 runs, ~50 min | 90 runs, ~6.5 h (2 h of it the four ALEX-OLC timeouts) | `test_ro_lat_{single,multi}_thread`, 37 h |
| `fig07_space` | 5 runs, ~10 min | - | both throughput grids, 75 h |
| `fig08_sensitivity` | 18 runs, ~20 min | 71 runs, ~5 h | `test_ro_thp_single_thread`, 62 h |
| `fig09_out_of_bound` | 9 runs, ~25 min | 2 runs, ~5 min | + `test_ro_thp_single_thread_extended_oob`, 4 h |
| `fig10_15_root_cause` | not in `run_small.sh`: run its `run.sh`, ~2-3 h | - | same |
| `fig16_data_augmentation` | 9 runs, ~25 min | - | + `test_ro_thp_single_thread_data_augmentation`, 25 h |
| `fig17_reconstruction` | 14 runs, ~25 min | - | + `test_ro_thp_single_thread_extended_bulksize`, 9 h |

The subset times are wall time, loading included. The `--full` times are
operations only, estimated from the paper's throughputs; loading the dataset
and bulkloading come on top. Experiments share grids: e.g.
`fig09_out_of_bound --full` reuses the single-threaded grid if
`fig03_tab1_single_thread --full` already ran it.

**`run_small.sh` options.**
* `--tier`:
  * `claims` (default): the cases above;
  * `figures`: the remaining cases Fig. 5, 6 and 8 plot on all datasets (run it after the default);
  * `core`: every extreme of B+tree, ART, ALEX, LIPP and their OLC variants;
  * `extended`: only the DyTIS, DILI, FINEdex and SALI extremes.
* `--experiments "..."` and `--datasets "..."` restrict the selection.
* `--repeat N` runs each case N times and records the mean (see "Repetitions").
* `--force` reruns finished cases.
* `--plots-only` runs nothing.

**Smoke test.** A reduced dataset exercises the build and the scripts only.
It is not evidence for any finding, because bulkload sizes and tree shapes
change with the scale.

```bash
python3 run.py --index=lipp --dataset=linear --concurrency=1 \
  --sampling_method=segmented --bulkload_size=1000000 --insert_pattern=sorted \
  --dataset_size=2000000 --table_size=2000000 --taskset=1-1 --output_path=/tmp/smoke.csv
```

`/tmp/smoke.csv` holds one `insert` and one `lookup` record. Add
`--out_of_bound_inject=True` or `--preload_suite=33` to exercise the Fig. 9 and
Fig. 16 paths.

## 4. Figures

There is one plotting implementation: the paper's notebooks in
`artifact/plot/notebooks/`. `artifact/plot/plot.py` stages their input files
in a scratch directory and runs their code cells there. The outputs carry the
file names of the paper's figures.

| mode | input | output |
| --- | --- | --- |
| `--mode paper` | `artifact/reference/` | `artifact/figures/paper/` |
| `--mode results` | `artifact/results/` only, no released row mixed in | `artifact/figures/results/`, each PDF stamped with the configurations and datasets it was drawn from |
| `--mode profiling` | `artifact/results/profiling_log/` | `artifact/figures/profiling/` |

Each output directory gets a `MANIFEST.md` listing what each notebook drew.
An experiment's `run.sh` writes `MANIFEST.<experiment>.md` instead, except
`fig10_15_root_cause/run.sh`, which writes `artifact/figures/profiling/MANIFEST.md`.

| paper | file | notebook |
| --- | --- | --- |
| Fig. 3, 8a-c | `single_thread_overall_thp.pdf`, `sensitivity_impact_of_{bulkload_size,insert_pattern,sampling_method}.pdf` | `results/single_thread.ipynb` |
| Fig. 4 | `multi_thread_overall_thp.pdf` | `results/multi_thread.ipynb` |
| Fig. 5, 6 | `single_thread_lat_overall.pdf`, `multi_thread_lat_overall.pdf` | `results/{single,multi}_thread_tail_lat.ipynb` |
| Fig. 7 | `memory_consumption_overall.pdf` | `results/memory_consumption.ipynb` |
| Fig. 9 | `alex_read_throughput_change_ratio_under_oob.pdf` | `results/analysis_alex_oob.ipynb` |
| Fig. 10-15 | `lipp_overfit_*`, `alex_overfit_*`, `*_treeheight_cdf`, `alex_cmp_cdf`, `alex_depth_smo`, `memory_breakdown`, `alex_memory_{1,2}` | `profiling/analysis_{overfit,depth,smo,memory}.ipynb` |
| Fig. 16 | `alex_lipp_read_throughput_change_ratio_under_preload.pdf` | `results/analysis_preload.ipynb` |
| Fig. 17 | `alex_lipp_read_throughput_better_than_trad.pdf` | `results/analysis_bulkload_variance.ipynb` |
| Tables 1, 2 | `artifact/SUMMARY.md` | `artifact/lib/analyze.py` |

In results mode, a figure is drawn from whatever cases your results hold:
every measured point is plotted, and a panel appears for each dataset with
measured cases (the stamp on each PDF and `MANIFEST.md` list them).
- After the default subset: Fig. 3, 4, 7, 9, 16 and 17 on the subset's cases,
  Fig. 8b and 8c on Linear, Fig. 5 and 6 on Covid only (Fig. 17 marks the
  bulkload fractions you measured and leaves the others out);
- after `--tier figures`: Fig. 5, 6 and 8a-c on all four datasets.

## 5. Root-cause profiling (Fig. 10-15)

`bash artifact/experiments/fig10_15_root_cause/run.sh` does four things:
1. builds the instrumented binary (`build.sh profiling`: `-DPROFILING`,
   `-DROOT_PROFILING`);
2. runs the cases of `run_case_profiling.sh` into
   `artifact/results/profiling_log/`;
3. rebuilds the release binary (`build.sh` always recreates `build/`);
4. draws the figures.

The instrumentation changes throughput, so no throughput case runs on that
binary. The paper's profiling logs were not released, so these figures are
always regenerated.

## 6. Reviewer checklist

For Docker evaluation, first build the image and run the tiny functional smoke
test in the [Docker section](#docker-linux-x86-64). Then run the commands below
inside the container as shown there. In the exported files, replace
`artifact/SUMMARY.md` with `docker-output/SUMMARY.md`, `artifact/results/` with
`docker-output/results/`, and `artifact/figures/` with `docker-output/figures/`.
The tiny test checks functionality only; it does not satisfy the full-scale
experiment checklist or validate paper performance on an emulated ARM host.

* [ ] `bash artifact/run_small.sh --plots-only` exits 0, and
  `artifact/SUMMARY.md` reports 31/31 numbers within tolerance, Table 1 21/21
  and Table 2 36/36.
* [ ] `artifact/figures/paper/` holds 11 PDFs (Fig. 3-9, 16, 17).
* [ ] `bash artifact/run_small.sh` finishes, `artifact/results/status.json`
  lists every case, and its output has no `MISSING` line.
* [ ] The trend of every experiment's `README.md` holds in
  `artifact/figures/results/` and in your result files.
* [ ] `fig10_15_root_cause/run.sh` produces the 11 root-cause PDFs.
