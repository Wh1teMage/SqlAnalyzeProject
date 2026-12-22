"""Exercise the same SQL as the CLI in a disposable local PostgreSQL cluster."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

import psycopg

from lab.bench import QUERIES, benchmark, search, statement
from lab.cluster import create_viewer, temporary_cluster
from lab.export import export


class TestPostgres(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cluster = temporary_cluster()
        cls.db = cluster.__enter__()
        cls.addClassCleanup(cluster.__exit__, None, None, None)
        cls.result, cls.client = benchmark(cls.db, [100, 1000], 2, 42, progress=lambda s: None)

    def test_all_plans_and_results(self):
        for batch in self.result["batches"]:
            self.assertEqual(len(batch["searches"]), 12)
            self.assertEqual(len(batch["storage"]), 4)
            for item in batch["storage"]:
                self.assertEqual(item["data_bytes"] + item["index_bytes"], item["total_bytes"])
            for row in batch["searches"]:
                self.assertEqual(len(row["samples_ms"]), 2)
                self.assertGreater(row["median_ms"], 0)
                count = {"common": batch["size"] // 10, "missing": 0, "rare": 1}[row["case"]]
                self.assertEqual(row["matches"], count)
                self.assertEqual(row["fetched"], batch["size"] if row["method"] == "rand" else count)
                self.assertIn("Plan", row["plan"])

    def test_frequency_leakage(self):
        for batch in self.result["batches"]:
            groups = {r["field"]: r for r in batch["frequencies"]}
            for field in ("plain", "det", "tag"):
                self.assertEqual(groups[field]["largest_group"], batch["size"] // 10)
                self.assertEqual(groups[field]["distinct_values"], groups["plain"]["distinct_values"])
            for field in ("rand", "tag_ct"):
                self.assertEqual(groups[field]["distinct_values"], batch["size"])
                self.assertEqual(groups[field]["rows_in_groups"], 0)

    def test_real_search(self):
        for method in QUERIES:
            ids, _, _ = search(self.db, self.client, method, "C017")
            self.assertEqual(ids, [102])

    def test_read_only_demo(self):
        pwd = create_viewer(self.db)
        with psycopg.connect(host="127.0.0.1", port=self.db.info.port, dbname="postgres",
                             user="viewer", password=pwd, autocommit=True) as db:
            cur = db.execute(statement("05_demo.sql"))
            self.assertEqual(len(cur.fetchall()), 3)
            for expected in [100, 1, 100]:
                self.assertTrue(cur.nextset())
                self.assertEqual(cur.fetchone()[0], expected)
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                db.execute("UPDATE orders_plain SET code = 'C099' WHERE false")

    def test_export(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            export(self.result, out)
            self.assertEqual(json.loads((out / "results.json").read_text("utf-8")), self.result)
            html = (out / "report.html").read_text("utf-8")
            self.assertNotIn("__RESULTS_JSON__", html)
            self.assertIn("C042", html)
            with (out / "samples.csv").open(encoding="utf-8-sig", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 48)
