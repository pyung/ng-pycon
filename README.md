# PyCon Nigeria

The official website and conference management platform for **PyCon Nigeria** — the premier Python conference in Nigeria.

## Tech Stack

- **Backend:** Django 5.2, Wagtail CMS
- **Frontend:** Tailwind CSS, Alpine.js
- **Database:** PostgreSQL (production) or SQLite (local dev)
- **Payments:** Paystack

## Features

- **Multi-year support** — Content for 2024, 2025, 2026 with year-specific themes
- **Tickets** — Ticket types, purchase flow, Paystack integration
- **Call for Proposals (CFP)** — Submit talks/workshops, reviewer workflow, program chair tools
- **Travel Grants** — Apply for grants, reviewer scoring, finance tracking
- **User Dashboard** — Role-based hub for attendees, reviewers, chairs, and admins

## Prerequisites

- **Python 3.10+**
- **Node.js 18+** (for Tailwind CSS)
- **PostgreSQL** (optional for local dev; SQLite works out of the box)

---

## Quick Start (Local Development)

### 1. Clone the repository

```bash
git clone https://github.com/pyung/ng-pycon.git
cd ng-pycon
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate   # On Windows: venv\Scripts\activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Node dependencies (for Tailwind CSS)

```bash
npm install
```

### 5. Set up environment variables

```bash
cp .env.example .env
```

Edit `.env` and set at minimum:

```env
# Use SQLite for local dev (no PostgreSQL needed)
DB=sqlite

# Django
SECRET_KEY=your-secret-key-here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
```

For PostgreSQL instead — leave `DB` unset, or set it to anything but `sqlite`:

```env
DB_NAME=pyconng_db
DB_USER=pyconng_user
DB_PASSWORD=pyconng_password
DB_HOST=localhost
DB_PORT=5432
DB_SCHEMA=pyconng
```

The role, the database and the ability to create a database are yours to provide;
**the schema is not**. `DB_SCHEMA` is created on first connect by
`pyconng/dbbackend`, so a brand-new database needs no `CREATE SCHEMA` step — which
also means Django can build its own test database, something it could not do before
that backend existed.

Against a container that has only the default superuser, that is:

```sql
CREATE ROLE pyconng_user LOGIN CREATEDB PASSWORD '...';
CREATE DATABASE pyconng_db OWNER pyconng_user;
```

`CREATEDB` is for `manage.py test`, which builds and drops `test_pyconng_db` on
every run. Drop it if you never run the suite against Postgres — though see below
for why you should.

### 6. Run migrations

```bash
python manage.py migrate
```

### 7. Create a superuser (optional)

```bash
python manage.py createsuperuser
```

### 8. Build CSS (first time)

```bash
npm run build-css
```

### 9. Start the development server

```bash
npm run dev
```

This runs:

- **Tailwind CSS** in watch mode (rebuilds on file changes)
- **Django development server** at http://127.0.0.1:8000/

> **Note:** On first run, you may need to set up the Wagtail site at http://127.0.0.1:8000/admin/ (create a site and root page if prompted).

---

## Running the App

| Command | Description |
|---------|-------------|
| `npm run dev` | Start Django + Tailwind watch (recommended for development) |
| `python manage.py runserver` | Start Django only (use after `npm run build-css`) |
| `npm run build-css` | Build CSS once (for production) |
| `npm run build-css-watch` | Watch and rebuild CSS only |
| `npm run build` | Build CSS and vendor Alpine (what the Docker image runs) |

---

## Tests

```bash
python manage.py test                      # SQLite, the quick one
DB=postgres python manage.py test --noinput  # what production actually runs
```

**Run both before anything structural ships.** Production runs PostgreSQL in a
named schema; SQLite has no schemas at all and differs on constraint semantics, and
the partial unique constraints in ticketing and grants are exactly where the two
disagree. For a long time the suite had only ever run against SQLite — and the
first attempt to run it against Postgres failed before a single test executed. See
`pyconng/dbbackend/base.py` for what that turned out to be.

`DB=postgres` needs `CREATEDB` on the role, because the test runner builds and drops
`test_pyconng_db` each run. `--noinput` stops it stalling on a prompt if a previous
run left that database behind.

---

## Accessibility and performance

Both are checked, not assumed. `manage.py test` includes the audit over rendered
pages, so CI fails if a page loses its skip link, its `<main>` landmark, its title
or its image alt text. Run it against real content with:

| Command | Description |
|---------|-------------|
| `python manage.py audit_frontend` | Audit every live page and app view; errors only |
| `python manage.py audit_frontend --warnings` | Include warnings (image sizing, heading order, third-party assets) |
| `python manage.py audit_frontend --palette` | Colour contrast across the theme palettes |
| `python manage.py audit_frontend --strict` | Exit non-zero on any error |
| `python manage.py rewrite_dev_urls` | Find `http://127.0.0.1:8000/...` links saved into page content (`--apply` to fix) |

---

## Ticketing

| Command | Description |
|---------|-------------|
| `python manage.py issue_free_tickets --dry-run` | Who would get a complimentary ticket: speakers, volunteers, grant recipients |
| `python manage.py issue_free_tickets` | Issue them. Idempotent, so safe to run again |
| `python manage.py notify_ticket_waitlist --dry-run` | Who would be told a place has opened up |
| `python manage.py notify_ticket_waitlist` | Tell them, at most one per free place |
| `python manage.py export_badges --out badges.pdf` | Print-ready badges, four to an A4 sheet |
| `python manage.py export_badges --role speaker` | One role only, for a separate print run |
| `python manage.py export_badges --checked-in` | Reprints for people already through the door |

Sale windows, the transfer cutoff, the refund policy and the invoice details all
live on **Tickets → Settings** in the admin, one record per edition, so none of
them needs a deploy.

**Badges** are generated, not designed each year. `tickets/badges.py` draws them
with `visas/pdf.py` and the QR from `tickets/qr.py`, so a badge needs no design
tool and no image: the edition's adire band, the attendee's name, their role read
from their records, and the QR a door scanner opens — with the check-in code
printed beneath it, because a scanner fails at least once at every event and ten
characters can be typed. **Print at 100% with no scaling**, or the QR may not
scan.

---

## Volunteers

The call for volunteers, the roster, and the certificates afterwards.

| Path | Who |
|------|-----|
| `/volunteers/` | Anyone — what volunteering involves, and the teams |
| `/volunteers/apply/` | Signed in — apply, or edit until a decision is made |
| `/volunteers/my-application/` | The volunteer — status, team, lead, shifts, certificate |
| `/volunteers/coordinate/` | Volunteer coordinator or organizer — the queue and the gaps |
| `/volunteers/coordinate/shifts/` | Build the roster, and publish it |

**Accepting somebody does four things at once**, in `volunteers/services.decide`:
grants the volunteer role for the edition, issues the free ticket, places them on a
team with a named lead, and emails them. Any other outcome revokes the role and
releases their shifts. All of it is idempotent, so re-accepting to fix a team
assignment does not issue a second ticket.

The roster is hidden behind **Shifts published** until a coordinator publishes it,
because rosters get rebuilt several times and a volunteer who reads a draft turns up
at the wrong hour. Publishing emails everyone who has a shift, and nobody who does
not. The availability question on the form is built from the **edition's own dates**
plus the set-up and pack-down days in the settings, so moving the conference moves
the question.

---

## Travel grants

Financial aid: apply, review, decide, pay, and report on it afterwards.

| Path | Who |
|------|-----|
| `/grants/` | Anyone — what is offered and who can apply |
| `/grants/apply/` | Signed in — apply while the call is open |
| `/grants/my-application/` | The applicant — status, accept or decline, bank details, receipt |
| `/grants/review/` | Grant reviewer — the queue, filterable by what was asked for |
| `/grants/admin/` | Grant chair — decisions, the budget, the waiting list |
| `/grants/admin/reports/` | Grant chair — the breakdowns a sponsor or the PSF asks for |
| `/grants/finance/` | Finance — accepted grants to pay, and receipts to verify |

| Command | Description |
|---------|-------------|
| `python manage.py remind_grant_offers --dry-run` | Who would be reminded that their offer expires soon |
| `python manage.py remind_grant_offers --days 3` | Remind them. Run daily; each person is reminded once as they cross the window |
| `python manage.py expire_grant_offers --dry-run` | Which offers are past their deadline, and who would be promoted |
| `python manage.py expire_grant_offers` | Lapse them and re-offer the money. Idempotent |

**An approval is an offer, not an award.** It carries a deadline, and the money it
holds is released if nobody answers — because budget committed to somebody who never
replies is budget that could have funded the next person on the list. Accepting fixes
the money and issues the conference ticket in the same step; declining or lapsing
offers the freed budget to the highest-scoring waitlisted applicant it covers.

**The budget is a limit, not a figure on a dashboard.** `max_grant_budget` is checked
on every decision, and a bulk approval that would exceed it approves what fits and
names who did not — rather than approving everything and overspending in silence. Set
it, the per-applicant cap, the acceptance window and whether the waiting list
promotes itself on **Grants → Grant Settings**, one record per edition.

Gender is collected for reporting to funders and is deliberately invisible to the
review panel: it appears on the chair's report page and nowhere else, and
self-descriptions are folded into one row so a breakdown cannot identify anybody.

---

## Visa invitation letters

For delegates who need a visa to enter Nigeria. Request, decide, issue a letter, and
let an embassy check it.

| Path | Who |
|------|-----|
| `/visa/` | Anyone — what the letter is, who can have one, and by when |
| `/visa/request/` | An eligible applicant — passport details and travel dates |
| `/visa/my-request/` | The applicant — status, and the letter once it is issued |
| `/visa/queue/` | Visa officer — the approval queue, longest waiting first |
| `/visa/verify/` | **Public** — an embassy confirming a reference number |

| Command | Description |
|---------|-------------|
| `python manage.py purge_visa_details --dry-run` | Whose passport details are past their retention date |
| `python manage.py purge_visa_details` | Delete them. Idempotent, and does nothing until the conference is over |

**Open this one early.** An embassy appointment takes weeks to get and weeks to come
back from, which makes it the only genuinely external deadline in the system. The
settings work out a recommended closing date from the edition's own start date minus
`embassy_lead_days`, and the officer's queue says so in as many words when the
configured deadline is later than that.

**Eligibility is read, never asked.** A paid ticket, an accepted proposal, an awarded
grant or the organizing team — checked at submission *and again at the decision*,
because a ticket refunded in between turns a true statement on our letterhead into a
false one. A grant offer counts before it is accepted: the acceptance window is a
fortnight and an embassy needs three months.

**The PDF is written, not installed** — `visas/pdf.py`, for the same reason as the QR
encoder. ReportLab is a C extension and WeasyPrint wants Pango and Cairo in the
image; both mean a rebuilt image and a deploy. The tests read the file back and check
every cross-reference offset lands on its object, which is the bug a PDF writer makes
and no reader forgives.

### Passport data

This module holds the most sensitive data on the site, and the site's data-protection
work (a privacy notice, consent, export and delete) **does not exist yet**. So it
carries its own controls rather than waiting for them:

- **A named role.** `Role.VISA_OFFICER` is granted to people, implied by nothing —
  not Organizer, not superuser — for the same reason as the Code of Conduct team.
- **Masked everywhere.** Queues, lists and the applicant's own page show `A•••••567`.
  The full number is read through one audited endpoint, one record at a time.
- **Every read is recorded**, before the value is returned. The number itself never
  goes into the trail — that would be a second, longer-lived copy.
- **Deleted on a clock.** `purge_visa_details` removes the passport number, date of
  birth and expiry `retain_details_days` after the conference ends. The letter, its
  reference and the audit trail survive, so an embassy checking months later still
  gets an answer.

None of that replaces the privacy notice. It is what can be done inside one module so
that holding the data is defensible while that is outstanding.

---

Every attendee's place carries a ten-character check-in code and a QR code of it.
The QR is generated by `pyconng/apps/tickets/qr.py` -- written rather than
installed, because one short uppercase URL does not justify a dependency for a team
that finds deploying expensive. It is checked against the specification's own worked
example and by decoding its own output; **scan one with a phone before an event**,
which is the part no test can do.

The audit reads markup, so it catches what markup can show: missing labels, dead
links, unnamed controls, blocking scripts, development URLs in published content.
It cannot judge focus order once JavaScript has moved things, or text over a
photograph. Those still need a person.

---

## Key URLs

| Path | Description |
|------|-------------|
| `/` | Homepage (current year) |
| `/admin/` | Wagtail CMS admin |
| `/django-admin/` | Django admin |
| `/dashboard/` | User dashboard (login required) |
| `/tickets/` | Ticket purchase |
| `/cfp/` | Call for Proposals |
| `/grants/` | Travel Grant applications |
| `/visa/` | Visa invitation letters |
| `/visa/verify/` | Verify a letter (public, for embassies) |
| `/accounts/login/` | Sign in |
| `/accounts/signup/` | Create account |

---

## Project Structure

```
ng-pycon/
├── manage.py
├── requirements.txt
├── package.json
├── .env.example
├── pyconng/                 # Django project
│   ├── settings/            # base, dev, production
│   ├── apps/                # Django apps (tickets, cfp, grants, dashboard)
│   ├── static/              # CSS, JS, images
│   └── templates/           # Shared templates
├── home/                    # Wagtail home & pages
├── search/                  # Search
└── to_docs/                 # Documentation
```

---

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DB` | `sqlite` for SQLite, anything else for PostgreSQL | — |
| `DB_NAME` | PostgreSQL database name | `pyconng_db` |
| `DB_USER` | PostgreSQL user | `pyconng_user` |
| `DB_PASSWORD` | PostgreSQL password | `pyconng_password` |
| `DB_HOST` | PostgreSQL host | `localhost` |
| `DB_PORT` | PostgreSQL port | `5432` |
| `DB_SCHEMA` | Schema to use, created on first connect | `pyconng` |
| `SECRET_KEY` | Django secret key | — |
| `DEBUG` | Debug mode | `True` (dev) |
| `ALLOWED_HOSTS` | Comma-separated hosts | `localhost,127.0.0.1` |
| `PAYSTACK_SECRET_KEY` | Paystack API secret | — |
| `PAYSTACK_PUBLIC_KEY` | Paystack public key | — |

---

## License

MIT
