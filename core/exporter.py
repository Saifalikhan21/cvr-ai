"""
Exporter — Professional Excel and PDF export for CVR reports.
"""

import io
import os
import glob
from datetime import datetime
from typing import Optional

import pandas as pd


# ---------------------------------------------------------------------------
# Unicode font helper for fpdf2
# ---------------------------------------------------------------------------
def _setup_unicode_font(pdf):
    """
    Register a Unicode TTF font (DejaVu Sans) so €, £ etc. render correctly.
    Searches common locations including fpdf2's own bundled fonts.
    Falls back to Helvetica if no TTF is found (€ will be replaced with EUR).
    Returns the font family name to use.
    """
    search_paths = [
        # fpdf2 may bundle fonts
        os.path.join(os.path.dirname(__import__("fpdf").__file__), "fonts"),
        # Linux
        "/usr/share/fonts/truetype/dejavu",
        "/usr/share/fonts/TTF",
        # macOS
        "/System/Library/Fonts",
        "/Library/Fonts",
        os.path.expanduser("~/Library/Fonts"),
        # Windows
        r"C:\Windows\Fonts",
    ]

    for folder in search_paths:
        if not os.path.isdir(folder):
            continue
        # Look for DejaVuSans (best Unicode coverage)
        for name in ("DejaVuSans.ttf", "DejaVuSansCondensed.ttf"):
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                bold_path = path.replace(".ttf", "-Bold.ttf")
                italic_path = path.replace(".ttf", "-Oblique.ttf")
                pdf.add_font("CVRFont", "", path, uni=True)
                if os.path.isfile(bold_path):
                    pdf.add_font("CVRFont", "B", bold_path, uni=True)
                else:
                    pdf.add_font("CVRFont", "B", path, uni=True)
                if os.path.isfile(italic_path):
                    pdf.add_font("CVRFont", "I", italic_path, uni=True)
                else:
                    pdf.add_font("CVRFont", "I", path, uni=True)
                return "CVRFont"

        # Also try any DejaVu*.ttf via glob
        matches = glob.glob(os.path.join(folder, "DejaVu*.ttf"))
        if matches:
            regular = None
            bold = None
            italic = None
            for m in matches:
                base = os.path.basename(m).lower()
                if "sans" in base and "condensed" not in base:
                    if "bold" in base and "oblique" not in base:
                        bold = m
                    elif "oblique" in base and "bold" not in base:
                        italic = m
                    elif "bold" not in base and "oblique" not in base and "extra" not in base:
                        regular = m
            if regular:
                pdf.add_font("CVRFont", "", regular, uni=True)
                pdf.add_font("CVRFont", "B", bold or regular, uni=True)
                pdf.add_font("CVRFont", "I", italic or regular, uni=True)
                return "CVRFont"

    # No TTF found — fall back to Helvetica
    return "Helvetica"


def _safe_currency_symbol(cs: str, font_family: str) -> str:
    """If using Helvetica (non-Unicode), replace € with EUR."""
    if font_family == "Helvetica" and cs == "€":
        return "EUR "
    return cs


def _sanitise_text(text: str, font_family: str) -> str:
    """Replace Unicode characters that Helvetica (latin-1) can't render."""
    if font_family != "Helvetica":
        return text
    # Replace common Unicode chars that appear in QS reports
    replacements = {
        "€": "EUR ",
        "£": "GBP ",
        "▲": "+",
        "▼": "-",
        "→": "->",
        "←": "<-",
        "—": "-",
        "–": "-",
        "\u2018": "'",   # left single quote
        "\u2019": "'",   # right single quote
        "\u201c": '"',   # left double quote
        "\u201d": '"',   # right double quote
        "\u2022": "*",   # bullet
        "\u2026": "...", # ellipsis
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    # Strip any remaining non-latin-1 characters
    try:
        text.encode("latin-1")
    except UnicodeEncodeError:
        text = text.encode("latin-1", errors="replace").decode("latin-1")
    return text


# ---------------------------------------------------------------------------
# Excel Export
# ---------------------------------------------------------------------------
def export_excel(
    cvr: pd.DataFrame,
    summary: dict,
    project_info: dict,
    movement_data: dict = None,
    narrative: str = "",
    risks: list = None,
    currency: str = "EUR",
) -> io.BytesIO:
    """
    Generate a professional Excel workbook with multiple tabs.
    Returns a BytesIO object containing the .xlsx file.
    """
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, numbers
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    cs = {"EUR": "€", "GBP": "£", "USD": "$"}.get(currency, currency)

    # Colour definitions
    navy = "1A2332"
    white_font = Font(color="FFFFFF", bold=True, size=11)
    header_fill = PatternFill(start_color=navy, end_color=navy, fill_type="solid")
    green_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    amber_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    red_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    bold_font = Font(bold=True, size=11)
    normal_font = Font(size=11)
    title_font = Font(bold=True, size=14, color=navy)
    subtitle_font = Font(bold=True, size=12, color=navy)
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )
    money_format = f'#,##0'

    rag_fills = {"GREEN": green_fill, "AMBER": amber_fill, "RED": red_fill}

    # ---- Summary Tab ----
    ws = wb.active
    ws.title = "CVR Summary"
    ws.sheet_properties.tabColor = navy

    # Header
    ws.merge_cells("A1:H1")
    ws["A1"] = f"COST VALUE RECONCILIATION — {project_info.get('project_name', 'Project')}"
    ws["A1"].font = title_font
    ws["A1"].alignment = Alignment(horizontal="left")

    ws.merge_cells("A2:H2")
    ws["A2"] = (
        f"Reporting Period: {project_info.get('reporting_period', '')} | "
        f"Prepared: {datetime.now().strftime('%d %B %Y')} | "
        f"By: {project_info.get('prepared_by', '')}"
    )
    ws["A2"].font = Font(size=10, italic=True, color="666666")

    # Summary metrics
    row = 4
    metrics = [
        ("Total Contract Value", summary["total_contract_value"]),
        ("Total Anticipated Final Value", summary["total_anticipated_final_value"]),
        ("Total Anticipated Final Cost", summary["total_anticipated_final_cost"]),
        ("Total Margin", summary["total_margin"]),
        ("Margin %", summary["total_margin_pct"]),
        ("Total Variance vs Budget", summary["total_variance"]),
        ("Variance %", summary["total_variance_pct"]),
        ("Overall RAG", summary["overall_rag"]),
    ]

    ws[f"A{row}"] = "PROJECT SUMMARY"
    ws[f"A{row}"].font = subtitle_font
    row += 1

    for label, value in metrics:
        ws[f"A{row}"] = label
        ws[f"A{row}"].font = bold_font
        if isinstance(value, str):
            ws[f"B{row}"] = value
            if value in rag_fills:
                ws[f"B{row}"].fill = rag_fills[value]
        elif "%" in label:
            ws[f"B{row}"] = f"{value:.1f}%"
        else:
            ws[f"B{row}"] = value
            ws[f"B{row}"].number_format = money_format
        ws[f"B{row}"].font = normal_font
        row += 1

    # Main CVR table
    row += 2
    ws[f"A{row}"] = "CVR DETAIL"
    ws[f"A{row}"].font = subtitle_font
    row += 1

    headers = [
        "Cost Heading", "Budget", "Anticipated Final Value", "Anticipated Final Cost",
        "Variance", "Margin", "Margin %", "RAG",
    ]

    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col_idx, value=header)
        cell.font = white_font
        cell.fill = header_fill
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="center", wrap_text=True)

    row += 1
    for _, data_row in cvr.iterrows():
        values = [
            data_row["Cost Heading"],
            data_row["Budget"],
            data_row["Anticipated Final Value"],
            data_row["Anticipated Final Cost"],
            data_row["Variance"],
            data_row["Margin"],
            round(data_row["Margin %"], 1),
            data_row["RAG"],
        ]
        rag = data_row["RAG"]
        for col_idx, val in enumerate(values, 1):
            cell = ws.cell(row=row, column=col_idx, value=val)
            cell.border = thin_border
            cell.font = normal_font
            if col_idx in (2, 3, 4, 5, 6):
                cell.number_format = money_format
            if col_idx == 7:
                cell.number_format = "0.0"
            if rag in rag_fills:
                cell.fill = rag_fills[rag]
        row += 1

    # Totals row
    totals = [
        "TOTAL",
        summary["total_budget"],
        summary["total_anticipated_final_value"],
        summary["total_anticipated_final_cost"],
        summary["total_variance"],
        summary["total_margin"],
        summary["total_margin_pct"],
        summary["overall_rag"],
    ]
    for col_idx, val in enumerate(totals, 1):
        cell = ws.cell(row=row, column=col_idx, value=val)
        cell.font = bold_font
        cell.border = thin_border
        if col_idx in (2, 3, 4, 5, 6):
            cell.number_format = money_format

    # Set column widths
    widths = [30, 18, 22, 22, 18, 18, 12, 10]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # ---- Movement Tab ----
    if movement_data:
        ws2 = wb.create_sheet("Movement Analysis")
        ws2.sheet_properties.tabColor = "F59E0B"

        ws2["A1"] = "MOVEMENT ANALYSIS"
        ws2["A1"].font = title_font

        mvmt_df = movement_data["movement_df"]
        mvmt_headers = [
            "Cost Heading", "AFC (Current)", "AFC (Previous)", "Cost Movement",
            "AFV (Current)", "AFV (Previous)", "Value Movement",
            "Margin % (Current)", "Margin % (Previous)", "Margin % Movement", "Significant",
        ]

        row = 3
        for col_idx, header in enumerate(mvmt_headers, 1):
            cell = ws2.cell(row=row, column=col_idx, value=header)
            cell.font = white_font
            cell.fill = header_fill
            cell.border = thin_border

        row = 4
        for _, data_row in mvmt_df.iterrows():
            values = [
                data_row["Cost Heading"],
                data_row["Anticipated Final Cost_current"],
                data_row["Anticipated Final Cost_previous"],
                data_row["Cost Movement"],
                data_row["Anticipated Final Value_current"],
                data_row["Anticipated Final Value_previous"],
                data_row["Value Movement"],
                round(data_row["Margin %_current"], 1),
                round(data_row["Margin %_previous"], 1),
                round(data_row["Margin % Movement"], 1),
                "YES" if data_row["Significant"] else "",
            ]
            for col_idx, val in enumerate(values, 1):
                cell = ws2.cell(row=row, column=col_idx, value=val)
                cell.border = thin_border
                if col_idx in (2, 3, 4, 5, 6, 7):
                    cell.number_format = money_format
                if data_row["Significant"]:
                    cell.fill = amber_fill
            row += 1

        for i in range(1, 12):
            ws2.column_dimensions[get_column_letter(i)].width = 20

    # ---- Risk Register Tab ----
    if risks:
        ws3 = wb.create_sheet("Risk Register")
        ws3.sheet_properties.tabColor = "EF4444"

        ws3["A1"] = "RISK REGISTER"
        ws3["A1"].font = title_font

        risk_headers = ["Risk", "Package", "Exposure", "Likelihood", "Severity", "Actions"]
        row = 3
        for col_idx, header in enumerate(risk_headers, 1):
            cell = ws3.cell(row=row, column=col_idx, value=header)
            cell.font = white_font
            cell.fill = header_fill
            cell.border = thin_border

        row = 4
        for risk in risks:
            values = [
                risk["risk"],
                risk["package"],
                risk["exposure"],
                risk["likelihood"],
                risk["severity"],
                "; ".join(risk.get("actions", [])),
            ]
            for col_idx, val in enumerate(values, 1):
                cell = ws3.cell(row=row, column=col_idx, value=val)
                cell.border = thin_border
                if col_idx == 3:
                    cell.number_format = money_format
                if risk["rag"] == "RED":
                    cell.fill = red_fill
                elif risk["rag"] == "AMBER":
                    cell.fill = amber_fill
            row += 1

        ws3.column_dimensions["A"].width = 50
        ws3.column_dimensions["B"].width = 20
        ws3.column_dimensions["C"].width = 15
        ws3.column_dimensions["D"].width = 12
        ws3.column_dimensions["E"].width = 12
        ws3.column_dimensions["F"].width = 60

    # Save to BytesIO
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


# ---------------------------------------------------------------------------
# PDF Export — One-Page Executive Summary
# ---------------------------------------------------------------------------
def export_pdf_summary(
    cvr: pd.DataFrame,
    summary: dict,
    project_info: dict,
    narrative: str = "",
    risks: list = None,
    movement_data: dict = None,
    priority_actions: list = None,
    currency: str = "EUR",
) -> io.BytesIO:
    """
    Generate a one-page PDF executive summary.
    This is what goes to the Commercial Director.
    """
    from fpdf import FPDF

    cs = {"EUR": "€", "GBP": "£", "USD": "$"}.get(currency, currency)

    # We need to set up font before defining the class that uses it,
    # so create the PDF first, add font, then use it.
    pdf = FPDF()
    font = _setup_unicode_font(pdf)
    cs = _safe_currency_symbol(cs, font)

    # Pre-sanitise all project info strings for the PDF
    _pdf_project_name = _sanitise_text(project_info.get("project_name", "Project"), font)
    _pdf_period = _sanitise_text(project_info.get("reporting_period", ""), font)
    _pdf_prepared = _sanitise_text(project_info.get("prepared_by", ""), font)

    class CVRReport(FPDF):
        def header(self):
            self.set_fill_color(26, 35, 50)  # navy
            self.rect(0, 0, 210, 28, "F")
            self.set_font(font, "B", 16)
            self.set_text_color(255, 255, 255)
            self.set_xy(10, 6)
            self.cell(0, 8, "COST VALUE RECONCILIATION", ln=True)
            self.set_font(font, "", 9)
            self.set_xy(10, 15)
            self.cell(0, 5, _pdf_project_name, ln=True)
            self.set_xy(10, 20)
            self.cell(0, 5, f"{_pdf_period}  |  {datetime.now().strftime('%d %B %Y')}  |  {_pdf_prepared}")

        def footer(self):
            self.set_y(-12)
            self.set_font(font, "I", 7)
            self.set_text_color(128, 128, 128)
            self.cell(0, 4, "Generated by CVR AI - cvr-ai.streamlit.app", align="C")
            self.set_font(font, "", 6)
            self.cell(0, 4, "Built by Saif Ali Khan | linkedin.com/in/saif-ali-b5b127172", align="C")

    # Recreate with the proper class
    pdf = CVRReport()
    _setup_unicode_font(pdf)  # re-register font on the actual instance
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()
    pdf.set_text_color(26, 35, 50)

    y = 32

    # Summary metrics bar
    pdf.set_font(font, "B", 8)
    pdf.set_fill_color(245, 247, 250)
    box_w = 46
    gap = 2
    x = 6

    metric_boxes = [
        ("CONTRACT VALUE", f"{cs}{summary['total_contract_value']:,.0f}"),
        ("ANTICIPATED COST", f"{cs}{summary['total_anticipated_final_cost']:,.0f}"),
        ("MARGIN", f"{cs}{summary['total_margin']:,.0f} ({summary['total_margin_pct']:.1f}%)"),
        ("VARIANCE", f"{cs}{summary['total_variance']:,.0f} ({summary['total_variance_pct']:.1f}%)"),
    ]

    for label, value in metric_boxes:
        pdf.set_xy(x, y)
        pdf.set_fill_color(245, 247, 250)
        pdf.rect(x, y, box_w, 14, "F")
        pdf.set_font(font, "", 6)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(box_w, 5, label, align="C")
        pdf.set_xy(x, y + 5)
        pdf.set_font(font, "B", 10)
        pdf.set_text_color(26, 35, 50)
        pdf.cell(box_w, 8, value, align="C")
        x += box_w + gap

    # RAG indicator
    rag = summary["overall_rag"]
    rag_colors = {"GREEN": (34, 197, 94), "AMBER": (245, 158, 11), "RED": (239, 68, 68)}
    r, g, b = rag_colors.get(rag, (100, 100, 100))
    pdf.set_fill_color(r, g, b)
    pdf.rect(x - 2, y, 12, 14, "F")
    pdf.set_xy(x - 2, y + 3)
    pdf.set_font(font, "B", 7)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(12, 8, rag, align="C")

    y += 18
    pdf.set_text_color(26, 35, 50)

    # Executive summary
    pdf.set_xy(6, y)
    pdf.set_font(font, "B", 9)
    pdf.cell(0, 5, "EXECUTIVE SUMMARY")
    y += 6
    pdf.set_xy(6, y)
    pdf.set_font(font, "", 7.5)
    # Wrap narrative — sanitise for Helvetica if needed
    narrative_text = narrative[:600] if narrative else "No narrative generated."
    narrative_text = _sanitise_text(narrative_text, font)
    pdf.multi_cell(198, 3.5, narrative_text)
    y = pdf.get_y() + 3

    # Compact CVR table
    pdf.set_xy(6, y)
    pdf.set_font(font, "B", 9)
    pdf.cell(0, 5, "CVR SUMMARY")
    y += 6

    # Table header
    col_widths = [44, 22, 28, 28, 20, 18, 14, 10]
    headers = ["Package", "Budget", "Antic. Value", "Antic. Cost", "Variance", "Margin", "%", "RAG"]

    pdf.set_xy(6, y)
    pdf.set_fill_color(26, 35, 50)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(font, "B", 6.5)
    x = 6
    for i, h in enumerate(headers):
        pdf.set_xy(x, y)
        pdf.cell(col_widths[i], 4.5, h, border=1, fill=True, align="C")
        x += col_widths[i]
    y += 4.5

    # Table rows
    pdf.set_font(font, "", 6)
    for _, row in cvr.iterrows():
        x = 6
        rag = row["RAG"]
        rc = rag_colors.get(rag, (200, 200, 200))

        values = [
            row["Cost Heading"],
            f"{cs}{row['Budget']:,.0f}",
            f"{cs}{row['Anticipated Final Value']:,.0f}",
            f"{cs}{row['Anticipated Final Cost']:,.0f}",
            f"{cs}{row['Variance']:,.0f}",
            f"{cs}{row['Margin']:,.0f}",
            f"{row['Margin %']:.1f}",
            rag,
        ]

        # Set row fill based on RAG
        if rag == "RED":
            pdf.set_fill_color(254, 226, 226)
        elif rag == "AMBER":
            pdf.set_fill_color(254, 243, 199)
        else:
            pdf.set_fill_color(255, 255, 255)

        pdf.set_text_color(26, 35, 50)
        for i, val in enumerate(values):
            pdf.set_xy(x, y)
            align = "L" if i == 0 else "R"
            if i == 7:
                align = "C"
                pdf.set_fill_color(*rc)
                pdf.set_text_color(255, 255, 255)
                pdf.set_font(font, "B", 5.5)
            pdf.cell(col_widths[i], 4, str(val), border=1, fill=True, align=align)
            if i == 7:
                pdf.set_text_color(26, 35, 50)
                pdf.set_font(font, "", 6)
            x += col_widths[i]
        y += 4

        if y > 260:
            break  # Stay on one page

    # Totals row
    x = 6
    pdf.set_font(font, "B", 6)
    pdf.set_fill_color(240, 240, 240)
    totals = [
        "TOTAL",
        f"{cs}{summary['total_budget']:,.0f}",
        f"{cs}{summary['total_anticipated_final_value']:,.0f}",
        f"{cs}{summary['total_anticipated_final_cost']:,.0f}",
        f"{cs}{summary['total_variance']:,.0f}",
        f"{cs}{summary['total_margin']:,.0f}",
        f"{summary['total_margin_pct']:.1f}",
        summary["overall_rag"],
    ]
    for i, val in enumerate(totals):
        pdf.set_xy(x, y)
        pdf.cell(col_widths[i], 4.5, str(val), border=1, fill=True, align="L" if i == 0 else "R" if i < 7 else "C")
        x += col_widths[i]
    y += 7

    # Top risks and actions (if space)
    if y < 240 and risks:
        pdf.set_xy(6, y)
        pdf.set_font(font, "B", 9)
        pdf.set_text_color(26, 35, 50)
        pdf.cell(95, 5, "TOP RISKS")

        if priority_actions:
            pdf.set_xy(105, y)
            pdf.cell(95, 5, "PRIORITY ACTIONS")

        y += 6
        pdf.set_font(font, "", 7)

        actions_start_y = y  # remember where the two-column section starts

        for i, risk in enumerate(risks[:3]):
            if y > 275:
                break
            pdf.set_xy(6, y)
            risk_text = _sanitise_text(f"{i+1}. {risk['risk'][:80]} - Exposure: {cs}{risk['exposure']:,.0f}", font)
            pdf.multi_cell(95, 3.5, risk_text)
            y = max(pdf.get_y(), y + 7)

        if priority_actions:
            ay = actions_start_y
            for i, action in enumerate(priority_actions[:3]):
                if ay > 275:
                    break
                pdf.set_xy(105, ay)
                action_text = _sanitise_text(f"{i+1}. {action[:100]}", font)
                pdf.multi_cell(95, 3.5, action_text)
                ay = max(pdf.get_y(), ay + 7)
            y = max(y, ay)

    # Movement summary (1 line if present)
    if movement_data and y < 278:
        y = max(y, pdf.get_y()) + 2
        pdf.set_xy(6, y)
        pdf.set_font(font, "I", 7)
        mvmt = movement_data["margin_pct_movement"]
        direction = "+" if mvmt > 0 else "-"
        pdf.cell(
            0, 4,
            f"Movement: Margin {direction} {abs(mvmt):.1f}% from last period "
            f"({movement_data['packages_improved']} improved, "
            f"{movement_data['packages_deteriorated']} deteriorated)",
        )

    buffer = io.BytesIO()
    pdf.output(buffer)
    buffer.seek(0)
    return buffer


# ---------------------------------------------------------------------------
# PDF Export — Full Report
# ---------------------------------------------------------------------------
def export_pdf_full(
    cvr: pd.DataFrame,
    summary: dict,
    project_info: dict,
    narrative: str = "",
    package_commentaries: dict = None,
    risks: list = None,
    movement_data: dict = None,
    priority_actions: list = None,
    currency: str = "EUR",
) -> io.BytesIO:
    """Generate a full multi-page PDF report."""
    from fpdf import FPDF

    cs = {"EUR": "€", "GBP": "£", "USD": "$"}.get(currency, currency)

    # Determine font (Unicode or fallback)
    _tmp = FPDF()
    font = _setup_unicode_font(_tmp)
    cs = _safe_currency_symbol(cs, font)
    del _tmp

    # Pre-sanitise project info for PDF
    _pdf_project_name = _sanitise_text(project_info.get("project_name", "Project"), font)
    _pdf_period = _sanitise_text(project_info.get("reporting_period", ""), font)
    _pdf_prepared = _sanitise_text(project_info.get("prepared_by", ""), font)

    class FullReport(FPDF):
        def header(self):
            self.set_fill_color(26, 35, 50)
            self.rect(0, 0, 210, 15, "F")
            self.set_font(font, "B", 10)
            self.set_text_color(255, 255, 255)
            self.set_xy(10, 4)
            self.cell(0, 7, f"CVR - {_pdf_project_name}")
            self.set_xy(150, 4)
            self.set_font(font, "", 8)
            self.cell(0, 7, _pdf_period)

        def footer(self):
            self.set_y(-12)
            self.set_font(font, "I", 7)
            self.set_text_color(128, 128, 128)
            self.cell(0, 4, f"Page {self.page_no()} | CVR AI - Built by Saif Ali Khan | linkedin.com/in/saif-ali-b5b127172", align="C")

    pdf = FullReport()
    _setup_unicode_font(pdf)  # register font on the actual instance
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_text_color(26, 35, 50)

    # Title page info
    pdf.set_xy(10, 22)
    pdf.set_font(font, "B", 16)
    pdf.cell(0, 10, "Cost Value Reconciliation Report", ln=True)
    pdf.set_font(font, "", 10)
    pdf.cell(0, 6, f"Prepared: {datetime.now().strftime('%d %B %Y')}", ln=True)
    pdf.cell(0, 6, f"Prepared by: {_pdf_prepared}", ln=True)
    pdf.ln(5)

    # Executive summary
    pdf.set_font(font, "B", 12)
    pdf.cell(0, 8, "1. Executive Summary", ln=True)
    pdf.set_font(font, "", 9)
    pdf.multi_cell(0, 4.5, _sanitise_text(narrative or "No narrative generated.", font))
    pdf.ln(5)

    # Package commentary
    if package_commentaries:
        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, "2. Package Commentary", ln=True)
        for heading, commentary in package_commentaries.items():
            pdf.set_font(font, "B", 10)
            pdf.cell(0, 6, _sanitise_text(heading, font), ln=True)
            pdf.set_font(font, "", 9)
            pdf.multi_cell(0, 4.5, _sanitise_text(commentary, font))
            pdf.ln(3)

    # Risk register
    if risks:
        pdf.add_page()
        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, "3. Risk Register", ln=True)
        pdf.ln(3)

        for risk in risks:
            pdf.set_font(font, "B", 9)
            pdf.set_fill_color(254, 226, 226) if risk["rag"] == "RED" else pdf.set_fill_color(254, 243, 199)
            pdf.cell(0, 5, _sanitise_text(f"  {risk['risk']}", font), ln=True, fill=True)
            pdf.set_font(font, "", 8)
            pdf.cell(0, 4, _sanitise_text(f"  Exposure: {cs}{risk['exposure']:,.0f} | Likelihood: {risk['likelihood']}", font), ln=True)
            if risk.get("actions"):
                for action in risk["actions"]:
                    pdf.cell(0, 4, _sanitise_text(f"    -> {action}", font), ln=True)
            pdf.ln(2)

    # Priority actions
    if priority_actions:
        pdf.ln(5)
        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, "4. Priority Actions", ln=True)
        pdf.set_font(font, "", 9)
        for i, action in enumerate(priority_actions, 1):
            pdf.cell(0, 5, _sanitise_text(f"  {i}. {action}", font), ln=True)

    buffer = io.BytesIO()
    pdf.output(buffer)
    buffer.seek(0)
    return buffer
