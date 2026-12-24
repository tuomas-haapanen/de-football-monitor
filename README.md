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

## GitHub setup

1. In the repository, open **Settings → Pages** and set the build/deployment
   source to **GitHub Actions**.
2. The workflow runs daily at 13:00 UTC and can also be started from
   **Actions → Monitor German Football Tickets → Run workflow**.
3. Optional notifications:
   - Add `ALERT_WEBHOOK_URL` as a repository Actions secret to send Discord-style
     webhook alerts.
   - For email, add `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, and
     `ALERT_EMAIL_TO` as repository Actions secrets.
   - Without these secrets, the website still updates; notifications are skipped.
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
