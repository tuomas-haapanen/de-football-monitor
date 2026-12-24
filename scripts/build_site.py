import html
import json
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config/matches.json"
STATE_PATH = ROOT / "state/state.json"
OUT_PATH = ROOT / "docs/index.html"


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def kickoff_label(item: dict, timezone_name: str) -> str:
    match_date = date.fromisoformat(item["date"])
    match_time = time.fromisoformat(item["kickoff"])
    kickoff = datetime.combine(
        match_date, match_time, tzinfo=ZoneInfo(timezone_name)
    )
    return kickoff.strftime("%d.%m.%Y %H:%M %Z")


def source_signals(match_state: dict) -> list[str]:
    signals = []
    for url, source in match_state.get("sources", {}).items():
        for text in source.get("signals", []):
            signals.append(f"{text} ({url})")
    return signals[:6]


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    state_matches = state.get("matches", {})
    last_checked = state.get("last_checked_local") or "Ei vielä tarkistettu"
    timezone_name = config["timezone"]
    changes = state.get("changes_log", [])

    rows = []
    for item in config["matches"]:
        match_state = state_matches.get(item["id"], {})
        status = match_state.get("status", "unconfirmed")
        status_labels = {
            "unconfirmed": "Ei vielä tarkistettu",
            "monitoring": "Seurannassa",
            "source_changed": "Lähdesivu muuttui — tarkista",
            "source_error": "Lähde ei vastannut",
            "partial_source_error": "Osa lähteistä ei vastannut",
        }
        status_label = status_labels.get(status, status)
        badge_class = "badge changed" if status == "source_changed" else "badge"
        priority_badge = ""
        if item.get("priority") == "high":
            priority_badge = '<span class="badge priority">Erityisseuranta</span>'

        sale_info = match_state.get("vvk_start") or "Ei vahvistettua tietoa"
        limit_info = match_state.get("limit") or "Ei vahvistettua tietoa"
        zweitmarkt = match_state.get("zweitmarkt") or "Tuntematon"
        checked = match_state.get("last_ok_local") or "—"
        links = [item["club_url"]]
        if item.get("zweitmarkt_url"):
            links.append(item["zweitmarkt_url"])
        link_markup = "<br>".join(
            f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">'
            f'{ "Zweitmarkt" if url == item.get("zweitmarkt_url") else "Virallinen lippusivu" }'
            "</a>"
            for url in links
        )
        signals = source_signals(match_state)
        if signals:
            signal_markup = "<ul>" + "".join(
                f"<li>{esc(signal)}</li>" for signal in signals
            ) + "</ul>"
        else:
            signal_markup = (
                '<span class="muted">Ei poimittuja lippu- tai '
                "aikataulu-ilmoituksia.</span>"
            )

        source_errors = [
            f"{url}: {source['error']}"
            for url, source in match_state.get("sources", {}).items()
            if source.get("error")
        ]
        error_markup = ""
        if source_errors:
            error_markup = (
                '<div class="error">'
                + "<br>".join(esc(error) for error in source_errors)
                + "</div>"
            )

        rows.append(
            f"""
            <tr>
              <td><strong>{esc(item['match'])}</strong><br>
                <span class="muted">{esc(item['league'])}</span>
                {priority_badge}
              </td>
              <td>{esc(kickoff_label(item, timezone_name))}<br>
                <span class="muted">{esc(item['stadium'])}, {esc(item['city'])}</span>
              </td>
              <td><span class="{badge_class}">{esc(status_label)}</span><br>
                <span class="muted">Tarkistettu: {esc(checked)}</span>
                {error_markup}
              </td>
              <td>{esc(sale_info)}<br>
                <span class="muted">Rajoitus: {esc(limit_info)}</span><br>
                <span class="muted">Zweitmarkt: {esc(zweitmarkt)}</span>
              </td>
              <td>{signal_markup}</td>
              <td>{link_markup}</td>
            </tr>
            """
        )

    log_markup = "".join(
        f"<li>{esc(entry)}</li>" for entry in changes[:15]
    ) or "<li>Ei havaittuja sivumuutoksia vielä.</li>"

    page = f"""<!doctype html>
<html lang="fi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Kymmenen saksalaisen jalkapallo-ottelun aikataulu- ja lippuseuranta.">
  <title>Saksan futismatka — ottelu- ja lippuseuranta</title>
  <style>
    :root {{ color-scheme: dark; font-family: system-ui, -apple-system, sans-serif; }}
    body {{ margin: 0; background: #0f172a; color: #e2e8f0; }}
    .wrap {{ max-width: 1280px; margin: 0 auto; padding: 24px; }}
    h1 {{ margin: 0 0 6px; font-size: 1.65rem; }}
    .meta, .muted {{ color: #94a3b8; }}
    .meta {{ margin-bottom: 18px; }}
    .notice, .card {{ background: #1e293b; border-radius: 12px; padding: 16px; margin-bottom: 18px; }}
    .notice {{ border-left: 4px solid #f59e0b; }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; min-width: 980px; border-collapse: collapse; font-size: .92rem; }}
    th, td {{ text-align: left; padding: 11px 12px; border-bottom: 1px solid #334155; vertical-align: top; }}
    th {{ color: #cbd5e1; font-weight: 600; }}
    a {{ color: #38bdf8; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .badge {{ display: inline-block; margin: 3px 4px 3px 0; padding: 3px 8px; border-radius: 999px; background: #334155; font-size: .75rem; }}
    .priority {{ background: #ca8a04; color: #0f172a; font-weight: 700; }}
    .changed {{ background: #7f1d1d; color: #fecaca; }}
    .error {{ color: #fca5a5; overflow-wrap: anywhere; font-size: .82rem; margin-top: 6px; }}
    ul {{ margin: 6px 0 0; padding-left: 18px; }}
    li {{ margin-bottom: 5px; }}
    .fine-print {{ color: #94a3b8; font-size: .88rem; line-height: 1.5; }}
  </style>
</head>
<body>
  <main class="wrap">
    <h1>Saksan futismatka — ottelu- ja lippuseuranta</h1>
    <div class="meta">Seurantaikkuna: {esc(config['target_window'].replace('..', ' – '))}
      · Viimeksi tarkistettu: {esc(last_checked)} ({esc(timezone_name)})</div>

    <section class="notice">
      <strong>Huomio:</strong> Automaattinen seuranta havaitsee virallisten lähdesivujen
      tekstimuutoksia ja näyttää niistä mahdollisia lippu-/aikatauluilmoituksia.
      Se ei voi vahvistaa myynnin alkua tai ottelupäivän muutosta pelkän sivumuutoksen
      perusteella. Tarkista tiedot aina virallisesta lähteestä.
    </section>

    <section class="card table-wrap">
      <table>
        <thead>
          <tr>
            <th>Ottelu</th><th>Suunniteltu aika ja stadion</th>
            <th>Lähteen tila</th><th>Lippuinfo</th>
            <th>Mahdolliset ilmoitukset</th><th>Viralliset lähteet</th>
          </tr>
        </thead>
        <tbody>{''.join(rows)}</tbody>
      </table>
    </section>

    <section class="card">
      <strong>Viimeisimmät lähdesivujen muutokset</strong>
      <ul>{log_markup}</ul>
    </section>

    <p class="fine-print">
      Aikataulu on käyttäjän toimittama suunnitelma. Lippu- ja aikataulutiedot
      vahvistuvat vain, jos ne näkyvät lähdesivulla; sivun muutos ei itsessään
      tarkoita ottelun tai lipunmyynnin muutosta. Seuranta tarkistaa sivut kerran
      päivässä. Näytettävät ajat ovat Helsingin ajassa.
    </p>
  </main>
</body>
</html>
"""
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        "\n".join(line.rstrip() for line in page.splitlines()) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
