import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "public/data/source"
WEB = ROOT / "public/data/monitoring"


def run_job(source, output):
    return subprocess.run([sys.executable, str(ROOT / "analysis/prepare_monitoring.py"),
                           "--from-snapshot", str(source), "--output", str(output)],
                          capture_output=True, text=True)


class PublishedSnapshot(unittest.TestCase):
    def test_frozen_run_matches_every_served_file_and_source_id(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "run"
            process = run_job(SOURCE, target)
            self.assertEqual(process.returncode, 0, process.stderr)
            built = target / "web"
            paths = sorted(p.relative_to(built) for p in built.rglob("*.json"))
            self.assertEqual(paths, sorted(p.relative_to(WEB) for p in WEB.rglob("*.json")))
            for path in paths:
                self.assertEqual((built / path).read_bytes(), (WEB / path).read_bytes(), str(path))
            index = json.loads((built / "index.json").read_text())
            self.assertEqual((index["rows"], len(index["stations"]), index["pilot_rows"]), (2441, 33, 78))
            records = []
            for station in index["stations"]:
                rows = json.loads((built / "stations" / (station["station_id"] + ".json")).read_text())
                self.assertEqual(len(rows), station["observation_count"])
                self.assertEqual({row["station_id"] for row in rows}, {station["station_id"]})
                records.extend(rows)
            with (SOURCE / "ChlorofilasA.csv").open(encoding="utf-8-sig", newline="") as f:
                original = {r["_id"]: r["rezultatas"] for r in csv.DictReader(f)}
            self.assertEqual({r["observation_id"]: r["value_raw"] for r in records}, original)
            comp = index["comparison"]
            self.assertEqual((comp["reference_sample_count"], comp["target_sample_count"]), (15, 4))
            self.assertAlmostEqual(comp["target_mean_ug_l"], 67.40333333333334)
            self.assertAlmostEqual(comp["reference_mean_ug_l"], 64.25586666666666)
            self.assertNotEqual(run_job(SOURCE, target).returncode, 0)

    def test_tampered_input_does_not_publish_partial_result(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source"
            target = Path(folder) / "out"
            shutil.copytree(SOURCE, source)
            path = source / "ChlorofilasA.csv"
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                             "9aded0b7ff5f93eef14dfe96b041554ab5cd44273eaf11dcea70d51ead8a9266")
            with path.open("ab") as stream:
                stream.write(b" ")
            result = run_job(source, target)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("hash does not match", result.stderr)
            self.assertFalse(target.exists())
