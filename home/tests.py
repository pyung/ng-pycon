"""
Tests for the homepage's "getting here" section.

The section advertises travel grants, visa letters and volunteering. All three
exist in this codebase and none of them was mentioned on the front page, which
is the gap it closes -- but a homepage that offers a grant scheme nobody can
apply to is worse than one that stays quiet, so what it says has to follow what
is actually open rather than being written into the template.
"""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from wagtail.models import Page, Site

from editions.current import invalidate
from editions.models import Edition
from grants.models import GrantSettings
from home.models import HomePage
from visas.models import VisaSettings
from volunteers.models import VolunteerSettings

YEAR = 2026


class TravelSupportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        starts = timezone.localdate() + timedelta(days=60)
        Edition.objects.update_or_create(
            year=YEAR,
            defaults={
                "name": f"PyCon Nigeria {YEAR}",
                "theme": "2026",
                "is_current": True,
                "is_published": True,
                "starts_on": starts,
                "ends_on": starts + timedelta(days=2),
                "venue": "Landmark Event Center",
            },
        )
        root = Page.objects.get(depth=1)
        home = HomePage(title=f"PyCon Nigeria {YEAR}", slug="home-2026")
        root.add_child(instance=home)
        home.save_revision().publish()
        site = Site.objects.get(is_default_site=True)
        site.root_page = home
        site.save()
        cls.home_pk = home.pk

    def setUp(self):
        invalidate()
        self.home = HomePage.objects.get(pk=self.home_pk)

    def _open_grants(self):
        GrantSettings.objects.update_or_create(
            conference_year=YEAR,
            defaults={
                "status": GrantSettings.STATUS_OPEN,
                "application_deadline": timezone.now() + timedelta(days=20),
            },
        )

    def _open_visas(self):
        s = VisaSettings.for_year(YEAR)
        s.status = VisaSettings.STATUS_OPEN
        s.request_deadline = timezone.now() + timedelta(days=14)
        s.save()

    def _open_volunteers(self):
        s = VolunteerSettings.for_year(YEAR)
        s.status = VolunteerSettings.STATUS_OPEN
        s.application_deadline = timezone.now() + timedelta(days=18)
        s.save()

    def test_nothing_open_means_no_section(self):
        """
        The default. Settings start as drafts, so a new edition's homepage does
        not offer routes that are not there yet.
        """
        self.assertEqual(self.home.get_travel_support(), [])

    def test_only_what_is_open_is_listed(self):
        self._open_visas()
        titles = [r["title"] for r in self.home.get_travel_support()]
        self.assertEqual(titles, ["Visa invitation letters"])

    def test_all_three_when_all_three_are_open(self):
        self._open_grants()
        self._open_visas()
        self._open_volunteers()
        titles = [r["title"] for r in self.home.get_travel_support()]
        self.assertEqual(
            titles,
            ["Travel grants", "Visa invitation letters", "Volunteer with us"],
        )

    def test_a_closed_call_drops_out_again(self):
        self._open_volunteers()
        self.assertEqual(len(self.home.get_travel_support()), 1)
        s = VolunteerSettings.for_year(YEAR)
        s.status = VolunteerSettings.STATUS_CLOSED
        s.save()
        self.assertEqual(self.home.get_travel_support(), [])

    def test_a_passed_deadline_closes_the_route(self):
        """
        Settings auto-close on save when the deadline has gone, and the homepage
        must follow -- an expired call still advertised is the worst of both.
        """
        s = VisaSettings.for_year(YEAR)
        s.status = VisaSettings.STATUS_OPEN
        s.request_deadline = timezone.now() - timedelta(minutes=1)
        s.save()
        self.assertEqual(self.home.get_travel_support(), [])

    def test_each_route_carries_its_deadline_and_destination(self):
        self._open_visas()
        route = self.home.get_travel_support()[0]
        self.assertEqual(route["url"], "/visa/")
        self.assertTrue(route["cta"])
        self.assertIsNotNone(route["deadline"])

    def test_the_section_reaches_the_rendered_page(self):
        self._open_visas()
        html = self.client.get("/").content.decode()
        self.assertIn("We would rather you came", html)
        self.assertIn("Visa invitation letters", html)
        self.assertIn('href="/visa/"', html)

    def test_the_page_renders_with_no_routes_and_shows_no_section(self):
        html = self.client.get("/").content.decode()
        self.assertNotIn("We would rather you came", html)

    def test_the_ticker_cannot_advertise_a_closed_route(self):
        """
        The ticker is built from the same list, so it cannot drift from the
        section below it -- which it did when its claims were hard-coded.
        """
        self._open_visas()
        html = self.client.get("/").content.decode()
        self.assertIn("Visa invitation letters", html)
        self.assertNotIn("Travel grants", html)

    def test_a_broken_settings_table_does_not_break_the_homepage(self):
        """
        This is the page everybody lands on. A settings model mid-migration must
        not be the reason it 500s.
        """
        from unittest import mock

        self._open_visas()
        broken = mock.Mock()
        broken.filter.side_effect = RuntimeError("relation does not exist")
        with mock.patch("visas.models.VisaSettings.objects", broken):
            # The visa route drops out; the others are unaffected.
            self.assertEqual(self.home.get_travel_support(), [])
            self.assertEqual(self.client.get("/").status_code, 200)
        # And it comes back once the table does.
        self.assertEqual(len(self.home.get_travel_support()), 1)
