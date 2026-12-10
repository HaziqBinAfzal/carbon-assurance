from io import BytesIO
from decimal import Decimal
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)
from reportlab.lib.enums import TA_LEFT

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    LongTable,
)


GREEN = colors.HexColor("#174E40")
DARK = colors.HexColor("#18322B")
MUTED = colors.HexColor("#64746D")
PALE = colors.HexColor("#EDF5F1")
LINE = colors.HexColor("#D1DDD6")


def generate_pdf(record):

    report = record["report"]

    ghg = report["ghg_protocol"]

    output = BytesIO()

    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=65,
        bottomMargin=52,
        title="Climate Disclosure Report",
        author="Carbon Assurance Platform",
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReportTitle",
        fontName="Helvetica-Bold",
        fontSize=26,
        leading=31,
        textColor=DARK,
        spaceAfter=16,
    ))

    styles.add(ParagraphStyle(
        name="ReportHeading",
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=19,
        textColor=GREEN,
        spaceBefore=14,
        spaceAfter=10,
    ))

    styles.add(ParagraphStyle(
        name="ReportBody",
        fontName="Helvetica",
        fontSize=10,
        leading=15,
        textColor=DARK,
        spaceAfter=7,
        alignment=TA_LEFT,
        splitLongWords=True,
    ))

    styles.add(ParagraphStyle(
        name="ReportSmall",
        fontName="Helvetica",
        fontSize=8,
        leading=12,
        textColor=MUTED,
        spaceAfter=5,
        splitLongWords=True,
    ))

    styles.add(ParagraphStyle(
        name="ReportCell",
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=DARK,
        splitLongWords=True,
    ))

    styles.add(ParagraphStyle(
        name="ReportCellHeader",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=colors.white,
    ))

    story = []

    def paragraph(value, style="ReportBody"):

        return Paragraph(
            escape(str(value)),
            styles[style],
        )

    def text(value, style="ReportBody"):

        story.append(paragraph(value, style))

    def heading(value):

        text(value, "ReportHeading")

    def table(rows, widths):

        cells = []

        for index, row in enumerate(rows):

            style = (
                "ReportCellHeader"
                if index == 0
                else "ReportCell"
            )

            cells.append([
                paragraph(value, style)
                for value in row
            ])

        result = LongTable(
            cells,
            colWidths=widths,
            repeatRows=1,
            hAlign="LEFT",
        )

        result.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), GREEN),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, PALE]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ("LINEBELOW", (0, 0), (-1, 0), .5, LINE),
        ]))

        story.append(result)

        story.append(Spacer(1, 12))

    def amount(value):

        if value is None:
            return "Not available"

        return f"{Decimal(str(value)):,.3f}"

    def footer(canvas, doc):

        width, height = A4

        canvas.saveState()

        canvas.setFillColor(GREEN)

        canvas.rect(
            0, height - 9,
            width, 9,
            fill=1,
            stroke=0,
        )

        canvas.setFont("Helvetica-Bold", 9)

        canvas.drawString(
            42,
            height - 35,
            "CARBON ASSURANCE PLATFORM",
        )

        canvas.setStrokeColor(LINE)

        canvas.line(
            42, 38,
            width - 42, 38,
        )

        canvas.setFillColor(MUTED)

        canvas.setFont("Helvetica", 8)

        canvas.drawString(
            42, 24,
            "SIMULATED DATA | DRAFT | NOT INDEPENDENTLY ASSURED",
        )

        canvas.drawRightString(
            width - 42,
            24,
            f"Page {doc.page}",
        )

        canvas.restoreState()

    text("Climate Disclosure Report", "ReportTitle")

    text(report["company"]["name"])

    period = report["reporting_period"]

    text(
        f"Reporting period: {period['start_date']} "
        f"to {period['end_date']}"
    )

    text("Status: DRAFT - REQUIRES HUMAN REVIEW")

    text(
        "Academic demonstration. This document is not a "
        "statutory filing, regulatory certification or "
        "independent assurance opinion.",
        "ReportSmall",
    )

    heading("01 / Greenhouse gas inventory")

    table([
        ["Emission category", "Emissions (tCO2e)"],
        ["Scope 1 - Direct emissions",
         amount(ghg["scope1_tco2e"])],
        ["Scope 2 - Purchased electricity",
         amount(ghg["scope2_tco2e"])],
        ["Scope 3 - Estimated freight",
         amount(ghg["scope3_tco2e"])],
        ["Known gross emissions",
         amount(ghg["known_gross_total_tco2e"])],
    ], [340, 155])

    text("No carbon credits deducted from gross emissions.")

    text(ghg["calculation"])

    text(ghg["organizational_boundary"])

    text(ghg["scope2_method"])

    text(ghg["scope3_coverage"])

    heading("02 / Regulatory readiness")

    counts = report["regulatory_readiness"]["counts"]

    table(
        [["Assessment status", "Checks"]] +
        [
            [name.replace("_", " ").title(), count]
            for name, count in counts.items()
        ],
        [395, 100],
    )

    text("Legal compliance: Not determined.")

    text("Regulatory applicability requires human review.")

    story.append(PageBreak())

    heading("03 / TCFD disclosure assessment")

    for pillar in report["tcfd"]:

        heading(pillar["pillar"])

        text(
            "Status: "
            + pillar["status"].replace("_", " ").title()
        )

        text("Available information:")

        for item in pillar["available"]:
            text("- " + item)

        text("Outstanding disclosures:")

        for item in pillar["missing"]:
            text("- " + item)

        if pillar.get("note"):
            text(pillar["note"], "ReportSmall")

    story.append(PageBreak())

    heading("04 / Emission factor traceability")

    rows = [[
        "Factor",
        "Scope",
        "Version",
        "kgCO2e / unit",
        "Source",
    ]]

    for factor in ghg["factors"]:

        rows.append([
            factor["id"],
            factor["scope"],
            factor["version"],
            factor["kg_co2e_per_unit"],
            factor["source"],
        ])

    table(rows, [113, 38, 65, 90, 189])

    heading("05 / Activity reconciliation")

    rows = [[
        "Activity",
        "Scope",
        "Quantity",
        "Unit",
        "tCO2e",
    ]]

    for activity in ghg["activity_records"]:

        rows.append([
            activity["activity_id"],
            activity["scope"],
            activity["quantity"],
            activity["unit"],
            amount(activity["emissions_tco2e"]),
        ])

    table(rows, [190, 40, 100, 70, 95])

    story.append(PageBreak())

    heading("06 / Regulatory screening details")

    table(
        [["Reference", "Requirement", "Status"]] +
        [
            [
                item["id"],
                item["requirement"],
                item["status"].replace("_", " "),
            ]
            for item in report["regulatory_readiness"]["checks"]
        ],
        [75, 280, 140],
    )

    heading("07 / Evidence provenance")

    for label, value in [
        ("Report ID", record["id"]),
        ("Report SHA-256", record["report_sha256"]),
        ("Evidence snapshot", record["snapshot_id"]),
        ("Evidence SHA-256",
         report["evidence"]["content_sha256"]),
        ("Signing algorithm", "Ed25519"),
        ("Public key fingerprint", record["key_id"]),
        ("Generated by", record["generated_by"]),
        ("Archived at", record["created_at"]),
    ]:

        text(label)

        text(value, "ReportSmall")

    text(
        "The companion signed JSON authenticates the "
        "canonical report content. This PDF is a "
        "human-readable representation, not a digitally "
        "signed PDF document.",
        "ReportSmall",
    )

    heading("08 / Reporting limitations")

    for limitation in report["limitations"]:
        text("- " + limitation, "ReportSmall")

    heading("09 / Standards references")

    for reference in report["references"]:

        text(reference["name"])

        text(reference["url"], "ReportSmall")

    document.build(
        story,
        onFirstPage=footer,
        onLaterPages=footer,
    )

    return output.getvalue()
