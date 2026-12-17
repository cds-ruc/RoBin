"""Run with python3 -m unittest discover -s artifact/lib."""
import csv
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
            original = (base / MULTI_THP).read_bytes()
            for _ in range(2):
                combine(base)
                _, rows = read_records(base / "dytis" / "combined" / MULTI_THP)
                self.assertEqual([r["index_type"] for r in rows], ["sali", "sali", "dytis"])
                self.assertEqual((base / MULTI_THP).read_bytes(), original)
