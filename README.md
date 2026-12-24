# German Football Match and Ticket Monitor

A Finnish-language GitHub Pages site for the ten matches selected for
23–25 April 2027. GitHub Actions checks the official ticket pages once per day,
records text changes, builds the site, and deploys it.

## What it monitors

- The listed club ticket pages and the BVB secondary-market page.
- Visible page text and short snippets containing ticket or fixture-related terms.
- Source availability and the time of the last successful check.

This is a change detector, not a club ticket API. It does **not** reliably extract
or verify a ticket-sale start date, ticket limit, price, or fixture rescheduling.
A changed page is only a prompt to inspect the official source; it is not proof
that a match or sale date changed. Some sites may render content in JavaScript,
block automated requests, or change their layout. The page shows fetch errors
instead of treating those cases as confirmation.

The planned fixtures, kickoff times, stadiums, and cities are the values supplied
for this project. They are displayed in `Europe/Helsinki` time. The monitor does
not independently verify those schedule details.

## Fixture date/time status and filters

Each match card shows the league, teams, planned kickoff, stadium/city, the
presale start, ticket limit, resale status, and direct links to club ticketing
and league schedule pages. Ticket fields display “Ei vahvistettu” until their
values are entered in `state/state.json`; the monitor detects source changes
but does not automatically extract those values. The league marks are
locally-rendered labels, not official league artwork. Team crests are custom
monograms in club colors, not official club logos. The league schedule links
lead to the official competition schedule pages; they are not yet match-specific
pages for the still-unconfirmed April 2027 fixtures.

The supplied stadium photos form a fixed full-page backdrop. Muted stadium
videos cycle behind the page content; videos are disabled for reduced-motion
preferences and data-saving browser connections. Translucent match cards keep
the text readable over the imagery.
The league, team, and date filters run in the visitor's browser. The date filter
uses a confirmed date from `state/state.json` when one exists; otherwise it uses
the supplied planned date.

`fixture_url` is currently `null` for every match because the supplied links are
ticket pages, not official fixture schedules. Until verified fixture URLs and a
match-specific date/time extractor are added, cards correctly remain
unconfirmed; a page text change alone must not be presented as a fixed kickoff.

## GitHub setup

1. In the repository, open **Settings → Pages** and set the build/deployment
   source to **GitHub Actions**.
2. The workflow runs daily at 13:00 UTC and can also be started from
   **Actions → Monitor German Football Tickets → Run workflow**.
3. Optional notifications:
   - Add `ALERT_WEBHOOK_URL` as a repository Actions secret to send Discord-style
     alerts for source changes and fetch errors.
   - Email is sent when detected notice text changes about ticket presales,
     ticket availability/limits, resale opening/closing, or fixture dates/times.
     Ordinary page edits do not send email. The first successful check records
     a baseline and does not send an alert.
   - To enable email, open **Settings → Secrets and variables → Actions** and
     add `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, and
     `ALERT_EMAIL_TO` as repository secrets. For Gmail, use `smtp.gmail.com`,
     port `587`, your email address as `SMTP_USER`, and a Google App Password
     as `SMTP_PASS` (not your normal account password). Other providers need
     their own SMTP host and credentials.
   - Never put email passwords or app passwords in the code or paste them into
     chat. Without SMTP secrets, the site still updates, but email cannot be sent.
4. After the first successful workflow run, GitHub shows the published Pages URL
   under **Settings → Pages** and on the workflow run.

The workflow has repository content write permission so it can commit monitoring
history; it only changes `state/state.json`. Do not put credentials in the config
or state files.

## Run locally

Requires Python 3.12. From the repository directory:

```sh
python -m pip install -r requirements.txt
python scripts/check_matches.py
python scripts/build_site.py
```

The check makes one request per configured official source and waits briefly
between successful requests. It does not sign in, purchase tickets, or bypass
queues.

## Configuration

Edit `config/matches.json` to change match details, source URLs, the timezone,
or the alert cooldown. Monitoring history and hashes live in `state/state.json`;
the HTML page is generated at `docs/index.html` and should not be edited by hand.
