"""Invoice PDF for a completed crop sale (one per deal). Downloaded by the farmer or the buyer.

Uses the Noto Sans fonts in app/assets/fonts (SIL Open Font License, see OFL.txt) so ₹ and names typed in
Kannada or Hindi print correctly. Kannada/Hindi letters are joined properly when uharfbuzz is installed.
"""
from datetime import timedelta, timezone
from pathlib import Path

from fpdf import FPDF

from .. import config
from ..models import Listing, Selection

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
IST = timezone(timedelta(hours=5, minutes=30), "IST")
GREEN = (22, 101, 52)
LIGHT = (240, 247, 240)
GREY = (90, 90, 90)


def invoice_number(sale: Selection) -> str:
    year = (sale.completed_at or sale.created_at).year
    return f"KN-INV-{year}-{sale.id:05d}"


_ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
         "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _below_1000(n: int) -> str:
    words = []
    if n >= 100:
        words += [_ONES[n // 100], "Hundred"]
        n %= 100
    if n >= 20:
        words.append(_TENS[n // 10])
        n %= 10
    if n:
        words.append(_ONES[n])
    return " ".join(words)


def _indian_words(n: int) -> str:
    """Whole number in words, Indian style (Crore, Lakh, Thousand)."""
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1000)
    parts = []
    if crore:
        parts.append(f"{_indian_words(crore)} Crore")
    if lakh:
        parts.append(f"{_below_1000(lakh)} Lakh")
    if thousand:
        parts.append(f"{_below_1000(thousand)} Thousand")
    if n:
        parts.append(_below_1000(n))
    return " ".join(parts)


def amount_in_words(amount: float) -> str:
    """1,23,45,678.50 -> One Crore Twenty Three Lakh Forty Five Thousand Six Hundred Seventy Eight Rupees
    and Fifty Paise Only."""
    paise_total = round(amount * 100)
    rupees, paise = divmod(paise_total, 100)
    text = f"{_indian_words(rupees) or 'Zero'} Rupees"
    if paise:
        text += f" and {_below_1000(paise)} Paise"
    return text + " Only"


def _inr(v: float) -> str:
    """₹ with Indian digit grouping: 1234567.5 -> ₹12,34,567.50"""
    whole, frac = f"{v:.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"₹{whole}.{frac}"


class _Invoice(FPDF):
    def footer(self):
        self.set_y(-14)
        self.set_font("noto", size=8)
        self.set_text_color(*GREY)
        self.cell(0, 5, f"{config.APP_NAME} · computer-generated invoice, no signature needed · page {self.page_no()}",
                  align="C")


def build_invoice(listing: Listing, sale: Selection, payment=None) -> bytes:
    """`payment` (the escrow record) adds how the money was settled, e.g. a partial refund after a dispute."""
    farmer, buyer = listing.farmer, sale.bidder
    total = round(sale.price_per_kg * sale.quantity_kg, 2)
    refunded = round(payment.refunded_paise / 100, 2) if payment else 0
    when = (sale.completed_at or sale.created_at).replace(tzinfo=timezone.utc).astimezone(IST)

    pdf = _Invoice(format="A4")
    pdf.set_margins(16, 16, 16)
    pdf.set_auto_page_break(True, 20)
    pdf.add_font("noto", "", FONTS / "NotoSans-Regular.ttf")
    pdf.add_font("noto", "B", FONTS / "NotoSans-Bold.ttf")
    pdf.add_font("kannada", "", FONTS / "NotoSansKannada-Regular.ttf")
    pdf.add_font("devanagari", "", FONTS / "NotoSansDevanagari-Regular.ttf")
    pdf.set_fallback_fonts(["kannada", "devanagari"], exact_match=False)
    try:
        import uharfbuzz  # noqa: F401
        pdf.set_text_shaping(True)
    except ImportError:
        pass
    pdf.set_title(f"Invoice {invoice_number(sale)}")
    pdf.set_author(config.APP_NAME)
    pdf.add_page()
    w = pdf.epw

    # Header band
    pdf.set_fill_color(*GREEN)
    pdf.rect(0, 0, pdf.w, 34, style="F")
    pdf.set_xy(16, 9)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("noto", "B", 22)
    pdf.cell(w / 2, 10, config.APP_NAME)
    pdf.set_font("noto", "B", 16)
    pdf.cell(w / 2, 10, "INVOICE", align="R")
    pdf.set_xy(16, 20)
    pdf.set_font("noto", size=9)
    pdf.cell(w / 2, 6, "Crop auction marketplace")
    pdf.cell(w / 2, 6, "Sale of agricultural produce", align="R")

    # Invoice facts
    pdf.set_text_color(0, 0, 0)
    pdf.set_y(42)
    facts = [("Invoice no.", invoice_number(sale)), ("Invoice date", when.strftime("%d %b %Y, %I:%M %p IST")),
             ("Listing", f"#{listing.id}")]
    for label, value in facts:
        pdf.set_font("noto", size=9)
        pdf.set_text_color(*GREY)
        pdf.cell(32, 6, label)
        pdf.set_font("noto", "B", 10)
        pdf.set_text_color(0, 0, 0)
        pdf.cell(0, 6, value, new_x="LMARGIN", new_y="NEXT")

    # Seller and buyer boxes
    pdf.ln(5)
    top = pdf.get_y()
    box_w = (w - 6) / 2

    def party(x: float, title: str, user):
        pdf.set_xy(x, top)
        pdf.set_fill_color(*LIGHT)
        pdf.set_draw_color(200, 220, 200)
        pdf.rect(x, top, box_w, 38, style="DF")
        pdf.set_xy(x + 4, top + 3)
        pdf.set_font("noto", "B", 9)
        pdf.set_text_color(*GREEN)
        pdf.cell(box_w - 8, 5, title)
        pdf.set_text_color(0, 0, 0)
        pdf.set_xy(x + 4, top + 9)
        pdf.set_font("noto", "B", 11)
        pdf.cell(box_w - 8, 6, user.name)
        pdf.set_font("noto", size=9)
        for line in (user.location, f"Phone: {user.phone}", f"Email: {user.email}"):
            pdf.set_xy(x + 4, pdf.get_y() + 6)
            pdf.cell(box_w - 8, 5, line[:70])

    party(pdf.l_margin, "SELLER (FARMER)", farmer)
    party(pdf.l_margin + box_w + 6, "BUYER (BIDDER)", buyer)

    # Items table
    pdf.set_y(top + 46)
    cols = [("Description", w * 0.46, "L"), ("Quantity", w * 0.16, "R"), ("Rate", w * 0.18, "R"),
            ("Amount", w * 0.20, "R")]
    pdf.set_fill_color(*GREEN)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("noto", "B", 10)
    for name, cw, align in cols:
        pdf.cell(cw, 9, f"  {name}  " if align == "L" else f"{name}  ", align=align, fill=True)
    pdf.ln()
    pdf.set_text_color(0, 0, 0)
    desc = listing.crop_name + (f" ({listing.quality_grade})" if listing.quality_grade else "")
    pdf.set_font("noto", size=10)
    row = [f"  {desc}", f"{sale.quantity_kg:g} kg  ", f"{_inr(sale.price_per_kg)} / kg  ", f"{_inr(total)}  "]
    for (_, cw, align), value in zip(cols, row):
        pdf.cell(cw, 10, value, align=align, border="B")
    pdf.ln()
    pdf.set_font("noto", size=8)
    pdf.set_text_color(*GREY)
    pdf.cell(0, 6, f"  Pickup location: {listing.location[:90]}", new_x="LMARGIN", new_y="NEXT")

    # Totals
    pdf.ln(2)
    label_w, value_w = w * 0.30, w * 0.20
    pdf.set_x(pdf.l_margin + w - label_w - value_w)
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("noto", size=10)
    pdf.cell(label_w, 7, "Subtotal", align="R")
    pdf.cell(value_w, 7, f"{_inr(total)}  ", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(pdf.l_margin + w - label_w - value_w)
    if refunded:
        pdf.cell(label_w, 7, "Refunded to buyer (dispute)", align="R")
        pdf.cell(value_w, 7, f"- {_inr(refunded)}  ", align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(pdf.l_margin + w - label_w - value_w)
    final = round(total - refunded, 2)
    pdf.set_fill_color(*LIGHT)
    pdf.set_font("noto", "B", 12)
    pdf.cell(label_w, 10, "Paid to farmer" if payment else "Total payable", align="R", fill=True)
    pdf.cell(value_w, 10, f"{_inr(final)}  ", align="R", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("noto", size=9)
    pdf.multi_cell(0, 5, f"Amount in words: {amount_in_words(final)}")

    # Notes
    pdf.ln(6)
    pdf.set_font("noto", "B", 9)
    pdf.cell(0, 5, "Notes", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("noto", size=8.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 4.5,
                   "Price and quantity are as agreed in the KrishiNexa auction. "
                   + (f"The buyer paid through {config.APP_NAME} escrow (simulated, no real money): the money was held until "
                      "delivery and then released to the farmer"
                      + (", after an admin settled a dispute. " if refunded else ". ") if payment else
                      "Payment and delivery were arranged directly between the farmer and the buyer. ")
                   + f"{config.APP_NAME} is the marketplace and is not a party to the sale. "
                   "Taxes, if applicable, are not included in this invoice.")
    return bytes(pdf.output())
