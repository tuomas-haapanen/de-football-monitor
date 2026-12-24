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

    if not (host and user and password and to_addr):
        return

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = user
    message["To"] = to_addr
    message.set_content(body)

    with smtplib.SMTP(host, port, timeout=20) as server:
        server.starttls()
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
    error_lines = []

    for item in config["matches"]:
        match_id = item["id"]
        previous = state["matches"].get(match_id, {})
        previous_sources = previous.get("sources", {})
        current_sources = {}
        changed_urls = []
        match_errors = []
        urls = [item["club_url"]]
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
            }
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
        state["matches"][match_id] = {
            **previous,
            "status": status,
            "sources": current_sources,
            "last_ok_local": max(successful_checks, default=None),
            "last_alerted_iso": last_alerted,
        }

    state["last_checked_local"] = checked_at
    STATE_PATH.write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    if alert_lines or error_lines:
        body_parts = [f"German football monitor ({checked_at})"]
        if alert_lines:
            body_parts.append(
                f"\nPossible source changes (cooldown {cooldown_hours} h):"
            )
            body_parts.extend(alert_lines)
        if error_lines:
            body_parts.append("\nSource fetch errors:")
            body_parts.extend(error_lines)
        body = "\n".join(body_parts)
        print(body)
        send_webhook(body)
        send_email(f"Football monitor update ({checked_at})", body)
    else:
        print(f"No page changes or fetch errors ({checked_at}).")


if __name__ == "__main__":
    main()
