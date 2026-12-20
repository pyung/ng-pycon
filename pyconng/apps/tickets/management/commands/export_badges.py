"""
Print-ready conference badges.

    python manage.py export_badges --out badges.pdf
    python manage.py export_badges --role speaker --out speakers.pdf
    python manage.py export_badges --checked-in --out latecomers.pdf

Four to an A4 sheet with crop marks, each carrying the adire band, the
attendee's name, their role and the QR a door scanner reads -- with the
check-in code printed under it, because a scanner fails at least once at every
event and ten characters can be typed.

Printers need lead time, so this is deliberately runnable long before the doors
open and again on the morning itself for whoever registered late.
"""

from django.core.management.base import BaseCommand, CommandError

from editions.current import current_year
from tickets import badges
from tickets.models import Ticket, TicketSale


class Command(BaseCommand):
    help = "Write print-ready badges as a PDF, four to an A4 sheet."

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, help="Defaults to the current edition.")
        parser.add_argument("--out", default="badges.pdf", help="Where to write the PDF.")
        parser.add_argument(
            "--role",
            choices=sorted(badges.ROLES),
            help="Only this role. Useful when speaker badges go to a different printer.",
        )
        parser.add_argument(
            "--checked-in",
            action="store_true",
            help="Only people already checked in, for reprinting a lost badge.",
        )
        parser.add_argument(
            "--base-url",
            help="Host the QR codes point at. Defaults to the site's own.",
        )
        parser.add_argument(
            "--limit", type=int, help="Stop after this many. For a test sheet."
        )

    def handle(self, *args, **options):
        year = options.get("year") or current_year()
        sales = (
            TicketSale.objects
            .filter(ticket__conference_year=year, ticket__status=Ticket.PAID)
            .select_related("ticket", "user")
            .order_by("full_name")
        )
        if options["checked_in"]:
            sales = sales.exclude(checked_in_at__isnull=True)
        sales = list(sales)
        if options.get("limit"):
            sales = sales[: options["limit"]]

        if not sales:
            raise CommandError(
                f"No paid places for {year}. Badges come from paid tickets, so "
                "there is nothing to print yet."
            )

        rows = badges.badge_rows(sales, base_url=options.get("base_url"))
        if options.get("role"):
            rows = [r for r in rows if r["role"] == options["role"]]
            if not rows:
                raise CommandError(f"Nobody holds the {options['role']} role for {year}.")

        data = badges.render_sheets(rows, title=f"PyCon Nigeria {year} badges")
        with open(options["out"], "wb") as handle:
            handle.write(data)

        sheets = -(-len(rows) // badges.PER_SHEET)
        missing = sum(1 for r in rows if not r["matrix"])
        self.stdout.write(self.style.SUCCESS(
            f"{len(rows)} badge(s) on {sheets} sheet(s) -> {options['out']}"
        ))
        if missing:
            self.stdout.write(self.style.WARNING(
                f"{missing} badge(s) have no QR and carry only the check-in code. "
                "They still admit somebody; the door types the code."
            ))
        self.stdout.write(
            "Printed at 100%, no scaling: a QR scaled by the print dialog may not scan."
        )
