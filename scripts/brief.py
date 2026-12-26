"""Optional: generate the one-page portfolio brief with ReportLab 4."""
import csv
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
W, H = A4
ink, muted = "#123249", "#3E596C"
teal, blue, pale, line = "#007566", "#235594", "#EFF6F8", "#CADAE1"
left, right = 40, W - 40
pdf = Canvas(str(ROOT / "report/Readmission-case-study.pdf"), pagesize=A4, invariant=1)
pdf.setTitle("Hospital readmissions within 30 days")
pdf.setAuthor("Hospital outcomes | Portfolio analysis")
pdf.setSubject("Retrospective MySQL cohort analysis of UCI 296")


def rows(name):
    with (ROOT / "results" / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def text(x, top, value, size=10.5, bold=False, color=ink, align="left", limit=None):
    pdf.setFillColor(HexColor(color))
    face = "Helvetica-Bold" if bold else "Helvetica"
    pdf.setFont(face, size)
    if limit and pdf.stringWidth(value, face, size) > limit:
        raise ValueError("Too wide: " + value)
    draw = pdf.drawRightString if align == "right" else pdf.drawString
    draw(x, H-top, value)


def rect(x, y, width, height, color):
    pdf.setFillColor(HexColor(color))
    pdf.rect(x, H-y-height, width, height, fill=1, stroke=0)


def rule(top):
    rect(left, top, right-left, .6, line)


def lines(top, items):
    for i, item in enumerate(items):
        text(left, top+i*15, item, 10.6, color=muted, limit=right-left)


def number(value):
    return f"{int(value):,}"


prior = rows("prior_visits")
coverage = rows("review_coverage")
standard = rows("age_standardized")
base = rows("overview")[0]
flow = rows("cohort_flow")[0]
rect(0, 0, W, 43, ink)
for x, height in [(40, 9), (46, 17), (52, 13)]:
    rect(x, 29-height, 4, height, "#86DFC2")
text(65, 26, "Hospital outcomes", 11.5, True, "#FFFFFF")
text(right, 26, "Portfolio analysis    /    MySQL and Python", 10, False, "#FFFFFF", "right")

text(left, 87, "Hospital readmissions within 30 days", 26.5, True, limit=right-left)
text(left, 109, "Patients with diabetes across 130 US hospitals, 1999-2008", 12, color=muted)
text(left, 146, f"{number(base['early_returns'])} of {number(base['patients'])} patients returned in fewer than 30 days ({base['rate_pct']}%).",
     15.2, True, teal, limit=right-left)
lines(167, [
    "Patients with more prior stays returned at higher rates. Yet most early returns came from the much",
    "larger group with no prior stays. How many returns would a review based on prior use cover?"
])

rect(left, 204, right-left, 166, pale)
for x, label in [(54, "Prior stays"), (158, "Early return rate"), (358, "Share of early returns")]:
    text(x, 225, label, 10.5, True)
for i, r in enumerate(prior):
    y = 252 + 24*i
    text(54, y, r["prior_visits"], 11, True)
    for x, value, cap, color in [(158, r["rate_pct"], 30, teal), (358, r["share_of_returns_pct"], 90, blue)]:
        rect(x, y-9, 123, 10, "#DBE7EC")
        rect(x, y-9, 123*float(value)/cap, 10, color)
        text(x+178, y, value+"%", 10.5, True, color, "right")
text(54, 353, "Prior inpatient stays in the previous year. The two scales start at zero and end at 30% and 90%.",
     9.1, color=muted, limit=480)

text(left, 402, "How much would a review cover?", 16, True)
lines(423, ["Each row applies a separate rule to the same cohort. Coverage is the share of all early returns",
            "among patients who meet the rule. It does not estimate how many returns could be prevented."])
rect(left, 454, right-left, 24, ink)
xs = [50, 242, 336, 441, right-10]
for i, label in enumerate(["Prior stays", "Patients", "Cohort share", "Early returns", "Coverage"]):
    text(xs[i], 470, label, 9.6, True, "#FFFFFF", "left" if i == 0 else "right")
for i, r in enumerate(coverage):
    y = 495+i*22
    values = [("All patients" if not i else "At least "+r["minimum_prior"]),
              number(r["patients"]), r["cohort_pct"]+"%", number(r["early_returns"]), r["coverage_pct"]+"%"]
    for j, value in enumerate(values):
        text(xs[j], y, value, 10.5, j == 4, teal if j == 4 else ink, "left" if j == 0 else "right")
    rule(y+6)

text(left, 596, "Does age explain the pattern?", 15, True)
lines(616, [
    "After weighting four age bands to match the full cohort, the early return rate still rose from",
    f"{standard[0]['standardized_pct']}% with no prior stays to {standard[-1]['standardized_pct']}% with three or more. Differences in severity and care needs remain.",
])
text(left, 663, "What to test next", 15, True)
lines(684, [
    f"A one-stay minimum would leave {number(coverage[1]['returns_outside_group'])} early returns outside the review. Test other criteria alongside",
    "prior use on recent, dated records and compare coverage at a fixed review capacity."
])
rule(720)
text(left, 741, "Method and limitations", 11, True)
lines(759, [
    f"From {number(flow['raw_encounters'])} encounters, keep the lowest ID per patient as a first-stay proxy, then apply discharge",
    "exclusions. Only the <30 label counts as an early return. These historical comparisons are descriptive."
])
text(left, 805, "Source", 9.5, True)
text(78, 805, "Clore et al. (2014), UCI 296, doi.org/10.24432/C5230J", 9.5, color=teal)
pdf.linkURL("https://doi.org/10.24432/C5230J", (76, H-808, 310, H-794), relative=0)
text(right, 805, "Cleaned and aggregated under CC BY 4.0", 9.5, False, teal, "right")
pdf.linkURL("https://creativecommons.org/licenses/by/4.0/", (right-179, H-808, right, H-794), relative=0)
pdf.showPage()
pdf.save()
