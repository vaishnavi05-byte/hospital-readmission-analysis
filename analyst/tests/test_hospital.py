"""Offline checks for the readmission analyst and its source snapshot."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hospital_analysis import PROMPTS, analyse
from build_hospital import OUTPUT, SOURCE, build


def answer(goal, text):
    result = analyse(goal, text)
    return " ".join([result["summary"], *(f["answer"] for f in result["findings"])])


class HospitalAnalystTests(unittest.TestCase):
    @unittest.skipUnless((SOURCE / "results").is_dir(), "Companion SQL project is unavailable")
    def test_snapshot_matches_sql(self):
        self.assertEqual(build(), json.loads(OUTPUT.read_text(encoding="utf-8")))

    def test_examples_and_followups(self):
        for goal, questions in PROMPTS.items():
            for q in questions:
                with self.subTest(question=q):
                    result = analyse(goal, q)
                    json.dumps(result, allow_nan=False)
                    self.assertRegex(result["summary"], r"\d")
                    self.assertTrue(result["findings"])
                    self.assertTrue(set(result["followups"]) <= {ps[0] for ps in PROMPTS.values()})
                    for finding in result["findings"]:
                        self.assertIn("UCI 296", finding["note"])
                        self.assertTrue(1 <= len(finding["rows"]) <= 30)
                        for row in finding["rows"]:
                            self.assertEqual(row.keys(), finding["rows"][0].keys())

    def test_distinguishes_minimum_from_exact_count(self):
        exact = answer("coverage", "What is the rate with exactly two prior admissions?")
        cumulative = answer("prior_visits", "Coverage with at least two prior stays?")
        self.assertIn("278 of 1,501", exact)
        for expected in ("2,397", "515", "8.20%", "21.49%", "5,762", "91.80%"):
            self.assertIn(expected, cumulative)

    def test_essential_numbers_visible_without_expanding(self):
        for goal, q, values in [
            ("coverage", "Compare review thresholds of 1+ and 3+ prior visits", ["9.1×", "3.78%", "20.11%"]),
            ("prior_visits", "Which group returned most often?", ["26.45%", "5,015", "79.89%"]),
            ("coverage", "What if we only review people with two previous stays?", ["2,397", "515", "1,501", "278"]),
            ("prior_visits", "Return in under 30 days for zero prior visits", ["5,015", "79.89%"]),
        ]:
            with self.subTest(question=q):
                summary = analyse(goal, q)["summary"]
                for expected in values:
                    self.assertIn(expected, summary)

    def test_thresholds_and_comparisons(self):
        for k, pct in enumerate(("100.00%", "20.11%", "8.20%", "3.78%")):
            self.assertIn(pct, answer("coverage", f"Coverage with {k}+ prior visits in the 30-day study"))
        text = answer("coverage", "Compare a 3+ review to 1+.")
        for value in ("896", "8,191", "3.78%", "20.11%", "9.1×", "1,025"):
            self.assertIn(value, text)
        self.assertIn("2.7×", answer("coverage", "What changes from three to two prior visits?"))
        self.assertIn("5,015 of 61,782", answer("prior_visits", "Rate with no prior visits?"))

    def test_weighted_ages(self):
        self.assertIn("3,180 of 30,612", answer("age", "Rate for ages 70+?"))
        self.assertIn("1,817 of 17,750", answer("age", "Show ages 70-79."))
        self.assertIn("26.16%", answer("age", "Age-adjusted prior visit rates?"))

    def test_groups(self):
        self.assertIn("524 of 5,748", answer("diagnosis", "Primary diagnosis of diabetes"))
        self.assertIn("26.31%", answer("discharge", "What about rehab?"))
        self.assertIn("8.39%", answer("treatment", "HbA1c testing rates"))
        self.assertIn("1,545", answer("cohort", "How many first stays were excluded?"))

    def test_unsupported(self):
        for goal, q in [
            ("coverage", "Review at least 4 prior stays"), ("coverage", "More than three visits?"),
            ("coverage", "Review at least 1.5 prior stays"), ("coverage", "A threshold of -1 visits"),
            ("prior_visits", "Exactly 3 prior stays"), ("age", "How about ages 65+?"),
            ("age", "Compare 70–79 by primary diagnosis"), ("overview", "90-day readmission"),
            ("coverage", "By hospital"), ("discharge", "Discharge code 99"),
            ("treatment", "Should I change medication?"), ("overview", "Predict patient risk"),
            ("other", "Unsupported"), ("cohort", ""),
        ]:
            with self.subTest(question=q), self.assertRaises(ValueError):
                analyse(goal, q)
