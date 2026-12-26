"""Rebuild the hospital analyst's aggregate snapshot from verified MySQL exports."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent
OUTPUT = ROOT / "data" / "hospital.json"

# Explicit projections keep patient-level columns and unrelated exports out of the app.
COUNTS = ("patients", "early_returns")
FIELDS = {
    "overview": (*COUNTS, "missing_primary"),
    "cohort_flow": ("raw_encounters", "repeat_encounters", "index_visits", "deaths",
                    "hospice", "invalid_discharge", "patients"),
    "outcomes": ("outcome", "patients"),
    "prior_visits": ("prior_visits", *COUNTS),
    "review_coverage": ("minimum_prior", *COUNTS, "returns_outside_group"),
    "age": ("age_midpoint", *COUNTS),
    "age_standardized": ("prior_visits", "standardized_pct", "age_bands", "smallest_cell"),
    "diagnosis": ("diagnosis_group", *COUNTS),
    "discharge": ("code", *COUNTS),
    "admission_type": ("admission_type", *COUNTS),
    "a1c": ("a1c_result", *COUNTS),
    "a1c_testing": ("testing", *COUNTS),
    "medication_change": ("change_status", *COUNTS),
}
LABELS = {"prior_visits", "outcome", "diagnosis_group", "admission_type", "a1c_result",
          "testing", "change_status", "standardized_pct"}


def build(source=SOURCE):
    folder = source / "results"
    with (folder / "checks.csv").open(encoding="utf-8", newline="") as f:
        checks = list(csv.DictReader(f))
    if len(checks) != 13 or any(int(c["failures"]) for c in checks):
        raise ValueError("Rebuild the hospital results and pass all 13 SQL checks first.")
    data = {}
    hashes = {}
    for name, fields in FIELDS.items():
        path = folder / (name + ".csv")
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open(encoding="utf-8", newline="") as f:
            data[name] = [{k: row[k] if k in LABELS else int(row[k]) for k in fields}
                          for row in csv.DictReader(f)]
        if not 1 <= len(data[name]) <= 30:
            raise ValueError(f"Unexpected aggregate size in {path.name}")
    total, = data["overview"]
    for key in ("prior_visits", "age", "a1c", "a1c_testing", "medication_change", "admission_type"):
        if any(sum(row[c] for row in data[key]) != total[c] for c in COUNTS):
            raise ValueError(f"{key} disagrees with the full cohort")
    if ([r["prior_visits"] for r in data["prior_visits"]] != ["0", "1", "2", "3+"] or
            [r["minimum_prior"] for r in data["review_coverage"]] != [0, 1, 2, 3]):
        raise ValueError("Expected all four prior visit groups and thresholds")
    for i, rule in enumerate(data["review_coverage"]):
        if (any(sum(r[c] for r in data["prior_visits"][i:]) != rule[c] for c in COUNTS)
                or rule["returns_outside_group"] + rule["early_returns"] != total["early_returns"]):
            raise ValueError("Review thresholds disagree with the prior visit groups")
    return {
        "source": {
            "title": "Clore, Cios, DeShazo & Strack (2014). Diabetes 130-US Hospitals for Years 1999–2008.",
            "dataset": "UCI 296",
            "doi": "https://doi.org/10.24432/C5230J",
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "method": "One eligible index encounter per patient. Early return uses the UCI <30 label.",
            "project": source.name,
            "queries": ["sql/02_cohort.sql", "sql/03_analysis.sql", "sql/04_checks.sql"],
            "results_sha256": hashes,
        },
        "tables": data,
    }


if __name__ == "__main__":
    snapshot = build()
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {len(snapshot['tables'])} aggregate tables to {OUTPUT}")
