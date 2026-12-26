"""Regression checks for the import and the offline report boundary."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_report import INTERACTIVE, load_data
from prepare import encounter_values, quote, verify


class ImportTests(unittest.TestCase):
    def test_sql_values_match_individual_quoting(self):
        for row in (["", "a,b", "?", "<30", "Non-ASCII café"],
                    ["O'Brien", "'already quoted'", ""], ["a", "b"] * 25):
            with self.subTest(row=row):
                expected = "(" + ",".join(map(quote, row)) + ")"
                self.assertEqual(encounter_values(row), expected)

    def test_rejected_characters(self):
        for char in "\r\n\x00\\":
            with self.subTest(char=char), self.assertRaisesRegex(ValueError, "Unexpected"):
                encounter_values(["unchanged", "prefix" + char + "suffix", "last"])

    def test_altered_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "wrong.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("diabetic_data.csv", b"x" * 300_000)
            with self.assertRaisesRegex(ValueError, "differs"):
                verify(path)


class ReportTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.out = Path(scratch.name) / "results"
        shutil.copytree(ROOT / "results", self.out)

    def test_only_displayed_aggregates_are_embedded(self):
        (self.out / "unrelated.csv").write_text("example\nignored\n")
        self.assertEqual(set(load_data(self.out)), {*INTERACTIVE, "overview", "cohort_flow"})

    def test_identifiers_are_rejected(self):
        for field in ("encounter_id", "patient_nbr"):
            (self.out / "diagnosis.csv").write_text(field + "\n123\n")
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "identifier"):
                load_data(self.out)

    def test_incomplete_coverage_is_rejected(self):
        (self.out / "review_coverage.csv").write_text("minimum_prior\n0\n1\n2\n")
        with self.assertRaisesRegex(ValueError, "review scenarios"):
            load_data(self.out)

    def test_failed_checks_block_rendering(self):
        (self.out / "checks.csv").write_text("test,failures\nraw_row_count,1\n")
        with self.assertRaisesRegex(ValueError, "SQL checks"):
            load_data(self.out)
