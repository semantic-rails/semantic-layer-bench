"""Offline checks. No benchmark snapshots or network access are needed."""
import hashlib
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import duckdb

import build_acme
import build_contoso
import check_results
from benchmark_data import destination


class BenchmarkChecks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_acme_isolation(self):
        upstream, out = self.root / "upstream", self.root / "out"
        data = upstream / "ACME_Insurance/data"
        data.mkdir(parents=True)
        source = data / "Policy.csv"
        source.write_text("id\n1\n")
        other = upstream / "hex_notebook"
        other.mkdir()
        (other / "results_pt1.csv").write_text("gold_query_text\nSELECT 1\n")
        manifest = {"revision": "test", "tables": {
            "Policy": {"rows": 1, "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}}}
        cases = [(str(i), "Example question", "SELECT id FROM Policy") for i in range(11)]
        cmd = ["build_acme.py", "--upstream", str(upstream), "--out", str(out)]
        with patch.object(sys, "argv", cmd), patch.object(build_acme, "inputs", return_value=manifest), \
                patch.object(build_acme, "references", return_value=cases):
            build_acme.main()
            (data / "results.csv").write_text("answer\n1\n")
            with self.assertRaisesRegex(ValueError, "business CSVs"):
                build_acme.main()
        with duckdb.connect(str(out / "agent/acme_insurance.duckdb"), read_only=True) as db:
            self.assertEqual(db.execute("SHOW TABLES").fetchall(), [("Policy",)])
        self.assertEqual({f.name for f in (out / "agent").iterdir()}, {"schema.sql", "docs.md", "acme_insurance.duckdb"})
        guide = (out / "agent/docs.md").read_text()
        self.assertIn("### `Policy`", guide)
        self.assertNotIn("gold_query_text", guide)
        self.assertNotIn("Example question", guide)
        self.assertTrue((out / "evaluator/gold.jsonl").is_file())
        for line in (out / "tasks.jsonl").read_text().splitlines():
            self.assertEqual(set(json.loads(line)), {"task_id", "question"})

    def test_contoso_uses_original_ids(self):
        questions = [{"id": n, "question": str(n), "expected_sql": "SELECT count() FROM retail.DimDate"}
                     for n in range(100, 0, -1)]
        (self.root / "text_to_sql_benchmark.json").write_text(json.dumps({"questions": questions}))
        cases = list(build_contoso.references(self.root))
        self.assertEqual(len(cases), 96)
        self.assertEqual({int(q) for _, q, _ in cases}, set(range(1, 101)) - {21, 29, 33, 39})
        for tid, question, sql in cases:
            self.assertEqual(tid, f"contoso_{int(question):03d}")
            self.assertEqual(sql, "SELECT COUNT(*) FROM DimDate")

    def test_corrupt_archive_and_missing_cache(self):
        with self.assertRaises(FileNotFoundError):
            build_contoso.archive(self.root, "Example", "invalid", offline=True)
        (self.root / "Example.zip").write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "checksum"):
            build_contoso.archive(self.root, "Example", "invalid", offline=True)

    def test_failed_build_leaves_no_partial_output(self):
        out = self.root / "out"
        with self.assertRaises(ValueError):
            with destination(out) as stage:
                (stage / "agent/example").touch()
                raise ValueError("bad input")
        self.assertFalse(out.exists())
        out.mkdir()
        (out / "existing").touch()
        with self.assertRaises(FileExistsError):
            with destination(out):
                self.fail("overwrote an existing directory")

    def test_event_definitions_and_pooling(self):
        path = self.root / "events.jsonl"
        records = [{"event": "tools_list"}, {"is_error": False}, {"is_error": True}]
        path.write_text("".join(json.dumps(x) + "\n" for x in records))
        self.assertEqual(check_results.count_events([path]), (1, 2, 1))
        suites = check_results.load()
        self.assertEqual(check_results.pooled(suites, check_results.SHARED, "sr042")[:2], (2, 4910))
        self.assertEqual(check_results.pooled(suites, tuple(suites), "sr042")[:2], (2, 6048))


if __name__ == "__main__":
    unittest.main()
