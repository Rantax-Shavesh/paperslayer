"""Render the title/diagram slides for the PaperSlayer demo video at 1920x1080."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "slides"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1920, 1080
PAPER = (247, 244, 236)
INK = (27, 27, 22)
STAMP = (179, 38, 30)
GRAY = (107, 103, 92)
DARK = (27, 27, 22)
CREAM = (247, 244, 236)

FONTS = Path(r"C:\Windows\Fonts")


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


GEORGIA = "georgia.ttf"
GEORGIA_B = "georgiab.ttf"
ARIAL = "arial.ttf"
ARIAL_B = "arialbd.ttf"
MONO = "consola.ttf"


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, width: int) -> list[str]:
    words, lines, current = text.split(), [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=fnt) <= width:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def canvas(color: tuple[int, int, int]) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (W, H), color)
    return image, ImageDraw.Draw(image)


def slide_letter() -> None:
    image, draw = canvas((231, 226, 214))
    page = (460, 70, 1460, 1010)
    draw.rectangle((page[0] + 14, page[1] + 18, page[2] + 14, page[3] + 18), fill=(210, 204, 190))
    draw.rectangle(page, fill=(251, 249, 243), outline=(200, 193, 178), width=2)
    x, y = page[0] + 70, page[1] + 60
    head = font(ARIAL, 24)
    for line in ("CITY OF RIVERTON", "DEPARTMENT OF PARKING ENFORCEMENT", "1420 MAIN STREET, RIVERTON, CA"):
        draw.text((x, y), line, font=head, fill=(68, 68, 68))
        y += 34
    draw.line((x, y + 6, page[2] - 70, y + 6), fill=INK, width=3)
    y += 44
    draw.text((x, y), "PARKING VIOLATION NOTICE", font=font(GEORGIA_B, 56), fill=INK)
    y += 110
    mono = font(MONO, 30)
    rows = [
        ("Citation No.:", "RV-48213-B"),
        ("Violation Code:", "MTR-204 - Overtime parking"),
        ("Date of Violation:", "December 12, 2026, 4:42 PM"),
        ("Fine Amount:", "$75.00"),
        ("Payment Due By:", "January 11, 2027"),
    ]
    for key, value in rows:
        draw.text((x, y), key, font=mono, fill=(90, 90, 90))
        draw.text((x + 360, y), value, font=mono, fill=INK)
        y += 46
    y += 26
    body = font(GEORGIA, 30)
    lines = wrap(
        draw,
        "You may contest this citation within 21 days of the date of violation by requesting an administrative hearing in writing.",
        body,
        850,
    )
    for line in lines:
        draw.text((x, y), line, font=body, fill=INK)
        y += 42
    highlight = "Requests received after January 2, 2027 will not be considered."
    lines = wrap(draw, highlight, body, 850)
    for line in lines:
        width = draw.textlength(line, font=body)
        draw.rectangle((x - 4, y - 4, x + width + 4, y + 40), fill=(255, 227, 163))
        draw.text((x, y), line, font=body, fill=INK)
        y += 42
    stamp_box = (x, y + 30, x + 560, y + 110)
    draw.rectangle(stamp_box, outline=STAMP, width=6)
    draw.text((x + 26, y + 52), "UNPAID  ·  DEADLINE BURIED", font=font(ARIAL_B, 28), fill=STAMP)
    draw.text((x, y + 130), "↑ the date that actually matters", font=font(ARIAL_B, 28), fill=STAMP)
    image.save(OUT / "01_letter.png")


def slide_tracker() -> None:
    image, draw = canvas(PAPER)
    x, y = 150, 110
    draw.text((x, y), "Deadline tracker", font=font(GEORGIA, 84), fill=INK)
    draw.text((x, y + 110), "Every letter you analyze lands here with its days remaining.", font=font(ARIAL, 30), fill=GRAY)
    y += 240
    rows = [
        ("RV-48213-B", "Parking ticket · City of Riverton · $75.00", "due Jan 2, 2027", "12 days left", (253, 235, 200), (138, 90, 0)),
        ("NH-2026-119873", "Insurance denial · Northgate Health · $640.00", "due Jan 30, 2027", "40 days left", (221, 240, 225), (29, 107, 52)),
    ]
    for ref, what, when, chip, chip_bg, chip_fg in rows:
        box = (x, y, x + 1620, y + 170)
        draw.rectangle(box, fill=(251, 249, 243), outline=(218, 211, 195), width=2)
        draw.rectangle((box[0], box[1], box[0] + 14, box[3]), fill=STAMP)
        draw.text((x + 44, y + 42), ref, font=font(MONO, 36), fill=INK)
        draw.text((x + 44, y + 96), what, font=font(ARIAL, 30), fill=GRAY)
        draw.text((x + 980, y + 42), when, font=font(ARIAL_B, 32), fill=INK)
        chip_w = draw.textlength(chip, font=font(ARIAL_B, 26)) + 44
        draw.rounded_rectangle((x + 980, y + 96, x + 980 + chip_w, y + 146), radius=25, fill=chip_bg)
        draw.text((x + 1002, y + 104), chip, font=font(ARIAL_B, 26), fill=chip_fg)
        y += 210
    image.save(OUT / "04_tracker.png")


def slide_hood() -> None:
    image, draw = canvas(DARK)
    x, y = 130, 110
    draw.text((x, y), "Under the hood", font=font(GEORGIA, 84), fill=CREAM)
    y += 190
    steps = [
        ("01", "Read", "Strict JSON extraction: issuer, amount, reference, deadline, quotes."),
        ("02", "Plan", "Grounds for pushback, ranked, plus clarifying questions."),
        ("03", "Draft", "A response letter using only source facts and your answers."),
        ("04", "Verify", "Deterministic fact-check: amounts, dates, reference, placeholders."),
    ]
    gap, box_w, box_h = 24, 390, 380
    for index, (num, title, desc) in enumerate(steps):
        bx = x + index * (box_w + gap)
        draw.rectangle((bx, y, bx + box_w, y + box_h), fill=(38, 37, 31), outline=(58, 56, 47), width=2)
        draw.text((bx + 30, y + 34), num, font=font(ARIAL_B, 28), fill=STAMP)
        draw.text((bx + 30, y + 92), title, font=font(GEORGIA, 46), fill=CREAM)
        line_y = y + 166
        for line in wrap(draw, desc, font(ARIAL, 26), box_w - 60):
            draw.text((bx + 30, line_y), line, font=font(ARIAL, 26), fill=(184, 178, 163))
            line_y += 34
    draw.line((x, 890, W - 130, 890), fill=(58, 56, 47), width=2)
    draw.text((x, 920), "Any OpenAI-compatible model  ·  deterministic offline fallback  ·  45 tests + graded evals", font=font(ARIAL, 30), fill=(184, 178, 163))
    image.save(OUT / "05_hood.png")


def slide_close() -> None:
    image, draw = canvas(PAPER)
    title = font(GEORGIA, 170)
    title_w = draw.textlength("PaperSlayer", font=title)
    draw.text(((W - title_w) / 2, 300), "PaperSlayer", font=title, fill=INK)
    tag = font(GEORGIA, 52)
    tag_w = draw.textlength("Slay your paperwork.", font=tag)
    draw.text(((W - tag_w) / 2, 510), "Slay your paperwork.", font=tag, fill=GRAY)
    url_font = font(MONO, 40)
    url = "paperslayer.streamlit.app"
    url_w = draw.textlength(url, font=url_font)
    draw.rectangle(((W - url_w) / 2 - 36, 620, (W + url_w) / 2 + 36, 700), fill=STAMP)
    draw.text(((W - url_w) / 2, 638), url, font=url_font, fill=(251, 249, 243))
    small = font(ARIAL, 24)
    text = "SLAY HACKS 2026  ·  AI THAT FIGHTS FOR THE LITTLE GUY"
    small_w = draw.textlength(text, font=small)
    draw.text(((W - small_w) / 2, 760), text, font=small, fill=GRAY)
    image.save(OUT / "06_close.png")


if __name__ == "__main__":
    slide_letter()
    slide_tracker()
    slide_hood()
    slide_close()
    print("slides rendered to", OUT)
