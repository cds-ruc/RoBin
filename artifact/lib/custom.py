"""Run an isolated lookup sweep. Defaults are a reduced, two-case example."""
import argparse
import csv
import itertools
import json
import math
import shlex
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

import layout

MULTI = ["btreeolc", "artolc", "alexolc", "sali", "finedex"]
SINGLE = ["btree", "art", "alex", "lipp", "dili", "dytis"]


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--indexes", nargs="+", choices=SINGLE + MULTI, default=["alex", "lipp"])
    p.add_argument("--datasets", nargs="+", choices=["linear", "covid", "fb-1", "osm"], default=["linear"])
    p.add_argument("--threads", nargs="+", type=int, default=[1])
    p.add_argument("--dataset-size", type=int, default=2000000)
    p.add_argument("--bulkload-sizes", nargs="+", type=int, default=[1000000])
    p.add_argument("--sampling", nargs="+", choices=["uniform", "segmented"], default=["uniform"])
    p.add_argument("--insert", nargs="+", choices=["sorted", "shuffled"], default=["shuffled"])
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    if min(a.threads) < 1 or a.repeat < 1 or not 1 <= a.dataset_size <= 200000000:
        p.error("use positive thread counts, repetitions and at most 200M keys")
    if min(a.bulkload_sizes) < 0 or max(a.bulkload_sizes) > a.dataset_size:
        p.error("bulkload sizes must be between zero and dataset size")
    restricted = set(a.indexes).intersection(SINGLE)
    if min(a.bulkload_sizes) == a.dataset_size:
        restricted.discard("dytis")
    if max(a.threads) > 1 and restricted:
        p.error("use full builds for parallel DyTIS reads or choose " + ", ".join(MULTI))
    return a


def cases(a):
    for index, dataset, threads, bulk in itertools.product(
            a.indexes, a.datasets, a.threads, a.bulkload_sizes):
        if bulk == a.dataset_size:
            variants = [("full", "sorted")]
        else:
            variants = itertools.product(["uniform"] if not bulk else a.sampling, a.insert)
        for sampling, insert in variants:
            yield index, dataset, threads, bulk, sampling, insert


def measure(command, path, size, bulk):
    with path.with_suffix(".log").open("w") as log:
        print(shlex.join(command), file=log, flush=True)
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        return "timeout" if result.returncode == 124 else "failed", None
    try:
        with path.open(newline="") as data:
            for row in csv.DictReader(data, strict=True):
                if float(row["read_ratio"]) == 1:
                    if (int(row["table_size"]), int(row["init_table_size"])) != (size, bulk):
                        return "size mismatch", None
                    rate = float(row["throughput"]) / 1e6
                    if math.isfinite(rate) and rate > 0:
                        return "ok", rate
    except FileNotFoundError:
        return "missing lookup", None
    except (csv.Error, KeyError, TypeError, ValueError):
        return "invalid CSV", None
    return "missing lookup", None


def main():
    a = parse()
    grid = list(cases(a))
    print(f"{len(grid)} configurations, {len(grid) * a.repeat} runs", flush=True)
    if not a.dry_run:
        layout.RESULTS.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix="custom-", dir=layout.RESULTS))
        out.chmod(0o755)  # readable from the Docker bind mount
        print(out, flush=True)
        (out / "config.json").write_text(json.dumps(vars(a), indent=2))
    failures = 0
    summary = [["index", "dataset", "threads", "bulkload", "sampling", "insert",
                "ok", "attempted", "mean_Mops", "stdev_Mops", "status"]]
    for n, case in enumerate(grid):
        index, dataset, threads, bulk, sampling, insert = case
        rates, statuses = [], []
        for rep in range(a.repeat):
            path = (Path("OUTPUT") if a.dry_run else out) / f"{n}-{rep}.csv"
            cmd = [sys.executable, "run.py", "--strict", f"--index={index}", f"--dataset={dataset}",
                   f"--concurrency={threads}", f"--taskset=1-{threads}", f"--bulkload_size={bulk}",
                   f"--sampling_method={sampling}", f"--insert_pattern={insert}",
                   f"--dataset_size={a.dataset_size}", f"--table_size={a.dataset_size}",
                   f"--output_path={path}"]
            if a.dry_run:
                print(shlex.join(cmd))
                continue
            status, rate = measure(cmd, path, a.dataset_size, bulk)
            print(n, rep, case, status, rate, flush=True)
            statuses.append(status)
            if rate is None:
                failures += 1
            else:
                rates.append(rate)
        if not a.dry_run:
            summary.append([*case, len(rates), a.repeat, statistics.mean(rates) if rates else "",
                            statistics.stdev(rates) if len(rates) > 1 else "", " ".join(statuses)])
            with (out / "summary.csv").open("w", newline="") as f:
                csv.writer(f).writerows(summary)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
