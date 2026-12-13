"""Weighted scoring matrix helpers. Written by notebook 01 and reused by notebooks 02-04."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


def score(raw, direction, thresholds):
    """Convert a raw measurement into a 1-5 score using 4 thresholds."""
    if raw is None or (isinstance(raw, float) and raw != raw):
        return None
    if direction == "higher":
        return 1 + sum(raw >= t for t in thresholds)
    return 1 + sum(raw <= t for t in thresholds)


def status(plan, measurements):
    """Table of every criterion with its raw value, score and weighted score so far."""
    rows = []
    for c in plan["criteria"]:
        m = measurements.get(c["id"], {})
        s = score(m.get("value"), c["direction"], c["thresholds"])
        rows.append({"id": c["id"], "characteristic": c["char"], "criterion": c["criterion"],
                     "milestone": c["milestone"], "weight": round(c["weight"], 4), "raw value": m.get("value"),
                     "unit": c["unit"], "score": s, "weighted": None if s is None else round(s * c["weight"], 4),
                     "source": m.get("source", "")})
    return pd.DataFrame(rows)


def write_scoring_matrix(path, plan, measurements=None):
    measurements = measurements or {}
    wb = Workbook(); ws = wb.active; ws.title = "Scoring matrix"
    head = ["ID", "Characteristic", "Sub-characteristic", "Criterion", "Metric", "Unit", "Tool", "Milestone",
            "Direction", "T1", "T2", "T3", "T4", "Char. weight", "Local weight", "Global weight",
            "Raw value", "Score (1-5)", "Weighted score", "Evidence / source"]
    ws.append(head)
    for c in plan["criteria"]:
        r = ws.max_row + 1
        meas = measurements.get(c["id"], {})
        ws.append([c["id"], c["char"], c["sub"], c["criterion"], c["metric"], c["unit"], c["tool"], c["milestone"],
                   c["direction"], *c["thresholds"], round(c["char_weight"], 4), c["local_weight"], f"=N{r}*O{r}",
                   meas.get("value"),
                   f'=IF(Q{r}="","",IF(I{r}="higher",1+COUNTIF(J{r}:M{r},"<="&Q{r}),1+COUNTIF(J{r}:M{r},">="&Q{r})))',
                   f'=IF(R{r}="","",P{r}*R{r})', meas.get("source", "")])
        ws[f"Q{r}"].fill = PatternFill("solid", fgColor="FFF2CC")       # input cells in yellow
    last = ws.max_row
    ws.append([])
    ws.append(["", "TOTAL"] + [""] * 13 + [f"=SUM(P2:P{last})", "", "", f"=SUM(S2:S{last})", "weighted score out of 5"])
    t = ws.max_row
    ws.append(["", "Weight measured so far"] + [""] * 13 + [f'=SUMIF(R2:R{last},"<>",P2:P{last})', "", "",
               f'=IF(P{t+1}=0,"",S{t}/P{t+1})', "score over the measured criteria (1-5)"])
    ws.append(["", "Overall percentage"] + [""] * 16 + [f'=IF(S{t+1}="","",S{t+1}/5)', "of the maximum score (5)"])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="305496")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for row in ws.iter_rows(min_row=t, max_row=t + 2):
        for cell in row:
            cell.font = Font(bold=True)
    ws[f"S{t+2}"].number_format = "0.0%"
    widths = [7, 22, 26, 28, 45, 8, 16, 9, 9, 7, 7, 7, 7, 9, 9, 9, 10, 9, 10, 40]
    for i, wdt in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = wdt
    for row in ws.iter_rows(min_row=2, max_row=last):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"
    groups, ahp = plan["groups"], plan["ahp"]
    ws2 = wb.create_sheet("AHP")
    ws2.append([""] + groups + ["Weight"])
    weights = {c["char"]: c["char_weight"] for c in plan["criteria"]}
    for g, row in zip(groups, ahp["matrix"]):
        ws2.append([g] + row + [round(weights[g], 4)])
    ws2.append([])
    ws2.append(["lambda_max", round(ahp["lambda_max"], 4)]); ws2.append(["CI", round(ahp["CI"], 4)])
    ws2.append(["CR", round(ahp["CR"], 4), "must be < 0.10"])
    ws2.column_dimensions["A"].width = 26
    ws3 = wb.create_sheet("Scale")
    for line in [["Score", "Meaning"], [5, "Excellent: reaches T4"], [4, "Good: reaches T3"],
                 [3, "Acceptable: reaches T2"], [2, "Weak: reaches T1"], [1, "Poor: below T1"], [],
                 ["Direction 'higher': value >= threshold counts; 'lower': value <= threshold counts."]]:
        ws3.append(line)
    wb.save(path)
    return path
