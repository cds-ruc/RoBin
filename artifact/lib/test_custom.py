"""Run with python3 -m unittest discover -s artifact/lib."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import custom
from combine_fig04 import combine
from layout import MULTI_THP
from run_cases import read_records


class CustomTests(unittest.TestCase):
    def grid(self, *args):
        with patch.object(sys, "argv", ["custom", *args]):
            return list(custom.cases(custom.parse()))

    def test_grid(self):
        self.assertEqual(len(self.grid()), 2)
        self.assertEqual(len(self.grid("--sampling", "uniform", "segmented",
                                       "--insert", "sorted", "shuffled")), 8)
        self.assertEqual(len(self.grid("--bulkload-sizes", "0", "2000000",
                                       "--sampling", "uniform", "segmented",
                                       "--insert", "sorted", "shuffled")), 6)

    def test_no_unsafe_writes(self):
        with self.assertRaises(SystemExit):
            self.grid("--indexes", "dytis", "--threads", "16")

    def test_measure(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "run.csv"
            command = [sys.executable, "-c", "pass"]
            for value, expected in [("1,10,5,", "invalid CSV"), ("1,10,4,2000000", "size mismatch"),
                                    ("0,10,5,100", "missing lookup"), ("1,10,5,2000000", "ok")]:
                path.write_text("read_ratio,table_size,init_table_size,throughput\n" + value + "\n")
                self.assertEqual(custom.measure(command, path, 10, 5)[0], expected)

    def test_supplement(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            (base / "dytis").mkdir()
            header = ["index_type", "thread_num", "test_suite", "read_ratio", "throughput", "key_path"]
            for directory, index in [(base, "sali"), (base / "dytis", "dytis")]:
                with (directory / MULTI_THP).open("w") as output:
                    writer = csv.writer(output)
                    writer.writerow(header)
                    writer.writerow([index, 16, 10, 1, 123, "datasets/osm"])
                    writer.writerow([index, 16, 10, 0, 456, "datasets/osm"])
            statuses = {"osm|dytis|full|200000000|sorted|t16|thp|plain": {"status": "ok"},
                        "fb-1|dytis|full|200000000|sorted|t16|thp|plain": {"status": "timeout"}}
            status = base / "dytis" / "status.json"
            status.write_text(json.dumps(statuses))
            with self.assertRaises(SystemExit):
                combine(base, ["fb-1"])
            original = (base / MULTI_THP).read_bytes()
            for _ in range(2):
                combine(base, ["osm"])
                _, rows = read_records(base / "dytis" / "combined" / MULTI_THP)
                self.assertEqual([r["index_type"] for r in rows], ["sali", "sali", "dytis"])
                self.assertEqual((base / MULTI_THP).read_bytes(), original)
