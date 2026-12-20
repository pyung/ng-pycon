"""
Tests for printable badges.

A badge is the one artefact here that cannot be fixed after the fact: it is
printed in a batch weeks ahead, and whatever is wrong with it is wrong on the
day, in somebody's hand, in front of the person whose name it misspells. So the
checks lean on the things that would be discovered too late -- a name quietly
cut in half, a QR that encodes the wrong thing, a role claimed from a field
rather than from a record.

The PDF is read back rather than trusted, using the same parser the visa letter
tests use: it follows the cross-reference table and refuses anything inconsistent.
"""

import datetime

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from accounts.models import RoleAssignment
from accounts.roles import Role
from editions.current import invalidate
from editions.models import Edition
from tickets import badges
from tickets.issuing import REASON_ORGANIZER, issue_complimentary_ticket
from visas.pdf import HELVETICA_BOLD, text_width
from visas.tests_pdf import page_text, parse

User = get_user_model()
YEAR = 2026


def make_edition():
    Edition.objects.update_or_create(
        year=YEAR,
        defaults={
            "name": f"PyCon Nigeria {YEAR}",
            "theme": "2026",
            "is_current": True,
            "is_published": True,
            "starts_on": datetime.date(YEAR, 12, 17),
            "ends_on": datetime.date(YEAR, 12, 19),
            "venue": "Landmark Event Center",
        },
    )
    invalidate()


def make_sale(email, name, tagline=""):
    user = User.objects.create_user(username=email.split("@")[0], email=email)
    ticket, _ = issue_complimentary_ticket(
        user=user, year=YEAR, reason=REASON_ORGANIZER, notify=False
    )
    sale = ticket.ticket_sales.first()
    sale.full_name = name
    sale.tagline = tagline
    sale.save()
    return sale


class SheetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        make_edition()

    def setUp(self):
        invalidate()

    def _rows(self, count):
        return [
            {"name": f"Person {i}", "role": "attendee", "tagline": "",
             "code": f"CODE{i:06d}", "matrix": None, "year": YEAR}
            for i in range(count)
        ]

    def test_four_badges_make_one_sheet(self):
        data = badges.render_sheets(self._rows(4))
        objects = parse(data)
        pages = sum(1 for body in objects.values() if b"/Type /Page " in body)
        self.assertEqual(pages, 1)

    def test_five_badges_spill_onto_a_second_sheet(self):
        data = badges.render_sheets(self._rows(5))
        pages = sum(1 for b in parse(data).values() if b"/Type /Page " in b)
        self.assertEqual(pages, 2)

    def test_a_full_second_sheet_does_not_start_a_third(self):
        """Off-by-one at the page break: eight badges are exactly two sheets."""
        data = badges.render_sheets(self._rows(8))
        pages = sum(1 for b in parse(data).values() if b"/Type /Page " in b)
        self.assertEqual(pages, 2)

    def test_no_badges_still_produces_a_valid_file(self):
        """So a caller never has to special-case an empty run."""
        data = badges.render_sheets([])
        parse(data)
        self.assertTrue(data.startswith(b"%PDF-"))

    def test_the_sheet_is_a4(self):
        data = badges.render_sheets(self._rows(1))
        self.assertIn(b"/MediaBox [0 0 595.28 841.89]", data)

    def test_every_name_and_code_is_drawn(self):
        rows = self._rows(6)
        drawn = " ".join(page_text(badges.render_sheets(rows)))
        for row in rows:
            with self.subTest(name=row["name"]):
                self.assertIn(row["name"], drawn)
                self.assertIn(row["code"], drawn)

    def test_a_badge_with_no_qr_still_carries_its_code(self):
        """
        A QR that could not be built must not cost somebody their badge. The
        door types the code; a missing badge means they stand there while the
        queue backs up.
        """
        drawn = " ".join(page_text(badges.render_sheets(self._rows(1))))
        self.assertIn("CODE000000", drawn)
        self.assertIn("Show this at the door", drawn)

    def test_a_long_name_is_set_smaller_rather_than_cut(self):
        """
        Truncating somebody's name on the thing they wear round their neck all
        week is not an acceptable failure.
        """
        long_name = "Oluwaseun Adebayo-Williams Olanrewaju"
        drawn = " ".join(page_text(badges.render_sheets([
            {"name": long_name, "role": "attendee", "tagline": "",
             "code": "X", "matrix": None, "year": YEAR},
        ])))
        self.assertIn(long_name, drawn)

    def test_a_name_too_long_even_at_the_floor_is_still_drawn_whole(self):
        absurd = "A" * 90
        drawn = " ".join(page_text(badges.render_sheets([
            {"name": absurd, "role": "attendee", "tagline": "",
             "code": "X", "matrix": None, "year": YEAR},
        ])))
        self.assertIn(absurd, drawn)

    def test_every_role_prints_its_word_not_just_its_colour(self):
        """
        A badge is read across a noisy room, and a colour code nobody was given
        a key to is not a signal. Some readers cannot tell gold from cream.
        """
        rows = [
            {"name": f"P{i}", "role": role, "tagline": "", "code": f"C{i}",
             "matrix": None, "year": YEAR}
            for i, role in enumerate(badges.ROLES)
        ]
        drawn = " ".join(page_text(badges.render_sheets(rows)))
        for role, (label, _, _) in badges.ROLES.items():
            with self.subTest(role=role):
                self.assertIn(label, drawn)


class BadgeRoleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        make_edition()

    def setUp(self):
        invalidate()
        self.user = User.objects.create_user(username="ada", email="ada@example.com")

    def test_somebody_with_no_role_is_an_attendee(self):
        self.assertEqual(badges.badge_role(self.user, YEAR), "attendee")

    def test_a_granted_role_is_printed(self):
        RoleAssignment.objects.create(
            user=self.user, role=Role.VOLUNTEER.value, conference_year=YEAR
        )
        self.assertEqual(badges.badge_role(self.user, YEAR), "volunteer")

    def test_speaker_wins_over_volunteer(self):
        """
        What a stranger in the corridor needs to know first -- the same
        precedence the visa letter uses, for the same reason.
        """
        from cfp.models import Proposal, Speaker, Track

        RoleAssignment.objects.create(
            user=self.user, role=Role.VOLUNTEER.value, conference_year=YEAR
        )
        speaker = Speaker.objects.create(
            user=self.user, full_name="Ada", bio="b", country="NG", conference_year=YEAR
        )
        track, _ = Track.objects.get_or_create(name="Web", conference_year=YEAR)
        Proposal.objects.create(
            speaker=speaker, conference_year=YEAR, title="T", abstract="a",
            description="d", track=track, format="talk", duration=30,
            audience_level="beginner", status=Proposal.STATUS_ACCEPTED,
        )
        self.assertEqual(badges.badge_role(self.user, YEAR), "speaker")

    def test_the_role_is_scoped_to_the_edition(self):
        RoleAssignment.objects.create(
            user=self.user, role=Role.ORGANIZER.value, conference_year=YEAR
        )
        self.assertEqual(badges.badge_role(self.user, YEAR - 1), "attendee")

    def test_an_anonymous_or_missing_user_is_an_attendee(self):
        self.assertEqual(badges.badge_role(None, YEAR), "attendee")


class BadgeRowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        make_edition()

    def setUp(self):
        invalidate()

    def test_a_row_carries_the_qr_for_that_place(self):
        from tickets import checkin
        from tickets.qr import encode

        sale = make_sale("ada@example.com", "Ada Lovelace", "Writes Python")
        row = badges.badge_rows([sale], base_url="https://example.org")[0]
        self.assertEqual(row["name"], "Ada Lovelace")
        self.assertEqual(row["tagline"], "Writes Python")
        self.assertEqual(row["code"], sale.checkin_code)
        # The matrix is the one the door scanner expects, not merely some QR.
        expected = encode(checkin.checkin_url(sale, "https://example.org"))
        self.assertEqual(row["matrix"], expected)

    def test_the_role_comes_from_records_not_from_the_sale(self):
        """
        A badge saying SPEAKER is a claim the conference makes to a room. It is
        read from an accepted proposal, never from a field somebody typed.
        """
        sale = make_sale("ada@example.com", "Ada Lovelace")
        sale.badge_role = "speaker"          # as if posted
        row = badges.badge_rows([sale])[0]
        self.assertEqual(row["role"], "attendee")

    def test_a_qr_failure_leaves_the_rest_of_the_row_intact(self):
        from unittest import mock

        sale = make_sale("ada@example.com", "Ada Lovelace")
        with mock.patch("tickets.qr.encode", side_effect=RuntimeError("no")):
            row = badges.badge_rows([sale])[0]
        self.assertIsNone(row["matrix"])
        self.assertEqual(row["code"], sale.checkin_code)
        self.assertEqual(row["name"], "Ada Lovelace")


class FitTests(SimpleTestCase):
    def test_shrinking_stops_at_the_floor(self):
        """
        Below about 12pt a name on a badge stops being readable at arm's length,
        so it stays there and overflows rather than becoming illegible.
        """
        from visas import pdf

        doc = pdf.Document(size=badges.SHEET, margin=0)
        size = doc.fit_text_centred(
            "A" * 120, 150, 400, 240, font=HELVETICA_BOLD, size=27, min_size=12
        )
        self.assertEqual(size, 12)

    def test_a_short_name_keeps_the_full_size(self):
        from visas import pdf

        doc = pdf.Document(size=badges.SHEET, margin=0)
        size = doc.fit_text_centred(
            "Ada", 150, 400, 240, font=HELVETICA_BOLD, size=27, min_size=12
        )
        self.assertEqual(size, 27)
        self.assertLess(text_width("Ada", HELVETICA_BOLD, size), 240)
