"""Combine successful 16-thread DyTIS lookups with the original Fig. 4 CSV."""
import csv
import json
import math
import sys
from pathlib import Path

from layout import MULTI_THP
from run_cases import read_records


def combine(base, requested):
    supplement = base / "dytis"
    status = json.loads((supplement / "status.json").read_text())
    completed = {key.split("|", 1)[0] for key, entry in status.items()
                 if key.endswith("|dytis|full|200000000|sorted|t16|thp|plain")
                 and entry["status"] == "ok"}
    header, rows = read_records(supplement / MULTI_THP)
    fresh = [r for r in rows if r["index_type"] == "dytis" and r["thread_num"] == "16"
             and r["test_suite"] == "10" and float(r["read_ratio"]) == 1
             and 0 < float(r["throughput"]) < math.inf
             and Path(r["key_path"]).name in completed]
    available = {Path(r["key_path"]).name for r in fresh}
    missing = set(requested) - available
    if missing:
        print("No completed DyTIS lookup for " + ", ".join(sorted(missing)) +
              ". See dytis/status.json and logs.", file=sys.stderr)
    if not available.intersection(requested):
        sys.exit("No requested dataset produced a successful lookup.")
    previous, original = read_records(base / MULTI_THP)
    replaced = {r["key_path"] for r in fresh}
    kept = [r for r in original if not (r["index_type"] == "dytis" and r["thread_num"] == "16"
            and float(r["read_ratio"]) == 1
            and r["test_suite"] == "10" and r["key_path"] in replaced)]
    target = supplement / "combined" / MULTI_THP
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(dict.fromkeys(previous + header)))
        writer.writeheader()
        writer.writerows(kept + fresh)
    print(f"{target}: {len(kept)} prior rows, {len(fresh)} new DyTIS lookups")


if __name__ == "__main__":
    combine(Path(sys.argv[1]), sys.argv[2:])
