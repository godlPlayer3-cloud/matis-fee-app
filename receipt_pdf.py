"""
Generates a fee receipt PDF that mirrors the MATIS Career Institute
sample receipt layout: header with logo, institute details, a bordered
info table, and an 'In Words' row with the auth signature line.
"""
import io
import os

from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Table, TableStyle,
    Paragraph, Spacer, Image
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

BASEDIR = os.path.abspath(os.path.dirname(__file__))
LOGO_PATH = os.path.join(BASEDIR, "static", "images", "logo.png")

NAVY = colors.HexColor("#13294b")
GOLD = colors.HexColor("#c9a227")

# Register fonts that include the Indian Rupee glyph (U+20B9). The default
# Helvetica/Times base-14 fonts in ReportLab do NOT include this glyph and
# render it as a black box, so we use DejaVu fonts instead, which are
# bundled with most Linux distros (including Render's build image).
_DEJAVU_DIR = "/usr/share/fonts/truetype/dejavu"
_FONT_FILES = {
    "DejaVuSans": "DejaVuSans.ttf",
    "DejaVuSans-Bold": "DejaVuSans-Bold.ttf",
    "DejaVuSans-Oblique": "DejaVuSans-Oblique.ttf",
    "DejaVuSerif": "DejaVuSerif.ttf",
    "DejaVuSerif-Bold": "DejaVuSerif-Bold.ttf",
}

FONT_REGULAR = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_OBLIQUE = "Helvetica-Oblique"
FONT_TITLE = "Times-Bold"

try:
    for _registered, _file in _FONT_FILES.items():
        _path = os.path.join(_DEJAVU_DIR, _file)
        if os.path.exists(_path):
            pdfmetrics.registerFont(TTFont(_registered, _path))
    FONT_REGULAR = "DejaVuSans"
    FONT_BOLD = "DejaVuSans-Bold"
    FONT_OBLIQUE = "DejaVuSans-Oblique"
    FONT_TITLE = "DejaVuSerif-Bold"
except Exception:
    # Fall back to base-14 fonts (rupee symbol may render incorrectly)
    pass


def generate_receipt_pdf(student, payment, amount_words, institute):
    buffer = io.BytesIO()

    page_width, page_height = A5
    margin = 10 * mm

    doc = BaseDocTemplate(
        buffer,
        pagesize=A5,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
    )
    frame = Frame(margin, margin, page_width - 2 * margin, page_height - 2 * margin, id="main")
    doc.addPageTemplates([PageTemplate(id="receipt", frames=[frame])])

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleStyle", parent=styles["Title"], fontName=FONT_TITLE,
        fontSize=18, leading=20, alignment=TA_CENTER, textColor=NAVY, spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "SubStyle", parent=styles["Normal"], fontName=FONT_BOLD,
        fontSize=10, leading=12, alignment=TA_CENTER, textColor=NAVY,
    )
    contact_style = ParagraphStyle(
        "ContactStyle", parent=styles["Normal"], fontName=FONT_REGULAR,
        fontSize=8, leading=10, textColor=colors.black,
    )
    cell_label = ParagraphStyle("CellLabel", parent=styles["Normal"], fontName=FONT_BOLD, fontSize=9, leading=11)
    cell_value = ParagraphStyle("CellValue", parent=styles["Normal"], fontName=FONT_REGULAR, fontSize=9, leading=11)
    cell_value_bold = ParagraphStyle("CellValueBold", parent=styles["Normal"], fontName=FONT_BOLD, fontSize=10, leading=12)
    words_style = ParagraphStyle("WordsStyle", parent=styles["Normal"], fontName=FONT_BOLD, fontSize=9, leading=11, alignment=TA_CENTER)
    sign_style = ParagraphStyle("SignStyle", parent=styles["Normal"], fontName=FONT_OBLIQUE, fontSize=9, alignment=TA_RIGHT)

    content_width = page_width - 2 * margin
    elements = []

    # ---- Header: logo + institute name/address/contact ----
    logo_img = None
    if os.path.exists(LOGO_PATH):
        logo_img = Image(LOGO_PATH, width=22 * mm, height=22 * mm)

    header_text = [
        Paragraph(institute["name"], title_style),
        Paragraph(institute["address"], sub_style),
    ]

    contact_table = Table(
        [[
            Paragraph(f'<font color="blue"><u>{institute["website"]}</u></font>', contact_style),
            Paragraph(f'<font color="blue"><u>{institute["email"]}</u></font>', contact_style),
            Paragraph(institute["phone"], contact_style),
        ]],
        colWidths=[content_width * 0.27, content_width * 0.37, content_width * 0.36],
    )
    contact_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (0, 0), "LEFT"),
        ("ALIGN", (1, 0), (1, 0), "CENTER"),
        ("ALIGN", (2, 0), (2, 0), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))

    header_block = Table(
        [[logo_img if logo_img else "", header_text]],
        colWidths=[24 * mm, content_width - 24 * mm],
    )
    header_block.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, 0), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]))

    elements.append(header_block)
    elements.append(Spacer(1, 3))
    elements.append(contact_table)
    elements.append(Spacer(1, 4))

    # Thin navy rule under header
    rule_table = Table([[""]], colWidths=[content_width], rowHeights=[1.2])
    rule_table.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.2, NAVY)]))
    elements.append(rule_table)
    elements.append(Spacer(1, 4))

    border = colors.black
    box = [
        ("BOX", (0, 0), (-1, -1), 0.75, border),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, border),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]

    course_name = student.course.name if student.course else "-"
    reg_date = payment.date.strftime("%d-%m-%Y")

    # Row 1: Reg No | value | Course | value | Date | value
    row1 = [
        Paragraph("Reg No.", cell_label), Paragraph(str(student.reg_no), cell_value),
        Paragraph("Course", cell_label), Paragraph(course_name, cell_value),
        Paragraph("Date", cell_label), Paragraph(reg_date, cell_value),
    ]
    w = content_width
    row1_widths = [w * 0.16, w * 0.18, w * 0.14, w * 0.22, w * 0.12, w * 0.18]

    info_table = Table([row1], colWidths=row1_widths)
    info_table.setStyle(TableStyle(box))
    elements.append(info_table)

    # Row 2: Student's Name (span) | Course Fees | value
    row2 = [
        Paragraph("Student's Name", cell_label),
        Paragraph(student.name, cell_value),
        Paragraph("Course Fees", cell_label),
        Paragraph(f"\u20b9 {student.course_fee:,.2f}", cell_value),
    ]
    row2_widths = [w * 0.26, w * 0.42, w * 0.16, w * 0.16]
    table2 = Table([row2], colWidths=row2_widths)
    table2.setStyle(TableStyle(box))
    elements.append(table2)

    # Row 3: Father's/Guardian's Name (span) | Received Fees | value
    row3 = [
        Paragraph("Father's/Guardian's Name", cell_label),
        Paragraph(student.father_name or "-", cell_value),
        Paragraph("Received Fees", cell_label),
        Paragraph(f"\u20b9 {student.total_paid:,.2f}", cell_value),
    ]
    table3 = Table([row3], colWidths=row2_widths)
    table3.setStyle(TableStyle(box))
    elements.append(table3)

    # Row 4: Paid Amount (big, spans 2 rows visually) | Concession | value
    paid_amount_style = ParagraphStyle("PaidAmt", parent=styles["Normal"], fontName=FONT_BOLD, fontSize=16, leading=18)
    row4a = [
        Paragraph("Paid Amount", cell_label),
        Paragraph(f"\u20b9 {payment.amount_paid:,.0f}", paid_amount_style),
        Paragraph("Concession", cell_label),
        Paragraph(f"\u20b9 {student.concession:,.2f}", cell_value),
    ]
    table4 = Table([row4a], colWidths=row2_widths, rowHeights=[16 * mm])
    table4.setStyle(TableStyle(box))
    elements.append(table4)

    # Row 5: In Words spanning full width
    row5 = [
        Paragraph("In Words", cell_label),
        Paragraph(amount_words, words_style),
    ]
    table5 = Table([row5], colWidths=[w * 0.22, w * 0.78])
    style5 = box + [("ALIGN", (1, 0), (1, 0), "CENTER")]
    table5.setStyle(TableStyle(style5))
    elements.append(table5)

    elements.append(Spacer(1, 16 * mm))

    # Auth signature line
    sign_table = Table([[Paragraph("Auth. Signature", sign_style)]], colWidths=[w])
    sign_table.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (0, 0), 0, colors.white),
    ]))
    elements.append(sign_table)

    notes_style = ParagraphStyle("Notes", parent=styles["Normal"], fontName=FONT_OBLIQUE, fontSize=7, textColor=colors.grey)
    elements.append(Spacer(1, 4))
    elements.append(Paragraph(f"Receipt No: {payment.receipt_no} | Mode: {payment.mode} | Computer generated receipt.", notes_style))

    doc.build(elements)
    buffer.seek(0)
    return buffer
