"""Integration checks against a disposable local SloughBase instance."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class Examples(unittest.TestCase):
    def run_demo(self, name, *args):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "results"
        subprocess.run([sys.executable, Path(__file__).parent / name / "run.py",
                        "--out", out, "--port", os.getenv("METER_PG_PORT", "5433"),
                        "--http", os.getenv("METER_HTTP_PORT", "8080"), *args], check=True)
        return out, json.loads((out / "summary.json").read_text())

    def test_swarm(self):
        out, summary = self.run_demo("science-swarm")
        self.assertEqual(summary["solar_disagreements"], [10])
        self.assertEqual(summary["rejected"], [10, 11])
        with (out / "flagged_rows.csv").open() as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], ["table", "_row_id"])
        self.assertEqual(len(rows), 7)

    def test_group(self):
        out, summary = self.run_demo("rl-rollouts")
        group = json.loads((out / "rollouts.json").read_text())
        self.assertEqual(len({r["branch"] for r in group}), 32)
        selections = json.loads((out / "comparison.json").read_text())
        self.assertEqual(len({tuple(ids) for ids in selections.values()}), 7)
        self.assertAlmostEqual(sum(r["centered_reward"] for r in group), 0)
        self.assertTrue(0 < summary["mean_fixture_f1"] < 1)

    def test_replay(self):
        _, summary = self.run_demo("checkpoint-replay")
        counts = {b.split("_")[-1]: v["flagged"] for b, v in summary.items()}
        self.assertEqual(counts, {"failed": 12, "strict": 4, "sensitive": 7})


if __name__ == "__main__":
    unittest.main()
