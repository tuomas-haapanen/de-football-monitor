import html
import json
import re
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


def team_crest(team: str, team_marks: dict) -> str:
    profile = team_marks.get(team, {})
    mark = profile.get("mark", "".join(part[0] for part in team.split()[:3]))
    color = profile.get("color", "#343a31")
    ink = profile.get("ink", "#f2f1e9")
    if not all(
        isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)
        for value in (color, ink)
    ):
        raise ValueError(f"Invalid team mark color for {team}")
    return (
        '<svg class="club-crest" viewBox="0 0 64 72" aria-hidden="true">'
        f'<path d="M6 5h52v35c0 12-10 23-26 29C16 63 6 52 6 40z" '
        f'fill="{color}" stroke="#d8dbcf" stroke-width="2"/>'
        '<path d="M12 11h40v29c0 9-7 17-20 23C19 57 12 49 12 40z" '
        'fill="none" stroke="rgba(16,18,15,.35)" stroke-width="1"/>'
        f'<text x="32" y="39" text-anchor="middle" dominant-baseline="middle" '
        f'font-family="system-ui, sans-serif" font-size="13" font-weight="900" '
        f'letter-spacing="-.5" fill="{ink}">{esc(mark)}</text></svg>'
    )


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    state_matches = state.get("matches", {})
    timezone_name = config["timezone"]
    last_checked = state.get("last_checked_local")
    changes = state.get("changes_log", [])
    matches = config["matches"]
    league_resources = config.get("league_resources", {})
    team_marks = config.get("team_marks", {})
    leagues = list(dict.fromkeys(item["league"] for item in matches))
    team_names = sorted(
        {
            team
            for item in matches
            for team in item["match"].split(" – ", maxsplit=1)
        }
    )
    match_date = date.fromisoformat(matches[0]["date"])
    target_start, target_end = config["target_window"].split("..")
    target_start_date = date.fromisoformat(target_start)
    target_end_date = date.fromisoformat(target_end)
    target_window = (
        f"{target_start_date.day}.–{target_end_date.day}."
        f"{target_end_date:%m.%Y}"
    )
    month_names = (
        "tammikuu", "helmikuu", "maaliskuu", "huhtikuu", "toukokuu",
        "kesäkuu", "heinäkuu", "elokuu", "syyskuu", "lokakuu",
        "marraskuu", "joulukuu",
    )
    month_label = (
        f"{month_names[match_date.month - 1]} / {match_date.year}"
    )
    cards = []
    date_states = {}
    for item in matches:
        match_state = state_matches.get(item["id"], {})
        match_teams = item["match"].split(" – ", maxsplit=1)
        home, away = (
            match_teams if len(match_teams) == 2 else (item["match"], "")
        )
        home_crest = team_crest(home, team_marks)
        away_crest = team_crest(away, team_marks)
        fixture_state = match_state.get("fixture", {})
        fixed_date = fixture_state.get("fixed_date")
        fixed_time = fixture_state.get("fixed_time")
        is_fixed = bool(
            fixture_state.get("status") == "confirmed"
            and fixed_date
            and fixed_time
        )
        display_date = fixed_date if is_fixed else item["date"]
        display_time = fixed_time if is_fixed else item["kickoff"]
        shown_kickoff = kickoff_label(
            {**item, "date": display_date, "kickoff": display_time},
            timezone_name,
        )
        league_info = league_resources.get(item["league"], {})
        league_mark = league_info.get("mark", item["league"])
        links = [(item["club_url"], "Virallinen lippusivu")]
        if item.get("fixture_url"):
            links.insert(0, (item["fixture_url"], "Virallinen otteluohjelma"))
        if item.get("zweitmarkt_url"):
            links.append((item["zweitmarkt_url"], "Jälleenmyynti"))
        if league_info.get("fixtures_url"):
            links.append((league_info["fixtures_url"], "Sarjan otteluohjelma"))

        source_links = "".join(
            f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">'
            f"{esc(label)} <span aria-hidden=\"true\">↗</span></a>"
            for url, label in links
        )
        presale = match_state.get("vvk_start") or "Ei vahvistettu"
        ticket_limit = match_state.get("limit") or "Ei vahvistettu"
        resale = match_state.get("zweitmarkt") or "unknown"
        resale_labels = {
            "unknown": "Ei vahvistettu",
            "unconfirmed": "Ei vahvistettu",
            "closed": "Suljettu",
            "open": "Avoinna",
        }
        resale = resale_labels.get(str(resale).lower(), resale)
        card_class = "fixture-card"
        effective_date = str(display_date)
        date_states.setdefault(effective_date, set()).add(is_fixed)
        cards.append(
            f"""
            <article class="{card_class}"
              data-league="{esc(item['league'])}"
              data-home="{esc(home)}"
              data-away="{esc(away)}"
              data-date="{esc(effective_date)}">
              <div class="fixture-topline">
                <span class="league-identity">
                  <span class="league-mark" aria-hidden="true">{esc(league_mark)}</span>
                  <span class="league-tag">{esc(item['league'])}</span>
                </span>
                <span class="fixture-time">{esc(shown_kickoff)}</span>
              </div>
              <div class="teams">
                <div class="team-side">
                  {home_crest}
                  <div class="team-name">{esc(home)}</div>
                </div>
                <div class="versus" aria-label="vastaan">VS</div>
                <div class="team-side">
                  {away_crest}
                  <div class="team-name away">{esc(away)}</div>
                </div>
              </div>
              <div class="venue">
                <span class="venue-mark" aria-hidden="true"></span>
                {esc(item['stadium'])} <span class="venue-city">/ {esc(item['city'])}</span>
              </div>
              <dl class="ticket-strip">
                <div><dt>Ennakkomyynti</dt><dd>{esc(presale)}</dd></div>
                <div><dt>Lippukiintiö</dt><dd>{esc(ticket_limit)}</dd></div>
                <div><dt>Jälleenmyynti</dt><dd>{esc(resale)}</dd></div>
              </dl>
              <div class="source-links">{source_links}</div>
            </article>
            """
        )

    league_options = "".join(
        f'<option value="{esc(league)}">{esc(league)}</option>'
        for league in leagues
    )
    team_options = "".join(
        f'<option value="{esc(team)}">{esc(team)}</option>'
        for team in team_names
    )
    date_options = "".join(
        f'<option value="{esc(date_value)}">'
        f'{date.fromisoformat(date_value):%d.%m.%Y} '
        f'({"vahvistettu" if states == {True} else "alustava" if states == {False} else "seurattava"})'
        "</option>"
        for date_value, states in sorted(date_states.items())
    )

    activity_items = "".join(
        f"<li>{esc(entry)}</li>" for entry in changes[:8]
    ) or '<li class="quiet">Seuranta ei ole vielä havainnut muutoksia.</li>'
    checked_label = last_checked or "Ei vielä ajettu"
    league_tags = "".join(
        f'<span class="league-chip">{esc(league)}</span>' for league in leagues
    )
    page = f"""<!doctype html>
<html lang="fi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#10120f">
  <meta name="description" content="Bundetour kevät 2027: otteluohjelma, aikataulu- ja lippuseuranta.">
  <link rel="icon" href="data:,">
  <title>Bundetour 2027 kevät — futismatkan seuranta</title>
  <style>
    :root {{
      color-scheme: dark;
      --bg: #10120f;
      --surface: #181b17;
      --surface-raised: #1e221d;
      --line: rgba(235, 239, 222, .13);
      --text: #f2f1e9;
      --muted: #9c9f94;
      --lime: #d3f36b;
      --orange: #ff8659;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      font-synthesis: none;
      text-rendering: optimizeLegibility;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      color: var(--text);
      background:
        radial-gradient(ellipse at 86% 13%, rgba(147, 177, 82, .11), transparent 34rem),
        radial-gradient(ellipse at 3% 43%, rgba(215, 116, 73, .07), transparent 30rem),
        var(--bg);
      min-height: 100vh;
    }}
    a {{ color: inherit; }}
    a:focus-visible, summary:focus-visible {{ outline: 2px solid var(--lime); outline-offset: 4px; }}
    .page-shell {{ max-width: 1440px; margin: auto; padding: 0 42px; }}
    .masthead {{
      height: 78px; display: flex; align-items: center; justify-content: space-between;
      border-bottom: 1px solid var(--line); letter-spacing: .12em; text-transform: uppercase;
      font-size: .7rem; font-weight: 750;
    }}
    .brand {{ display: flex; align-items: center; gap: 12px; }}
    .brand-mark {{
      width: 35px; height: 35px; display: grid; place-items: center;
      color: #14170e; background: var(--lime); border-radius: 50%;
      font-size: .66rem; letter-spacing: -.04em; font-weight: 950;
    }}
    .brand-name {{ color: var(--text); }}
    .masthead-note {{ color: var(--muted); }}
    .masthead-note b {{ color: var(--lime); font-weight: 750; }}
    .hero {{
      position: relative; display: grid; grid-template-columns: minmax(0, 1fr) 285px;
      gap: 48px; align-items: end; padding: 78px 0 68px; overflow: hidden;
      border-bottom: 1px solid var(--line);
    }}
    .hero::after {{
      content: ""; position: absolute; z-index: -1; width: 410px; height: 410px;
      right: 46px; top: 10px; border: 1px solid rgba(211, 243, 107, .11);
      border-radius: 50%; box-shadow: 0 0 0 42px rgba(211, 243, 107, .025),
      0 0 0 84px rgba(211, 243, 107, .02);
    }}
    .eyebrow {{ color: var(--lime); text-transform: uppercase; letter-spacing: .17em; font-size: .69rem; font-weight: 800; }}
    h1 {{
      max-width: 920px; margin: 23px 0 20px; font-size: clamp(3.8rem, 9.5vw, 8.6rem);
      line-height: .84; letter-spacing: -.09em; text-transform: uppercase; font-weight: 900;
    }}
    h1 span {{ display: block; color: var(--lime); }}
    .hero-copy {{ max-width: 560px; margin: 0; color: #b7b9af; font-size: 1rem; line-height: 1.65; }}
    .hero-aside {{
      position: relative; z-index: 1; padding: 25px 0 0 24px;
      border-left: 1px solid rgba(211, 243, 107, .45);
    }}
    .date-kicker {{ display: block; color: var(--muted); text-transform: uppercase; letter-spacing: .15em; font-size: .66rem; }}
    .date-large {{ margin: 12px 0 5px; font-size: clamp(2.4rem, 4vw, 4rem); line-height: .95; letter-spacing: -.075em; font-weight: 850; }}
    .date-month {{ color: var(--lime); font-size: .8rem; letter-spacing: .12em; text-transform: uppercase; }}
    .hero-meta {{ margin-top: 24px; padding-top: 16px; border-top: 1px solid var(--line); color: var(--muted); font-size: .78rem; line-height: 1.7; }}
    .hero-meta strong {{ color: var(--text); }}
    .stats {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1px; margin: 27px 0 0; background: var(--line); border: 1px solid var(--line); }}
    .stat {{ padding: 17px 20px; background: var(--bg); }}
    .stat-number {{ display: block; color: var(--lime); font-size: 1.75rem; font-weight: 850; letter-spacing: -.06em; }}
    .stat-label {{ display: block; margin-top: 3px; color: var(--muted); font-size: .65rem; letter-spacing: .1em; text-transform: uppercase; }}
    .section-heading {{
      display: flex; align-items: end; justify-content: space-between; gap: 20px;
      padding: 54px 0 22px;
    }}
    .section-heading h2 {{ margin: 0; font-size: clamp(1.7rem, 3vw, 2.45rem); letter-spacing: -.055em; }}
    .section-heading p {{ margin: 7px 0 0; color: var(--muted); font-size: .83rem; }}
    .league-chips {{ display: flex; gap: 7px; flex-wrap: wrap; justify-content: end; }}
    .league-chip {{ padding: 7px 10px; border: 1px solid var(--line); border-radius: 99px; color: #c7c9c0; font-size: .67rem; }}
    .filters {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)) auto; gap: 10px; align-items: end; margin: 3px 0 16px; padding: 14px; border: 1px solid var(--line); background: rgba(24, 27, 23, .62); }}
    .filters label {{ display: grid; gap: 6px; color: var(--muted); font-size: .62rem; letter-spacing: .1em; text-transform: uppercase; }}
    .filters select, .filters button {{ min-width: 0; height: 39px; padding: 0 11px; border: 1px solid rgba(235, 239, 222, .2); border-radius: 3px; color: var(--text); background: #10120f; font: inherit; font-size: .76rem; }}
    .filters select:focus-visible, .filters button:focus-visible {{ outline: 2px solid var(--lime); outline-offset: 2px; }}
    .filters button {{ color: var(--lime); cursor: pointer; }}
    .filters button:hover {{ border-color: var(--lime); }}
    .filter-result {{ grid-column: 1 / -1; color: var(--muted); font-size: .68rem; }}
    .fixture-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 13px; }}
    .fixture-card[hidden] {{ display: none; }}
    .fixture-card {{
      position: relative; min-width: 0; padding: 21px 23px 16px; overflow: hidden;
      background: linear-gradient(145deg, rgba(33, 37, 31, .96), rgba(22, 25, 21, .96));
      border: 1px solid var(--line); border-radius: 4px;
      transition: transform .2s ease, border-color .2s ease, background .2s ease;
    }}
    .fixture-card:hover {{ transform: translateY(-3px); border-color: rgba(211, 243, 107, .44); }}
    .fixture-topline {{ display: flex; align-items: center; gap: 8px; min-height: 24px; padding-right: 56px; }}
    .league-identity {{ display: inline-flex; align-items: center; gap: 8px; min-width: 0; }}
    .league-mark {{ display: inline-grid; min-width: 34px; height: 27px; place-items: center; padding: 0 5px; border: 1px solid rgba(211, 243, 107, .55); color: var(--lime); font-size: .55rem; font-weight: 900; letter-spacing: -.03em; }}
    .league-tag {{ color: var(--lime); font-size: .65rem; text-transform: uppercase; letter-spacing: .13em; font-weight: 800; }}
    .fixture-time {{ margin-left: auto; color: #c6c8bd; font-size: .69rem; font-variant-numeric: tabular-nums; white-space: nowrap; }}
    .teams {{ display: grid; grid-template-columns: minmax(0, 1fr) 28px minmax(0, 1fr); gap: 9px; align-items: start; margin: 25px 0 18px; }}
    .team-side {{ display: flex; min-width: 0; flex-direction: column; align-items: center; gap: 9px; text-align: center; }}
    .club-crest {{ display: block; width: 49px; height: 55px; flex: 0 0 auto; filter: drop-shadow(0 5px 8px rgba(0, 0, 0, .28)); }}
    .team-name {{ font-size: clamp(1rem, 1.8vw, 1.45rem); font-weight: 820; line-height: 1.08; letter-spacing: -.045em; overflow-wrap: anywhere; }}
    .team-name.away {{ text-align: center; }}
    .versus {{ margin-top: 21px; color: #767b6d; font-size: .57rem; text-align: center; font-weight: 800; letter-spacing: .06em; }}
    .venue {{ display: flex; align-items: center; gap: 8px; min-height: 22px; color: #d2d3cb; font-size: .76rem; }}
    .venue-mark {{ width: 7px; height: 7px; flex: 0 0 auto; border: 1px solid var(--lime); transform: rotate(45deg); }}
    .venue-city {{ color: var(--muted); }}
    .quiet {{ color: var(--muted); font-size: .74rem; line-height: 1.5; }}
    .ticket-strip {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 18px 0 0; }}
    .ticket-strip > div {{ min-width: 0; padding: 10px 11px; background: rgba(12, 14, 11, .42); border: 1px solid var(--line); }}
    .ticket-strip dt {{ color: var(--muted); font-size: .57rem; line-height: 1.35; letter-spacing: .08em; text-transform: uppercase; }}
    .ticket-strip dd {{ margin: 5px 0 0; color: var(--text); font-size: .72rem; line-height: 1.35; overflow-wrap: anywhere; }}
    .source-links {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 20px; padding-top: 13px; border-top: 1px solid var(--line); }}
    .source-links a {{ display: inline-flex; min-height: 38px; align-items: center; gap: 6px; padding: 0 11px; border: 1px solid rgba(211, 243, 107, .28); border-radius: 3px; color: var(--lime); font-size: .7rem; text-decoration: none; }}
    .source-links a:hover {{ text-decoration: underline; }}
    .atmosphere {{ margin: 46px 0 7px; }}
    .atmosphere-heading {{ display: flex; align-items: end; justify-content: space-between; gap: 20px; margin-bottom: 17px; }}
    .atmosphere-heading h2 {{ margin: 6px 0 0; font-size: clamp(1.7rem, 3vw, 2.45rem); letter-spacing: -.055em; }}
    .atmosphere-heading p {{ max-width: 360px; margin: 0; color: var(--muted); font-size: .75rem; line-height: 1.5; }}
    .media-grid {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }}
    .media-card {{ min-width: 0; margin: 0; overflow: hidden; background: var(--surface); border: 1px solid var(--line); }}
    .media-card img, .media-card video {{ display: block; width: 100%; aspect-ratio: 4 / 3; object-fit: cover; background: #080908; }}
    .media-card video {{ object-fit: contain; }}
    .media-card figcaption {{ min-height: 43px; padding: 10px 11px; color: #d3d4ca; font-size: .65rem; line-height: 1.4; }}
    .activity {{ display: grid; grid-template-columns: 230px minmax(0, 1fr); gap: 28px; margin: 42px 0 0; padding: 23px; border: 1px solid var(--line); background: rgba(24, 27, 23, .62); }}
    .activity h2 {{ margin: 0; font-size: 1rem; letter-spacing: -.02em; }}
    .activity-intro {{ margin-top: 7px; color: var(--muted); font-size: .7rem; line-height: 1.5; }}
    .activity ul {{ margin: 0; padding-left: 17px; color: #c6c8bf; font-size: .76rem; line-height: 1.7; }}
    .notice {{ display: flex; align-items: flex-start; gap: 12px; margin: 16px 0 0; padding: 14px 17px; background: rgba(255, 134, 89, .07); border-left: 2px solid var(--orange); }}
    .notice-mark {{ color: var(--orange); font-weight: 900; }}
    .notice p {{ margin: 0; color: #b8b9b0; font-size: .75rem; line-height: 1.55; }}
    .notice strong {{ color: #f0c1a8; }}
    footer {{ display: flex; justify-content: space-between; gap: 20px; margin-top: 50px; padding: 20px 0 27px; border-top: 1px solid var(--line); color: #82877b; font-size: .66rem; line-height: 1.6; }}
    footer span:last-child {{ text-align: right; }}
    @media (max-width: 900px) {{
      .page-shell {{ padding: 0 24px; }}
      .hero {{ grid-template-columns: minmax(0, 1fr) 220px; gap: 22px; padding: 65px 0 52px; }}
      .fixture-grid {{ gap: 10px; }}
      .fixture-card {{ padding: 18px 17px 14px; }}
      .media-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
      .activity {{ grid-template-columns: 180px minmax(0, 1fr); }}
    }}
    @media (max-width: 650px) {{
      .page-shell {{ padding: 0 17px; }}
      .masthead {{ height: 64px; font-size: .58rem; }}
      .brand-mark {{ width: 30px; height: 30px; }}
      .masthead-note {{ max-width: 125px; text-align: right; line-height: 1.5; }}
      .hero {{ display: block; padding: 55px 0 31px; }}
      .hero::after {{ width: 230px; height: 230px; top: 105px; right: -103px; }}
      h1 {{ margin: 19px 0 15px; font-size: clamp(2.9rem, 13.2vw, 5.2rem); }}
      .hero-copy {{ max-width: 430px; font-size: .88rem; }}
      .hero-aside {{ display: grid; grid-template-columns: 1fr 1fr; align-items: end; gap: 8px 18px; margin-top: 28px; padding: 0; border: 0; }}
      .hero-aside .date-kicker {{ grid-column: 1 / -1; }}
      .date-large {{ margin: 2px 0; font-size: 2.8rem; }}
      .date-month {{ text-align: right; }}
      .hero-meta {{ grid-column: 1 / -1; margin-top: 7px; padding-top: 10px; }}
      .stats {{ margin-top: 20px; }}
      .stat {{ padding: 13px 10px; }}
      .stat-number {{ font-size: 1.45rem; }}
      .stat-label {{ font-size: .55rem; }}
      .section-heading {{ display: block; padding: 39px 0 18px; }}
      .league-chips {{ justify-content: start; margin-top: 14px; }}
      .filters {{ grid-template-columns: 1fr 1fr; }}
      .filters button {{ width: 100%; }}
      .fixture-grid {{ grid-template-columns: 1fr; }}
      .fixture-card {{ padding: 19px 19px 15px; }}
      .team-name {{ font-size: 1.12rem; }}
      .club-crest {{ width: 43px; height: 49px; }}
      .ticket-strip {{ gap: 6px; }}
      .ticket-strip > div {{ padding: 9px 8px; }}
      .ticket-strip dt {{ font-size: .54rem; }}
      .ticket-strip dd {{ font-size: .68rem; }}
      .atmosphere {{ margin-top: 34px; }}
      .atmosphere-heading {{ display: block; }}
      .atmosphere-heading p {{ margin-top: 8px; }}
      .media-grid {{ grid-template-columns: 1fr 1fr; }}
      .media-card figcaption {{ min-height: 39px; }}
      .activity {{ grid-template-columns: 1fr; gap: 15px; margin-top: 29px; padding: 18px; }}
      footer {{ display: block; margin-top: 34px; }}
      footer span {{ display: block; }}
      footer span:last-child {{ margin-top: 8px; text-align: left; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      *, *::before, *::after {{ scroll-behavior: auto !important; transition-duration: .01ms !important; }}
    }}
  </style>
</head>
<body>
  <div class="page-shell">
    <header class="masthead">
      <div class="brand"><span class="brand-mark">DF</span><span class="brand-name">Matchday Germany</span></div>
      <div class="masthead-note">FUTISMATKA <b>· 26/27</b></div>
    </header>

    <main>
      <section class="hero" aria-labelledby="page-title">
        <div>
          <div class="eyebrow">Saksan jalkapallo · kevät 2027</div>
          <h1 id="page-title">Bundetour<span>2027 kevät</span></h1>
          <p class="hero-copy">
            Ottelut, pelipaikat ja suorat linkit virallisiin lähteisiin
            yhdessä paikassa.
          </p>
        </div>
        <aside class="hero-aside" aria-label="Seurannan päivämäärät">
          <span class="date-kicker">Seurantaikkuna</span>
          <div class="date-large">{match_date.day:02d}</div>
          <div class="date-month">{esc(month_label)}</div>
          <div class="hero-meta">
            Ottelut on ajoitettu lauantaille.<br>
            <strong>Kaikki ajat: {esc(timezone_name)}</strong><br>
            Viimeisin tarkistus: {esc(checked_label)}
          </div>
        </aside>
      </section>

      <section class="stats" aria-label="Seurannan yhteenveto">
        <div class="stat"><span class="stat-number">{len(matches):02d}</span><span class="stat-label">Ottelua seurannassa</span></div>
        <div class="stat"><span class="stat-number">{len(leagues):02d}</span><span class="stat-label">Sarjatasoa</span></div>
        <div class="stat"><span class="stat-number">24<span style="font-size:.8em">/04</span></span><span class="stat-label">Ottelupäivä · 2027</span></div>
      </section>

      <section class="atmosphere" aria-labelledby="atmosphere-heading">
        <div class="atmosphere-heading">
          <div>
            <div class="eyebrow">Katsomossa</div>
            <h2 id="atmosphere-heading">Ottelupäivän tunnelmaa</h2>
          </div>
          <p>Seurueen omia stadionkuvia ja -videoita. Videot käynnistyvät vain, kun painat toistoa.</p>
        </div>
        <div class="media-grid">
          <figure class="media-card">
            <img src="media/dortmund-stadium.jpg" alt="Borussia Dortmundin stadion ja katsomo" width="1800" height="1350" loading="lazy">
            <figcaption>Dortmund · stadionpäivä</figcaption>
          </figure>
          <figure class="media-card">
            <img src="media/dusseldorf-stadium.jpg" alt="Fortuna Düsseldorfin stadion ja katsomo" width="1800" height="1350" loading="lazy">
            <figcaption>Düsseldorf · stadionpäivä</figcaption>
          </figure>
          <figure class="media-card">
            <video controls playsinline preload="none" poster="media/dortmund-stadium.jpg" aria-label="Stadiontunnelmaa, video 1">
              <source src="media/stadium-moment-1.mp4" type="video/mp4">
              Selain ei tue videon toistoa.
            </video>
            <figcaption>Stadiontunnelmaa · video 1</figcaption>
          </figure>
          <figure class="media-card">
            <video controls playsinline preload="none" poster="media/dusseldorf-stadium.jpg" aria-label="Stadiontunnelmaa, video 2">
              <source src="media/stadium-moment-2.mp4" type="video/mp4">
              Selain ei tue videon toistoa.
            </video>
            <figcaption>Stadiontunnelmaa · video 2</figcaption>
          </figure>
          <figure class="media-card">
            <video controls playsinline preload="none" poster="media/dortmund-stadium.jpg" aria-label="Stadiontunnelmaa, video 3">
              <source src="media/stadium-moment-3.mp4" type="video/mp4">
              Selain ei tue videon toistoa.
            </video>
            <figcaption>Stadiontunnelmaa · video 3</figcaption>
          </figure>
        </div>
      </section>

      <section aria-labelledby="fixtures-heading">
        <div class="section-heading">
          <div>
            <div class="eyebrow">Otteluohjelma / {esc(target_window)}</div>
            <h2 id="fixtures-heading">Viikonlopun ottelut</h2>
            <p>Sarjalinkit avaavat viralliset otteluohjelmat; ottelukohtaiset 2027-ajat odottavat vahvistusta. Kickoff-ajat näytetään Helsingin ajassa.</p>
          </div>
          <div class="league-chips" aria-label="Sarjat">{league_tags}</div>
        </div>
        <div class="filters" role="group" aria-label="Suodata otteluita">
          <label for="filter-league">Sarja
            <select id="filter-league">
              <option value="">Kaikki sarjat</option>
              {league_options}
            </select>
          </label>
          <label for="filter-team">Joukkue
            <select id="filter-team">
              <option value="">Kaikki joukkueet</option>
              {team_options}
            </select>
          </label>
          <label for="filter-date">Ottelupäivä
            <select id="filter-date">
              <option value="">Kaikki päivät</option>
              {date_options}
            </select>
          </label>
          <button type="button" id="reset-filters">Tyhjennä</button>
          <span class="filter-result" id="filter-result" aria-live="polite"></span>
        </div>
        <div class="fixture-grid">
          {''.join(cards)}
        </div>
        <p class="quiet" id="no-matches" hidden>Suodattimilla ei löytynyt otteluita.</p>
      </section>

      <aside class="activity" aria-labelledby="activity-heading">
        <div>
          <h2 id="activity-heading">Seurannan loki</h2>
          <div class="activity-intro">Virallisten lähdesivujen havaitut muutokset.</div>
        </div>
        <ul>{activity_items}</ul>
      </aside>

      <aside class="notice">
        <span class="notice-mark" aria-hidden="true">!</span>
        <p><strong>Tarkista aina lähde.</strong> Päivä ja aika ovat suunnitelman mukaisia, kunnes ottelukohtainen virallinen otteluohjelma vahvistaa ne.</p>
      </aside>
    </main>

    <footer>
      <span>Otteluohjelma on käyttäjän toimittama suunnitelma. Lippu- ja aikataulutiedot vahvistuvat vain virallisesta lähteestä.</span>
      <span>PÄIVITTÄINEN TARKISTUS · {esc(timezone_name)}</span>
    </footer>
  </div>
  <script>
    const filterControls = {{
      league: document.getElementById("filter-league"),
      team: document.getElementById("filter-team"),
      date: document.getElementById("filter-date")
    }};
    const fixtureCards = Array.from(document.querySelectorAll(".fixture-card"));
    const filterResult = document.getElementById("filter-result");
    const noMatches = document.getElementById("no-matches");

    function applyFilters() {{
      let visible = 0;
      fixtureCards.forEach((card) => {{
        const selectedTeam = filterControls.team.value.toLocaleLowerCase();
        const teamsMatch = !selectedTeam || [
          card.dataset.home,
          card.dataset.away
        ].some((team) => team.toLocaleLowerCase() === selectedTeam);
        const matches =
          (!filterControls.league.value ||
            card.dataset.league === filterControls.league.value) &&
          teamsMatch &&
          (!filterControls.date.value ||
            card.dataset.date === filterControls.date.value);
        card.hidden = !matches;
        if (matches) visible += 1;
      }});
      filterResult.textContent = `${{visible}} / ${{fixtureCards.length}} ottelua`;
      noMatches.hidden = visible !== 0;
    }}

    Object.values(filterControls).forEach((control) =>
      control.addEventListener("change", applyFilters)
    );
    document.getElementById("reset-filters").addEventListener("click", () => {{
      Object.values(filterControls).forEach((control) => {{ control.value = ""; }});
      applyFilters();
    }});
    applyFilters();
  </script>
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
