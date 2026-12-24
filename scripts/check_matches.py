import hashlib
import json
import os
import re
import smtplib
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config/matches.json"
STATE_PATH = ROOT / "state/state.json"
HEADERS = {
    "User-Agent": (
        "de-football-monitor/1.0 "
        "(https://github.com/tuomas-haapanen/de-football-monitor)"
    ),
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.7",
}
SIGNAL_PATTERN = re.compile(
    r"\b(?:vorverkauf|ticket(?:s|verkauf)?|karten|zweitmarkt|"
    r"mitglied(?:er)?|anstoß|spieltermin|verschoben|verlegt|"
    r"verkaufsstart|verkauf startet)\b",
    re.IGNORECASE,
)
MAJOR_PATTERN = re.compile(
    r"\b(?:vorverkauf|kartenverkauf|ticketverkauf|verkaufsbeginn|"
    r"verkaufsstart|verkauf beginnt|verkauf startet|tickets? (?:ab|"
    r"erhältlich|verfügbar|ausverkauft|nur noch)|karten (?:ab|"
    r"erhältlich|verfügbar|ausverkauft|nur noch)|zweitmarkt "
    r"(?:geöffnet|offen|geschlossen|verfügbar|öffnet|startet)|"
    r"spieltermin|anstoß|anpfiff|spielbeginn|kick-?off|verschoben|"
    r"verlegt|abgesagt|neuer termin|neu angesetzt|terminänderung|"
    r"kontingent|ticketlimit|pro person|pro kunde)\b",
    re.IGNORECASE,
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_local_str(dt_utc: datetime, timezone_name: str) -> str:
    local_dt = dt_utc.astimezone(ZoneInfo(timezone_name))
    return local_dt.strftime("%Y-%m-%d %H:%M %Z")


def fetch_page(url: str) -> str:
    response = requests.get(url, headers=HEADERS, timeout=25)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    return " ".join(soup.get_text(" ", strip=True).split())


def extract_signals(text: str, limit: int = 8) -> list[str]:
    snippets = []
    seen = set()
    for match in SIGNAL_PATTERN.finditer(text):
        start = max(0, match.start() - 100)
        end = min(len(text), match.end() + 180)
        snippet = " ".join(text[start:end].split())
        if snippet and snippet not in seen:
            snippets.append(snippet)
            seen.add(snippet)
        if len(snippets) >= limit:
            break
    return snippets


def extract_major_notices(text: str, limit: int = 8) -> list[str]:
    notices = []
    seen = set()
    for match in MAJOR_PATTERN.finditer(text):
        start = max(0, match.start() - 120)
        end = min(len(text), match.end() + 200)
        notice = " ".join(text[start:end].split())
        if notice and notice not in seen:
            notices.append(notice)
            seen.add(notice)
        if len(notices) >= limit:
            break
    return notices


def compare_major_notices(
    previous: list[str] | None, current: list[str]
) -> list[str]:
    if previous is None:
        return []
    old_notices = set(previous)
    new_notices = set(current)
    changes = [f"New notice: {notice}" for notice in sorted(new_notices - old_notices)]
    changes.extend(
        f"Notice removed or changed: {notice}"
        for notice in sorted(old_notices - new_notices)
    )
    return changes


def cooldown_ok(last_iso: str | None, now_dt: datetime, hours: int) -> bool:
    if not last_iso:
        return True
    try:
        previous = datetime.fromisoformat(last_iso)
    except ValueError:
        return True
    if previous.tzinfo is None:
        previous = previous.replace(tzinfo=timezone.utc)
    return now_dt - previous >= timedelta(hours=hours)


def send_webhook(message: str) -> None:
    webhook = os.getenv("ALERT_WEBHOOK_URL", "").strip()
    if not webhook:
        return
    response = requests.post(webhook, json={"content": message}, timeout=15)
    response.raise_for_status()


def send_email(subject: str, body: str) -> None:
    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587").strip() or "587")
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "").strip()
    to_addr = os.getenv("ALERT_EMAIL_TO", "").strip()

    settings = {
        "SMTP_HOST": host,
        "SMTP_USER": user,
        "SMTP_PASS": password,
        "ALERT_EMAIL_TO": to_addr,
    }
    missing = [name for name, value in settings.items() if not value]
    if len(missing) == len(settings):
        print(
            "Email not sent: configure SMTP_HOST, SMTP_USER, SMTP_PASS, "
            "and ALERT_EMAIL_TO in repository Actions secrets."
        )
        return
    if missing:
        raise RuntimeError(
            "Incomplete email configuration; missing: " + ", ".join(missing)
        )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = user
    message["To"] = to_addr
    message.set_content(body)

    with smtplib.SMTP(host, port, timeout=20) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(user, password)
        server.send_message(message)


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    timezone_name = config["timezone"]
    cooldown_hours = int(config.get("cooldown_hours", 24))
    state.setdefault("changes_log", [])
    state.setdefault("matches", {})

    now_dt = now_utc()
    checked_at = now_local_str(now_dt, timezone_name)
    alert_lines = []
    major_alert_lines = []
    error_lines = []

    for item in config["matches"]:
        match_id = item["id"]
        previous = state["matches"].get(match_id, {})
        previous_sources = previous.get("sources", {})
        current_sources = {}
        changed_urls = []
        match_errors = []
        urls = [item["club_url"]]
        fixture_url = item.get("fixture_url")
        if fixture_url:
            urls.append(fixture_url)
        if item.get("zweitmarkt_url"):
            urls.append(item["zweitmarkt_url"])

        for url in urls:
            prior_source = previous_sources.get(url, {})
            try:
                page_text = fetch_page(url)
            except requests.RequestException as exc:
                current_sources[url] = {
                    **prior_source,
                    "error": str(exc),
                    "last_attempt_local": checked_at,
                }
                match_errors.append(f"{url}: {exc}")
                continue

            page_hash = hashlib.sha256(page_text.encode("utf-8")).hexdigest()
            changed = (
                prior_source.get("hash") is not None
                and prior_source["hash"] != page_hash
            )
            current_sources[url] = {
                "hash": page_hash,
                "checked_local": checked_at,
                "changed": changed,
                "error": None,
                "signals": extract_signals(page_text),
                "major_notices": extract_major_notices(page_text),
            }
            major_changes = compare_major_notices(
                prior_source.get("major_notices"),
                current_sources[url]["major_notices"],
            )
            if major_changes:
                major_alert_lines.append(
                    f"- {item['match']} — {url}\n"
                    + "\n".join(f"  {change}" for change in major_changes)
                )
            if changed:
                changed_urls.append(url)
            time.sleep(1)

        last_alerted = previous.get("last_alerted_iso")
        status = "source_error" if match_errors and not any(
            source.get("checked_local") == checked_at
            for source in current_sources.values()
        ) else "monitoring"

        if changed_urls:
            status = "source_changed"
            entry = (
                f"{checked_at} — {item['match']}: "
                f"official page content changed; check the linked source."
            )
            state["changes_log"].insert(0, entry)
            state["changes_log"] = state["changes_log"][:50]
            if cooldown_ok(last_alerted, now_dt, cooldown_hours):
                alert_lines.append(
                    f"- {item['match']}: " + ", ".join(changed_urls)
                )
                last_alerted = now_dt.isoformat()

        if match_errors:
            error_lines.append(
                f"- {item['match']}: " + "; ".join(match_errors)
            )
            if status != "source_error":
                status = "partial_source_error"

        successful_checks = [
            source["checked_local"]
            for source in current_sources.values()
            if source.get("checked_local")
        ]
        fixture_source = current_sources.get(fixture_url, {}) if fixture_url else {}
        previous_fixture = previous.get("fixture", {})
        if not fixture_url:
            fixture_state = {
                **previous_fixture,
                "status": "source_missing",
                "source_url": None,
                "fixed_date": previous_fixture.get("fixed_date"),
                "fixed_time": previous_fixture.get("fixed_time"),
            }
        elif fixture_source.get("error"):
            fixture_state = {
                **previous_fixture,
                "status": "source_error",
                "source_url": fixture_url,
                "checked_local": fixture_source.get("last_attempt_local"),
            }
        else:
            fixture_state = {
                **previous_fixture,
                "status": (
                    "review_update"
                    if fixture_source.get("changed")
                    and fixture_source.get("major_notices")
                    else "monitoring"
                ),
                "source_url": fixture_url,
                "checked_local": fixture_source.get("checked_local"),
                "candidate_notices": fixture_source.get("major_notices", []),
            }
        state["matches"][match_id] = {
            **previous,
            "status": status,
            "sources": current_sources,
            "fixture": fixture_state,
            "last_ok_local": max(successful_checks, default=None),
            "last_alerted_iso": last_alerted,
        }

    state["last_checked_local"] = checked_at
    STATE_PATH.write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    if alert_lines or major_alert_lines or error_lines:
        body_parts = [f"German football monitor ({checked_at})"]
        if alert_lines:
            body_parts.append(
                f"\nSource page changes (cooldown {cooldown_hours} h):"
            )
            body_parts.extend(alert_lines)
        if major_alert_lines:
            body_parts.append("\nPossible major ticket or fixture changes:")
            body_parts.extend(major_alert_lines)
        if error_lines:
            body_parts.append("\nSource fetch errors:")
            body_parts.extend(error_lines)
        body = "\n".join(body_parts)
        print(body)
        if alert_lines or error_lines:
            send_webhook(body)
        if major_alert_lines:
            major_body = "\n".join(
                [
                    f"Major football tracking change ({checked_at})",
                    "Possible ticket-sale, availability, resale, or fixture notice:",
                    *major_alert_lines,
                    "",
                    "Please verify the details on the linked official source.",
                ]
            )
            send_email(
                f"Major football tracking change ({checked_at})", major_body
            )
    else:
        print(f"No page changes or fetch errors ({checked_at}).")


if __name__ == "__main__":
    main()
