"""Recalculate the principal results from source rows, independently of SQL."""
import csv
import io
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from prepare import source


def result(name):
    with (ROOT / "results" / f"{name}.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def pct(n, total):
    return str((100 * Decimal(n) / total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def diagnosis(code):
    if code == "?":
        return None
    if code.startswith("250"):
        return "Diabetes"
    if code[0].isdigit():
        major = int(code.split(".")[0])
        for a, b, label in [(390, 459, "Circulatory"), (460, 519, "Respiratory"),
                            (520, 579, "Digestive"), (580, 629, "Genitourinary"),
                            (800, 999, "Injury and poisoning")]:
            if a <= major <= b:
                return label
    return "Other"


class ResultsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first = {}
        cls.raw_count = 0
        with zipfile.ZipFile(source()) as z, z.open("diabetic_data.csv") as f:
            for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                cls.raw_count += 1
                person = row["patient_nbr"]
                if person not in first or int(row["encounter_id"]) < int(first[person]["encounter_id"]):
                    first[person] = {k: row[k] for k in (
                        "encounter_id", "discharge_disposition_id", "diag_1", "number_inpatient",
                        "age", "readmitted", "A1Cresult", "change", "num_medications")}
        cls.flow = Counter(r["discharge_disposition_id"] for r in first.values())
        cls.people = [r for r in first.values()
                      if int(r["discharge_disposition_id"]) not in {11, 13, 14, 19, 20, 21, 26}]
        cls.early = sum(r["readmitted"] == "<30" for r in cls.people)

    def test_flow(self):
        f = self.flow
        n = sum(f.values())
        self.assertEqual(result("cohort_flow"), [dict(
            raw_encounters=str(self.raw_count), repeat_encounters=str(self.raw_count - n),
            index_visits=str(n), deaths=str(sum(f[i] for i in ("11", "19", "20", "21"))),
            hospice=str(f["13"] + f["14"]), invalid_discharge=str(f["26"]),
            patients=str(len(self.people)))])
        self.assertEqual(result("overview"), [dict(
            patients=str(len(self.people)), early_returns=str(self.early),
            rate_pct=pct(self.early, len(self.people)),
            missing_primary=str(sum(r["diag_1"] == "?" for r in self.people)))])

    def test_grouped_results(self):
        groups = [
            ("age", "age", lambda r: r["age"]),
            ("diagnosis", "diagnosis_group", lambda r: diagnosis(r["diag_1"])),
            ("a1c", "a1c_result", lambda r: r["A1Cresult"]),
            ("medication_change", "change_status",
             lambda r: "Changed" if r["change"] == "Ch" else "Unchanged"),
            ("prior_visits", "prior_visits",
             lambda r: "3+" if int(r["number_inpatient"]) >= 3 else r["number_inpatient"]),
            ("discharge", "code", lambda r: r["discharge_disposition_id"])
        ]
        for filename, column, group in groups:
            with self.subTest(filename=filename):
                counts = defaultdict(Counter)
                for r in self.people:
                    counts[group(r)][r["readmitted"]] += 1
                counts.pop(None, None)
                keys = set(counts)
                if filename == "discharge":
                    keys = set(sorted((k for k in keys if counts[k].total() > 100),
                                      key=lambda k: -counts[k]["<30"] / counts[k].total())[:10])
                rows = result(filename)
                self.assertCountEqual(keys, [r[column] for r in rows])
                for r in rows:
                    count = counts[r[column]]
                    n, early = count.total(), count["<30"]
                    self.assertEqual((str(n), str(early), pct(early, n)),
                                     (r["patients"], r["early_returns"], r["rate_pct"]))
                    if filename == "prior_visits":
                        self.assertEqual(r["share_of_returns_pct"], pct(early, self.early))

    def test_above_average(self):
        rows = result("diagnosis")
        n = sum(int(r["patients"]) for r in rows)
        early = sum(int(r["early_returns"]) for r in rows)
        expected = [r["diagnosis_group"] for r in rows
                    if int(r["early_returns"]) * n > early * int(r["patients"])]
        self.assertEqual([r["diagnosis_group"] for r in result("above_average")], expected)

    def test_window_functions(self):
        maxima = defaultdict(Counter)
        for r in self.people:
            age = int(r["age"][1:].split("-")[0]) + 5
            maxima[age][int(r["num_medications"])] += 1
        for row in result("medication_ranks"):
            counts = maxima[int(row["age_midpoint"])]
            self.assertEqual(int(row["max_medications"]), max(counts))
            self.assertEqual(int(row["tied_at_max"]), counts[max(counts)])
        people = sorted(self.people, key=lambda r: (-int(r["number_inpatient"]), int(r["encounter_id"])))
        size, extra = divmod(len(people), 4)
        quartiles = result("quartiles")
        self.assertEqual(len(quartiles), 4)
        start = 0
        for i, row in enumerate(quartiles):
            end = start + size + (i < extra)
            block = people[start:end]
            self.assertEqual(int(row["patients"]), len(block))
            self.assertEqual(int(row["no_prior"]), sum(r["number_inpatient"] == "0" for r in block))
            self.assertEqual(int(row["early_returns"]), sum(r["readmitted"] == "<30" for r in block))
            start = end

    def test_review_coverage(self):
        scenarios = result("review_coverage")
        self.assertEqual([r["minimum_prior"] for r in scenarios], ["0", "1", "2", "3"])
        for r in scenarios:
            group = [p for p in self.people if int(p["number_inpatient"]) >= int(r["minimum_prior"])]
            n = len(group)
            events = sum(p["readmitted"] == "<30" for p in group)
            self.assertEqual(r["cohort_pct"], pct(n, len(self.people)))
            self.assertEqual(r["coverage_pct"], pct(events, self.early))
            self.assertEqual(r["rate_pct"], pct(events, n))
            self.assertEqual(int(r["patients"]), n)
            self.assertEqual(int(r["early_returns"]), events)
            self.assertEqual(int(r["returns_outside_group"]), self.early - events)

    def test_standardization(self):
        cells = defaultdict(Counter)
        sizes = Counter()
        for p in self.people:
            age = int(p["age"][1:].split("-")[0])
            band = sum(age >= bound for bound in (40, 60, 80))
            sizes[band] += 1
            cells[min(3, int(p["number_inpatient"])), band][p["readmitted"]] += 1
        rows = result("age_standardized")
        self.assertEqual(len(rows), 4)
        for i, row in enumerate(rows):
            strata = [cells[i, band] for band in range(4)]
            expected = sum(Decimal(c["<30"]) * sizes[b] / c.total() for b, c in enumerate(strata))
            self.assertEqual(row["standardized_pct"], pct(expected, len(self.people)))
            self.assertEqual(int(row["smallest_cell"]), min(c.total() for c in strata))
            self.assertEqual(row["age_bands"], "4")
            self.assertEqual(row["rate_pct"], result("prior_visits")[i]["rate_pct"])

    def test_totals_and_checks(self):
        for name in ("age", "admission_type", "admission_source", "complexity", "medication_change",
                     "a1c", "a1c_testing", "prior_visits", "quartiles"):
            with self.subTest(name=name):
                rows = result(name)
                self.assertEqual(sum(int(r["patients"]) for r in rows), len(self.people))
                self.assertEqual(sum(int(r["early_returns"]) for r in rows), self.early)
                for r in rows:
                    self.assertEqual(r["rate_pct"], pct(int(r["early_returns"]), int(r["patients"])))
        self.assertEqual({r["outcome"]: int(r["patients"]) for r in result("outcomes")},
                         Counter(r["readmitted"] for r in self.people))
        self.assertEqual(len(result("checks")), 13)
        self.assertTrue(all(r["failures"] == "0" for r in result("checks")))


if __name__ == "__main__":
    unittest.main()
