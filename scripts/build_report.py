"""Render an offline report and GitHub chart from aggregate SQL outputs."""
import base64
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report"
# Only these aggregate tables and their SQL belong in the shareable report.
INTERACTIVE = ("diagnosis", "age", "prior_visits", "discharge", "admission_type",
               "medication_change", "a1c", "a1c_testing", "review_coverage")


def chart(rows):
    # A static equivalent of the interactive comparison for GitHub README previews.
    ratios = [100 * int(r["early_returns"]) / int(r["patients"]) for r in rows]
    total = sum(int(r["early_returns"]) for r in rows)
    elements = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 308" role="img">',
        '<title>Early return rate and share of all early returns by prior visits</title>',
        '<rect width="900" height="308" fill="#f2f7f9"/>',
        '<g font-family="Arial, sans-serif" fill="#133449">',
        '<g font-size="17" font-weight="bold"><text x="26" y="40">Prior visits</text>',
        '<text x="205" y="40">Early return rate</text>',
        '<text x="547" y="40">Share of all early returns</text></g>',
    ]
    for i, row in enumerate(rows):
        y = 84 + i * 48
        share = 100 * int(row["early_returns"]) / total
        elements += [
            f'<text x="28" y="{y}" font-size="17">{row["prior_visits"]}</text>',
            f'<rect x="205" y="{y-16}" width="{ratios[i]*7.8:.2f}" height="20" fill="#007969"/>',
            f'<rect x="547" y="{y-16}" width="{share*2.7:.2f}" height="20" fill="#225693"/>',
            f'<text x="486" y="{y}" font-size="17" text-anchor="end">{row["rate_pct"]}%</text>',
            f'<text x="870" y="{y}" font-size="17" text-anchor="end">{row["share_of_returns_pct"]}%</text>',
        ]
    elements += [
        '<path d="M26 254 H874" stroke="#bdd0d9"/>',
        f'<text x="26" y="285" font-size="15">Inpatient visits in the prior year  ·  {total:,} returns in fewer than 30 days  ·  UCI 296</text>',
        '</g></svg>'
    ]
    return "\n".join(elements) + "\n"


def load_data(results):
    data = {}
    for name in (*INTERACTIVE, "overview", "cohort_flow", "checks"):
        f = results / (name + ".csv")
        with f.open(encoding="utf-8", newline="") as csvfile:
            reader = csv.DictReader(csvfile)
            if {"encounter_id", "patient_nbr"}.intersection(reader.fieldnames or ()):
                raise ValueError(f"Unexpected identifier column in {f.name}")
            data[name] = list(reader)
        if not data[name]:
            raise ValueError(f"Empty result in {f.name}. Run scripts/run.py first.")
    checks = data.pop("checks")
    if any(int(r["failures"]) for r in checks):
        raise ValueError("The SQL checks must pass before generating the report.")
    if [r["minimum_prior"] for r in data["review_coverage"]] != ["0", "1", "2", "3"]:
        raise ValueError("Expected all four review scenarios in order.")
    return data


def render():
    results = ROOT / "results"
    data = load_data(results)
    sql = (ROOT / "sql/03_analysis.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- result: ([a-z0-9_]+)\s*$", sql, flags=re.M)
    queries = {k: v.strip() for k, v in zip(parts[1::2], parts[2::2])}
    if not set(INTERACTIVE).issubset(queries) or any(
            not (results / f"{name}.csv").is_file() for name in queries):
        raise ValueError("Missing SQL results. Run scripts/run.py first.")
    queries = {k: queries[k] for k in INTERACTIVE}
    content = (ROOT / "scripts/report.html").read_text(encoding="utf-8")
    content = content.replace("@@FONT@@", base64.b64encode(
        (REPORT / "public-sans-latin.woff2").read_bytes()).decode("ascii"))
    content = content.replace("@@OFL@@", (REPORT / "OFL.txt").read_text(encoding="utf-8"))
    for token, payload in (("@@DATA@@", data), ("@@QUERIES@@", queries)):
        encoded = json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
        content = content.replace(token, encoded.replace("<", r"\u003c"))
    (REPORT / "index.html").write_text(content, encoding="utf-8", newline="\n")
    (REPORT / "prior-visits.svg").write_text(chart(data["prior_visits"]), encoding="utf-8", newline="\n")
    print("Wrote", REPORT / "index.html")


if __name__ == "__main__":
    render()
