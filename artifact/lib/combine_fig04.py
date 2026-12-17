"""Combine successful 16-thread DyTIS lookups with the original Fig. 4 CSV."""
import csv
import sys
from pathlib import Path

from layout import MULTI_THP
from run_cases import read_records


def combine(base):
    supplement = base / "dytis"
    header, rows = read_records(supplement / MULTI_THP)
    fresh = [r for r in rows if r["index_type"] == "dytis" and r["thread_num"] == "16"
             and r["test_suite"] == "10" and float(r["read_ratio"]) == 1
             and float(r["throughput"]) > 0]
    if not fresh:
        sys.exit("No completed DyTIS lookup. See dytis/status.json and logs.")
    previous, original = read_records(base / MULTI_THP)
    replaced = {r["key_path"] for r in fresh}
    kept = [r for r in original if not (r["index_type"] == "dytis" and r["thread_num"] == "16"
            and r["test_suite"] == "10" and r["key_path"] in replaced)]
    target = supplement / "combined" / MULTI_THP
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(dict.fromkeys(previous + header)))
        writer.writeheader()
        writer.writerows(kept + fresh)
    print(f"{target}: {len(kept)} prior rows, {len(fresh)} new DyTIS lookups")


if __name__ == "__main__":
    combine(Path(sys.argv[1]))
