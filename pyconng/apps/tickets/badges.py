"""
Printable badges: the adire pattern, a name, and the QR that opens the door.

Module 11 asked for a badge export and had none. Everything it needs was already
here and unconnected: ``tickets/qr.py`` encodes the check-in URL, ``visas/pdf.py``
writes a PDF without a library, and ``TicketSale`` holds the name, the tagline and
the check-in code. This joins them.

It is also where the 2026 identity stops being a website. Adire is a tile repeated
across a field, and a badge is a small field -- so the same comb, ring and zigzag
marks that run behind the hero run down the edge of the badge, drawn with the same
geometry rather than exported as a picture. A brand that only exists in CSS is a
brand that stops at the venue door.

Printed four to an A4 sheet, which is what 105x148mm gives you exactly, with crop
marks. No bleed: these are cut by hand with a guillotine, not trimmed by a printer,
and a bleed nobody can register is worse than none.
"""

import logging

from visas import pdf

logger = logging.getLogger(__name__)

#: A4 portrait holds exactly four A6 badges. In points, because PDF has no
#: millimetres: 1pt = 1/72in, so 105mm is 297.64pt.
SHEET = pdf.A4
BADGE_W = SHEET[0] / 2
BADGE_H = SHEET[1] / 2
PER_SHEET = 4

#: The 2026 palette, as the stylesheet declares it. Repeated rather than imported
#: because a PDF is not a web page and cannot read a custom property -- but kept
#: in step deliberately, so a printed badge and the site are the same indigo.
INDIGO = "#17245A"
INDIGO_DEEP = "#101A42"
INDIGO_MID = "#26397F"
RESIST = "#EFE9DA"
GOLD = "#D4A040"
INK = "#141726"
WEAVE = "#5A6CB8"

#: Role -> the chip under the name. Colour is never the only signal: the word is
#: always there too, because a badge gets read across a noisy room by somebody
#: who has no key to a colour code, and some of them cannot tell gold from cream.
ROLES = {
    "speaker": ("SPEAKER", GOLD, INK),
    "organizer": ("ORGANIZER", INDIGO_MID, RESIST),
    "volunteer": ("VOLUNTEER", INDIGO_MID, RESIST),
    "sponsor": ("SPONSOR", GOLD, INK),
    "attendee": ("ATTENDEE", RESIST, INK),
}


def _draw_tile_band(doc, x, y, width, height):
    """
    The adire band across the head of the badge.

    The same marks as the hero: a ruled field, concentric rings where the dye
    bloomed, and a row of combs. Drawn rather than placed, so it costs no image
    and scales to any badge size somebody picks later.
    """
    doc.rect(x, y, width, height, fill=INDIGO_DEEP)

    step = 18.0
    columns = int(width // step)
    rows = int(height // step)
    for col in range(columns + 1):
        gx = x + col * step
        doc.line(gx, y, gx, y + height, colour=WEAVE, width=0.4)
    for row in range(rows + 1):
        gy = y + row * step
        doc.line(x, gy, x + width, gy, colour=WEAVE, width=0.4)

    # Rings: the dye finding its edge.
    for index, cx in enumerate((x + width * 0.22, x + width * 0.62, x + width * 0.86)):
        cy = y + height * (0.62 if index % 2 else 0.38)
        for radius in (5.0, 9.5, 14.0):
            doc.circle(cx, cy, radius, stroke=GOLD if index == 1 else WEAVE, line_width=0.7)

    # A comb along the foot of the band, the mark adire is named for.
    teeth = int(width // 9)
    for tooth in range(teeth):
        tx = x + 4.5 + tooth * 9
        doc.line(tx, y + 3, tx, y + 10, colour=RESIST, width=0.8)


def _draw_qr(doc, matrix, x, y, size, dark=INK, light=RESIST):
    """
    One QR matrix as filled squares.

    The quiet zone is drawn, not assumed: four modules of light on every side.
    Without it a reader finds no symbol at all, and on a badge the surrounding
    card is rarely the right colour to serve as one.
    """
    quiet = 4
    modules = len(matrix) + quiet * 2
    unit = size / modules
    doc.rect(x, y, size, size, fill=light)
    for row_index, row in enumerate(matrix):
        for col_index, value in enumerate(row):
            if not value:
                continue
            # PDF counts y upward; a QR matrix counts rows downward.
            mx = x + (col_index + quiet) * unit
            my = y + size - (row_index + quiet + 1) * unit
            doc.rect(mx, my, unit, unit, fill=dark)


def _crop_marks(doc):
    """Where to cut. Short rules outside the badge edges, not through them."""
    for x in (0, BADGE_W, SHEET[0]):
        for y in (0, BADGE_H, SHEET[1]):
            doc.line(max(x - 10, 0), y, min(x + 10, SHEET[0]), y, colour="#B9B9B9", width=0.4, cap=0)
            doc.line(x, max(y - 10, 0), x, min(y + 10, SHEET[1]), colour="#B9B9B9", width=0.4, cap=0)


def draw_badge(doc, origin_x, origin_y, *, name, role="attendee", tagline="",
               code="", matrix=None, year=None, event="PyCon Nigeria"):
    """One badge, with its bottom-left corner at ``(origin_x, origin_y)``."""
    doc.rect(origin_x, origin_y, BADGE_W, BADGE_H, fill=RESIST)

    band_h = 92.0
    _draw_tile_band(doc, origin_x, origin_y + BADGE_H - band_h, BADGE_W, band_h)

    centre = origin_x + BADGE_W / 2
    doc.text_centred_at(
        f"{event}{f' {year}' if year else ''}",
        centre, origin_y + BADGE_H - 34,
        font=pdf.HELVETICA_BOLD, size=13, colour=RESIST,
    )

    # The name is the whole point of a badge: it gets the most space, and it is
    # shrunk to fit rather than cut off.
    doc.fit_text_centred(
        name or "—", centre, origin_y + BADGE_H - band_h - 54,
        BADGE_W - 44, font=pdf.HELVETICA_BOLD, size=27, min_size=12, colour=INK,
    )

    if tagline:
        doc.fit_text_centred(
            tagline, centre, origin_y + BADGE_H - band_h - 76,
            BADGE_W - 52, font=pdf.HELVETICA_OBLIQUE, size=11.5, min_size=8,
            colour="#4A4F63",
        )

    label, chip_bg, chip_ink = ROLES.get(role, ROLES["attendee"])
    chip_w = pdf.text_width(label, pdf.HELVETICA_BOLD, 10) + 26
    chip_y = origin_y + BADGE_H - band_h - 106
    doc.rect(centre - chip_w / 2, chip_y, chip_w, 21, fill=chip_bg)
    doc.text_centred_at(label, centre, chip_y + 6.5, font=pdf.HELVETICA_BOLD, size=10, colour=chip_ink)

    if matrix:
        qr_size = 108.0
        _draw_qr(doc, matrix, centre - qr_size / 2, origin_y + 48, qr_size)

    if code:
        doc.text_centred_at(
            code, centre, origin_y + 30,
            font=pdf.HELVETICA_BOLD, size=14, colour=INK,
        )
        doc.text_centred_at(
            "Show this at the door", centre, origin_y + 16,
            font=pdf.HELVETICA, size=8, colour="#6B7083",
        )


#: Role precedence on a badge. Somebody who is both a speaker and a volunteer
#: gets SPEAKER, because that is what a stranger in the corridor needs to know
#: first -- the same precedence the visa letter uses for the same reason.
BADGE_ROLE_ORDER = ("speaker", "organizer", "volunteer", "sponsor")


def badge_role(user, year):
    """
    The one role to print, read from the records that already define it.

    Never asked and never stored: a badge saying SPEAKER is a claim the
    conference is making to a room full of people, so it comes from an accepted
    proposal rather than from a field somebody typed.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return "attendee"
    try:
        from accounts.roles import Role, roles_for

        held = roles_for(user, year)
        mapping = {
            "speaker": Role.SPEAKER,
            "organizer": Role.ORGANIZER,
            "volunteer": Role.VOLUNTEER,
            "sponsor": Role.SPONSOR_CONTACT,
        }
        for name in BADGE_ROLE_ORDER:
            if held.has(mapping[name]):
                return name
    except Exception:  # noqa: BLE001 - a badge with no role still admits somebody
        logger.debug("Could not resolve a badge role", exc_info=True)
    return "attendee"


def badge_rows(sales, base_url=None):
    """
    ``sales`` as the dicts :func:`render_sheets` draws, QR matrices included.

    A sale whose QR cannot be built still gets a badge, with the check-in code
    and no symbol: a volunteer can type ten characters, and a missing badge
    means somebody stands at the door while the queue backs up behind them.
    """
    from tickets import checkin
    from tickets.qr import encode

    rows = []
    for sale in sales:
        matrix = None
        try:
            matrix = encode(checkin.checkin_url(sale, base_url))
        except Exception as exc:  # noqa: BLE001 - see the docstring
            logger.warning("No QR for sale %s: %s", getattr(sale, "pk", "?"), exc)
        year = sale.ticket.conference_year if sale.ticket_id else None
        rows.append({
            "name": (sale.full_name or "").strip(),
            "role": badge_role(getattr(sale, "user", None), year),
            "tagline": (sale.tagline or "").strip(),
            "code": sale.checkin_code or "",
            "matrix": matrix,
            "year": year,
        })
    return rows


def render_sheets(rows, title="PyCon Nigeria badges"):
    """
    ``rows`` as a print-ready PDF, four badges to an A4 sheet.

    Returns the bytes. An empty list still returns a valid single-page PDF
    rather than nothing, so a caller never has to special-case it.
    """
    doc = pdf.Document(title=title, size=SHEET, margin=0)
    # Positions in reading order: top-left, top-right, bottom-left, bottom-right.
    slots = (
        (0, BADGE_H),
        (BADGE_W, BADGE_H),
        (0, 0),
        (BADGE_W, 0),
    )

    if not rows:
        _crop_marks(doc)
        return doc.render()

    for index, row in enumerate(rows):
        if index and index % PER_SHEET == 0:
            _crop_marks(doc)
            doc.new_page()
        x, y = slots[index % PER_SHEET]
        draw_badge(doc, x, y, **row)
    _crop_marks(doc)
    return doc.render()
