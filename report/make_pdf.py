"""RAPOR.md + görselleri tek bir PDF'e dönüştürür (reportlab, Türkçe font destekli)."""
import os, re
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image,
                                HRFlowable, PageBreak, Table)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "figures")

# --- Türkçe karakter destekli font ---
font_paths = [
    # Windows
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    # macOS
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ("/Library/Fonts/Microsoft/Arial.ttf", "/Library/Fonts/Microsoft/Arial Bold.ttf"),
    # Linux
    ("/usr/share/fonts/truetype/msttcorefonts/Arial.ttf", "/usr/share/fonts/truetype/msttcorefonts/Arial_Bold.ttf"),
    ("/usr/share/fonts/truetype/msttcorefonts/arial.ttf", "/usr/share/fonts/truetype/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
]

font_found = False
F_NAME = "Arial"
FB_NAME = "Arial-Bold"

for f, fb in font_paths:
    if os.path.exists(f) and os.path.exists(fb):
        try:
            pdfmetrics.registerFont(TTFont("Arial", f))
            pdfmetrics.registerFont(TTFont("Arial-Bold", fb))
            font_found = True
            break
        except Exception:
            continue

if not font_found:
    print("Warning: Arial or compatible TrueType fonts not found. Falling back to Helvetica (Turkish characters may not display correctly).")
    F_NAME = "Helvetica"
    FB_NAME = "Helvetica-Bold"

styles = getSampleStyleSheet()
def stylenew(name, **kw):
    kw.setdefault("fontName", F_NAME)
    return ParagraphStyle(name, parent=styles["Normal"], **kw)

body = stylenew("body", fontSize=9.0, leading=12, spaceAfter=4, alignment=4)
h1 = stylenew("h1", fontName=FB_NAME, fontSize=14.5, leading=17.5, spaceBefore=4, spaceAfter=3)
h2 = stylenew("h2", fontName=FB_NAME, fontSize=11.5, leading=14, spaceBefore=6, spaceAfter=2, textColor=colors.HexColor("#1f4e79"))
h3 = stylenew("h3", fontName=FB_NAME, fontSize=9.5, leading=12, spaceBefore=3, spaceAfter=2, textColor=colors.HexColor("#2e6da4"))
cap = stylenew("cap", fontSize=7.5, leading=9, alignment=1, textColor=colors.HexColor("#555555"), spaceBefore=2, spaceAfter=4)
quote_style = stylenew("quote_style", fontSize=8.5, leading=11.5, textColor=colors.HexColor("#333333"))

def make_callout(text, style):
    p = Paragraph(text, style)
    # A4 printable region width is 17cm
    t = Table([[p]], colWidths=[17*cm])
    t.setStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f4f7f9")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LINELEFT', (0,0), (0,-1), 3, colors.HexColor("#1f4e79")),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ])
    return t

def inline(t):
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", t)
    return t

story = []
with open(os.path.join(HERE, "RAPOR.md"), encoding="utf-8") as f:
    lines = f.read().splitlines()

para = []
quote_para = []

def flush():
    global para, quote_para
    if para:
        story.append(Paragraph(inline(" ".join(para)), body))
        para = []
    if quote_para:
        p_text = inline(" ".join(quote_para))
        story.append(Spacer(1, 3))
        story.append(make_callout(p_text, quote_style))
        story.append(Spacer(1, 3))
        quote_para = []

for ln in lines:
    s = ln.rstrip()
    if not s.strip():
        flush(); continue
    if s.startswith("### "):
        flush(); story.append(Paragraph(inline(s[4:]), h3))
    elif s.startswith("## "):
        flush(); story.append(Paragraph(inline(s[3:]), h2))
    elif s.startswith("# "):
        flush(); story.append(Paragraph(inline(s[2:]), h1))
    elif s.strip() == "---":
        flush(); story.append(Spacer(1, 3)); story.append(HRFlowable(width="100%", color=colors.HexColor("#bbbbbb"))); story.append(Spacer(1, 3))
    elif s.startswith("*") and s.endswith("*") and not s.startswith("**"):
        flush(); story.append(Paragraph(inline(s.strip("*")), cap))
    elif s.startswith("![") and s.endswith(")"):
        m = re.match(r"^!\[(.*?)\]\((.*?)\)$", s)
        if m:
            c, fn = m.groups()
            p = os.path.normpath(os.path.join(HERE, fn))
            if os.path.exists(p):
                from reportlab.lib.utils import ImageReader
                iw, ih = ImageReader(p).getSize()
                w = 9.5*cm
                h = w*ih/iw
                flush()
                story.append(Spacer(1, 3))
                story.append(Image(p, width=w, height=h, hAlign='CENTER'))
                story.append(Spacer(1, 1))
                story.append(Paragraph(c, cap))
                story.append(Spacer(1, 3))
    elif s.startswith("> "):
        if para:
            flush()
        quote_para.append(s[2:])
    elif s.startswith(">"):
        if para:
            flush()
        quote_para.append(s[1:])
    else:
        if quote_para:
            flush()
        para.append(s.strip())
flush()

doc = SimpleDocTemplate(os.path.join(HERE, "RAPOR.pdf"), pagesize=A4,
                        leftMargin=2*cm, rightMargin=2*cm, topMargin=1.6*cm, bottomMargin=1.6*cm,
                        title="Istanbul Toplu Ulasim Talep Analizi - Haziran 2024")
doc.build(story)
print("RAPOR.pdf üretildi.")
