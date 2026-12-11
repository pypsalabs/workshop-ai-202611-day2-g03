"""Build praesentation.pptx (16:9) from the Marp source praesentation.md.

Each slide: title, figure(s) scaled to fit with kept aspect ratio, short bullets.
The flip-book slide (<div class="flip">) becomes a 2x2 image grid with captions.
Run: pixi run python workshop/notes/presentation/make_pptx.py
"""
import re
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx.oxml.ns import qn
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).parent
SRC, OUT = HERE / "praesentation.md", HERE / "praesentation.pptx"

FONT = "Arial"  # Libre Franklin is not installed on typical PowerPoint machines
TEXT, GREY, ACCENT = RGBColor(0x22, 0x22, 0x22), RGBColor(0x66, 0x66, 0x66), RGBColor(0x00, 0x72, 0xB2)
W, H = Inches(13.333), Inches(7.5)
MX, TOP_TITLE, TITLE_H = Inches(0.6), Inches(0.35), Inches(0.75)


def parse(md):
    body = re.split(r"^---\s*$", md, flags=re.M)[2:]  # drop front matter
    slides = []
    for chunk in body:
        s = {"title": "", "images": [], "caps": [], "bullets": [], "flip": "class=\"flip\"" in chunk}
        for line in chunk.splitlines():
            line = line.strip()
            if line.startswith("# "):
                s["title"] = line[2:]
            elif m := re.match(r"!\[[^\]]*\]\(([^)]+)\)", line):
                s["images"].append((HERE / m.group(1)).resolve())
            elif m := re.match(r"<p[^>]*>(.*)</p>", line):
                s["caps"].append(m.group(1))
            elif line.startswith("- "):
                s["bullets"].append(line[2:])
        slides.append(s)
    return slides


def add_runs(par, text, size, color=TEXT):
    """Markdown **bold** and `code` to runs."""
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        r = par.add_run()
        bold = part.startswith("**")
        code = part.startswith("`")
        r.text = part.strip("*`") if (bold or code) else part
        r.font.size, r.font.name, r.font.bold = Pt(size), FONT, bold
        r.font.color.rgb = ACCENT if bold else color
        if code:
            r.font.name = "Consolas"


def textbox(slide, x, y, w, h, anchor=MSO_ANCHOR.TOP):
    tf = slide.shapes.add_textbox(x, y, w, h).text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    return tf


def place_image(slide, path, x, y, w, h):
    """Fit image into box (x, y, w, h), keep aspect ratio, centre it."""
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = int(iw * scale), int(ih * scale)
    slide.shapes.add_picture(str(path), x + (w - pw) // 2, y + (h - ph) // 2, pw, ph)


def aspect(path):
    iw, ih = Image.open(path).size
    return ih / iw


def caption(slide, text, x, y, w, h):
    tf = textbox(slide, x, y, w, h, MSO_ANCHOR.MIDDLE)
    add_runs(tf.paragraphs[0], text, 15, GREY)
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER


def bullets(slide, items, x, y, w, h, size, anchor=MSO_ANCHOR.TOP):
    """Real bullet paragraphs with hanging indent and accent-coloured square bullet."""
    tf = textbox(slide, x, y, w, h, anchor)
    for k, b in enumerate(items):
        p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(Emu(Inches(0.3))))
        pPr.set("indent", str(-Emu(Inches(0.3))))
        clr = etree.SubElement(pPr, qn("a:buClr"))
        etree.SubElement(clr, qn("a:srgbClr")).set("val", str(ACCENT))
        etree.SubElement(pPr, qn("a:buFont")).set("typeface", FONT)
        etree.SubElement(pPr, qn("a:buChar")).set("char", "\u25aa")
        add_runs(p, b, size)


def build(slides):
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H
    blank = prs.slide_layouts[6]
    for i, s in enumerate(slides, 1):
        sl = prs.slides.add_slide(blank)
        # title + accent bar
        tf = textbox(sl, MX, TOP_TITLE, W - 2 * MX, TITLE_H, MSO_ANCHOR.MIDDLE)
        add_runs(tf.paragraphs[0], s["title"], 30 if len(s["title"]) <= 45 else 26)
        tf.paragraphs[0].runs[0].font.bold = True
        bar = sl.shapes.add_shape(1, MX, TOP_TITLE + TITLE_H + Inches(0.05), Inches(1.2), Inches(0.06))
        bar.fill.solid(); bar.fill.fore_color.rgb = ACCENT; bar.line.fill.background()
        # page number
        pn = textbox(sl, W - MX - Inches(1), H - Inches(0.45), Inches(1), Inches(0.3))
        add_runs(pn.paragraphs[0], str(i), 12, GREY)
        pn.paragraphs[0].alignment = PP_ALIGN.RIGHT

        top = TOP_TITLE + TITLE_H + Inches(0.25)
        nb = len(s["bullets"])
        lines = sum(-(-len(b) // 95) for b in s["bullets"])  # ~95 characters per line at 18 pt
        # tall figure, or many bullet lines under a mid-height figure: put the bullets beside it
        tall = not s["flip"] and len(s["images"]) == 1 and (
            aspect(s["images"][0]) > 0.6 or (aspect(s["images"][0]) > 0.45 and lines >= 5))
        if tall:
            # tall figure: image left, bullets right, both full height
            img_w = Inches(7.4)
            cap_h = Inches(0.35) if s["caps"] else 0
            box_h = H - Inches(0.55) - top
            place_image(sl, s["images"][0], MX, top, img_w, box_h - cap_h)
            if s["caps"]:
                caption(sl, s["caps"][0], MX, top + box_h - cap_h, img_w, cap_h)
            bullets(sl, s["bullets"], MX + img_w + Inches(0.4), top, W - 2 * MX - img_w - Inches(0.4), box_h,
                    18, MSO_ANCHOR.MIDDLE)
            continue
        # 0.36 in per line of bullet text
        bullet_h = Inches(0.36) * lines + Inches(0.07) * nb + (Inches(0.1) if nb else 0)
        bottom = H - Inches(0.5) - bullet_h
        if s["flip"]:
            # 2x2 grid: images row-wise, captions in same order
            cap_h, gap = Inches(0.35), Inches(0.15)
            cell_w = (W - 2 * MX - gap) // 2
            cell_h = (bottom - top - gap) // 2 - cap_h
            for k, img in enumerate(s["images"]):
                cx = MX + (k % 2) * (cell_w + gap)
                cy = top + (k // 2) * (cell_h + cap_h + gap)
                place_image(sl, img, cx, cy, cell_w, cell_h)
                caption(sl, s["caps"][k], cx, cy + cell_h, cell_w, cap_h)
        else:
            cap_h = Inches(0.35) if s["caps"] else 0
            for img in s["images"]:
                place_image(sl, img, MX, top, W - 2 * MX, bottom - top - cap_h)
            if s["caps"]:
                caption(sl, s["caps"][0], MX, bottom - cap_h, W - 2 * MX, cap_h)
        if nb:
            bullets(sl, s["bullets"], MX + Inches(0.2), bottom + Inches(0.1), W - 2 * MX - Inches(0.4), bullet_h, 18)
    prs.save(OUT)
    return prs


if __name__ == "__main__":
    prs = build(parse(SRC.read_text(encoding="utf-8")))
    # overflow check: every shape inside the slide
    for n, sl in enumerate(prs.slides, 1):
        for sh in sl.shapes:
            assert sh.left >= 0 and sh.top >= 0 and sh.left + sh.width <= W and sh.top + sh.height <= H, (n, sh.name)
    print(OUT, len(prs.slides), "slides")
