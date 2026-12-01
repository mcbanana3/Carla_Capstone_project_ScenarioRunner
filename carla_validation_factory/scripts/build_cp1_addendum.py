"""Build the CP1 completion and paper-corrections PDF from the closure audit.

Requires reportlab (document tooling only, not needed by the simulator pipeline).
"""
from __future__ import annotations

import json
from pathlib import Path
import xml.etree.ElementTree as ET

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

REPO = Path(__file__).resolve().parents[1]


def main():
    report = json.loads((REPO / "results/cp1/closure_report.json").read_text(encoding="utf-8"))
    if report["status"] != "SOFTWARE_AND_ARCHIVED_EVIDENCE_VERIFIED":
        raise ValueError("closure audit must pass before generating the completion addendum")
    suites = ET.parse(REPO / "results/cp1/tests.xml").getroot()
    tests = sum(int(s.get("tests", 0)) for s in suites.iter("testsuite"))
    output = REPO / "output/pdf/CP1_completion_and_paper_corrections.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="BodyCP1", fontName="Helvetica", fontSize=10,
                              leading=14, spaceAfter=9, alignment=TA_LEFT))
    styles["Title"].fontSize, styles["Title"].leading = 22, 27
    styles["Heading2"].textColor = colors.HexColor("#194b68")
    flow = []

    def para(text, style="BodyCP1"):
        flow.append(Paragraph(text, styles[style]))

    para("CP1 completion and<br/>paper corrections", "Title")
    para("1 December 2026 | CARLA validation factory", "Heading2")
    para("<b>Software and archived evidence verified.</b> The CP1 implementation is ready "
         "for a software freeze. Fresh live acceptance of the revised capture pipeline remains "
         "pending a running CARLA 0.9.16 server. This addendum accompanies the original "
         "five-page research paper; it does not replace or silently alter that PDF.")
    para("Verified results", "Heading2")
    rows = [["Check", "Result"],
            ["Current automated tests", f"{tests} passed"],
            ["Archived artifact hash inventories", "9 verified"],
            ["Archived provenance manifests", "6 verified"],
            ["Archived baseline reports", "2 verified; replica summaries recomputed"],
            ["E1 candidate re-executions", "18 PASS; 2 FAIL"],
            ["Matching vehicle-state values", "18 / 20 at stored precision"],
            ["Byte-identical telemetry CSV files", "0 / 20"],
            ["Working local environment", "Python 3.10; CARLA client 0.9.16"]]
    table = Table([[Paragraph(str(c), styles["BodyCP1"]) for c in row] for row in rows],
                  colWidths=[215, 280], hAlign="LEFT")
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6eff4")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("LINEBELOW", (0, 0), (-1, -1), .4, colors.HexColor("#c7d3da")),
                               ("LEFTPADDING", (0, 0), (-1, -1), 7),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 7)]))
    flow.extend([table, Spacer(1, 12)])
    para("Completion changes", "Heading2")
    para("The verifier now rejects truncated or extra traces, invalid timestamps, nonfinite "
         "samples and invalid warm-up windows. Verdicts use unrounded errors. The oracle "
         "returns INVALID for malformed evidence and INCONCLUSIVE for missing required inputs. "
         "New reference runs persist raw oracle inputs and bind both inputs and verdict into "
         "the evidence manifest. Replica reports are retained and bound into the baseline. "
         "The baseline reports completion only when its checks succeed.")
    para("Acceptance boundary", "Heading2")
    para("The integration test uses a fake simulator to verify orchestration and artifact binding. "
         "It is not a physics test. Native recordings match archived hashes, but their visual "
         "replay has not been revalidated in this closure run. Original experiments lack raw "
         "per-tick road-distance inputs; those missing data have not been reconstructed.")
    flow.append(PageBreak())
    para("Corrections to research claims", "Title")
    corrections = [
        ("Recorded precision, not bitwise identity",
         "Replace bit-identical wording with identical recorded vehicle-state values at the stored "
         "precision. Vehicle telemetry is rounded to four decimal places and absolute frame IDs "
         "differ. Zero reported error does not establish bitwise identity of internal simulator state."),
        ("Divergence occurs after warm-up",
         "Replace Figure 2's caption: The vertical line marks the 20-tick warm-up cutoff. The "
         "divergent trial peaks at zero-based index 247 (12.4 seconds), after warm-up. The peak "
         "position error is about 0.8794 m and final position error about 0.0054 m. A physics-" 
         "initialization cause has not been established; use repeatable divergence of unresolved cause."),
        ("Episode timing and PASS interpretation",
         "The 300 telemetry samples run from 0.05 to 15.0 seconds: t_i = (i + 1) delta_t. The "
         "episode lasts 15 seconds; the first-to-last sample interval is 14.95 seconds. All 20 "
         "candidates are within 1.0 m position error at every compared step; that position-only "
         "sweep is distinct from passing the combined position, yaw and speed criteria."),
        ("Architecture and provenance scope",
         "The custom executor calls CARLA directly. ScenarioRunner 0.9.16 is a separate checkout "
         "whose commit is recorded. The manifest is custom JSON inspired by W3C PROV, not a "
         "formal PROV-DM serialization. Hashing supports integrity relative to recorded digests; "
         "it does not authenticate authorship or stop an attacker from recomputing a whole bundle."),
        ("Replay and oracle scope",
         "E1 compares independent re-executions. Native recording replay is a separate visual "
         "capability. Off-road detection is a lane-centre distance proxy. Near-miss is inactive "
         "without other-actor traces. The six-second baseline is shorter than the full stuck "
         "observation horizon. Collision callback counts represent contacts, not separate crashes."),
        ("Revision and future-work boundary",
         "Raw oracle-input persistence is a closure revision and must not be attributed to the "
         "September artifacts. Coverage-guided generation, multi-actor discovery, random-testing "
         "comparisons and counterexample minimization remain CP2. Before claiming the revised "
         "pipeline is simulator-validated, run a fresh nominal baseline and native replay.")]
    for heading, text in corrections:
        para(heading, "Heading2")
        para(text)

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor("#c7d3da"))
        canvas.line(50, 38, A4[0] - 50, 38)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(50, 25, "CP1 closure revision | original experiment evidence preserved")
        canvas.drawRightString(A4[0] - 50, 25, str(doc.page))

    SimpleDocTemplate(str(output), pagesize=A4, rightMargin=50, leftMargin=50,
                      topMargin=42, bottomMargin=50,
                      title="CP1 completion and paper corrections",
                      author="CARLA validation factory").build(flow, onFirstPage=footer, onLaterPages=footer)
    print(output)


if __name__ == "__main__":
    main()
