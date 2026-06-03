"""
pdf_generator.py
----------------
Pure rendering engine. Contains zero vendor-specific values.
Branding is resolved by calling vendor_router.get_branding(vendor_id).
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_CENTER
from datetime import datetime

from vendor_router import get_branding


def generate_quote_pdf(pdf_data: dict, output_path: str, vendor_id: str = "") -> None:
    """
    Generate a professional quote/invoice PDF from structured data.
    Branding is looked up from vendors.json via vendor_router.get_branding().
    """
    branding = get_branding(vendor_id)
    if branding is None:
        print(f"  ⚠️  vendor_id '{vendor_id}' not found in VENDOR_BRANDING — using default")

    BRAND_COLOR  = branding["brand"]
    ACCENT_COLOR = branding["accent"]

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm,   bottomMargin=2*cm,
    )
    story = []

    # --- Header ---
    company_style = ParagraphStyle(
        "company", fontSize=20, textColor=BRAND_COLOR,
        spaceAfter=6,             # increased from 2
        fontName="Helvetica-Bold"
    )
    tagline_style = ParagraphStyle(
        "tagline", fontSize=9, textColor=colors.grey,
        spaceAfter=8              # increased from 12 to controlled spacing
    )
    story.append(Paragraph(branding["display_name"], company_style))
    if branding["contact"]:
        story.append(Paragraph(branding["contact"], tagline_style))
    story.append(Spacer(1, 0.3*cm))        # explicit gap before the line
    story.append(HRFlowable(width="100%", thickness=2, color=BRAND_COLOR))
    story.append(Spacer(1, 0.4*cm))        # gap after the line

    # --- Document Type Banner ---
    story.append(Paragraph(
        pdf_data.get("document_type", "Quote").upper(),
        ParagraphStyle("banner", fontSize=16, textColor=BRAND_COLOR,
                       fontName="Helvetica-Bold", spaceAfter=12),
    ))

    # --- Meta Info Table ---
    reference_prefix = "".join(w[0] for w in branding["display_name"].split()[:3]).upper()
    meta_table = Table([
        ["Prepared for:", pdf_data.get("client_name", "Valued Client")],
        ["Event Date:",   pdf_data.get("event_date", "TBC")],
        ["Issued On:",    datetime.now().strftime("%d %B %Y")],
        ["Reference:",    f"{reference_prefix}-{datetime.now().strftime('%Y%m%d%H%M')}"],
    ], colWidths=[4*cm, 12*cm])
    meta_table.setStyle(TableStyle([
        ("FONTNAME",      (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 10),
        ("TEXTCOLOR",     (0, 0), (0, -1), BRAND_COLOR),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 0.6*cm))

    # --- Line Items Table ---
    rows = [["Description", "Qty", "Unit Price (SGD)", "Total (SGD)"]]
    for item in pdf_data.get("items", []):
        rows.append([
            item.get("description", ""),
            str(item.get("quantity", "")),
            f"{item.get('unit_price', 0):,.2f}",
            f"{item.get('total', 0):,.2f}",
        ])
    items_table = Table(rows, colWidths=[9*cm, 2*cm, 4*cm, 3.5*cm])
    items_table.setStyle(TableStyle([
        ("BACKGROUND",     (0, 0),  (-1, 0),  BRAND_COLOR),
        ("TEXTCOLOR",      (0, 0),  (-1, 0),  colors.white),
        ("FONTNAME",       (0, 0),  (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",       (0, 0),  (-1, 0),  10),
        ("ALIGN",          (1, 0),  (-1, -1), "RIGHT"),
        ("FONTSIZE",       (0, 1),  (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1),  (-1, -1), [colors.white, colors.HexColor("#F5F5F5")]),
        ("GRID",           (0, 0),  (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
        ("BOTTOMPADDING",  (0, 0),  (-1, -1), 6),
        ("TOPPADDING",     (0, 0),  (-1, -1), 6),
        ("LEFTPADDING",    (0, 0),  (-1, -1), 8),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 0.4*cm))

    # --- Totals Block ---
    subtotal    = pdf_data.get("subtotal", 0)
    tax_rate    = pdf_data.get("tax_rate", 0.09)
    tax_amount  = pdf_data.get("tax_amount", subtotal * tax_rate)
    grand_total = pdf_data.get("grand_total", subtotal + tax_amount)

    totals_table = Table([
        ["", "Subtotal:",                    f"SGD {subtotal:,.2f}"],
        ["", f"GST ({int(tax_rate*100)}%):", f"SGD {tax_amount:,.2f}"],
        ["", "GRAND TOTAL:",                 f"SGD {grand_total:,.2f}"],
    ], colWidths=[9*cm, 4*cm, 3.5*cm])
    totals_table.setStyle(TableStyle([
        ("ALIGN",         (1, 0),  (-1, -1), "RIGHT"),
        ("FONTNAME",      (1, 2),  (-1, 2),  "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0),  (-1, -1), 10),
        ("FONTSIZE",      (1, 2),  (-1, 2),  12),
        ("TEXTCOLOR",     (1, 2),  (-1, 2),  BRAND_COLOR),
        ("LINEABOVE",     (1, 2),  (-1, 2),  1.5, BRAND_COLOR),
        ("BOTTOMPADDING", (0, 0),  (-1, -1), 5),
    ]))
    story.append(totals_table)

    # --- Notes ---
    notes = pdf_data.get("notes", "")
    if notes:
        story.append(Spacer(1, 0.6*cm))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
        story.append(Spacer(1, 0.2*cm))
        story.append(Paragraph(f"<b>Notes:</b> {notes}", ParagraphStyle(
            "notes", fontSize=8, textColor=colors.grey, leading=12,
        )))

    # --- Footer ---
    story.append(Spacer(1, 1*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT_COLOR))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(branding["footer"], ParagraphStyle(
        "footer", fontSize=8, textColor=colors.grey, alignment=TA_CENTER,
    )))

    doc.build(story)
    print(f"  ✅ PDF generated: {output_path}")