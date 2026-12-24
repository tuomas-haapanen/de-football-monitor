import os
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from scripts.check_matches import (
    compare_major_notices,
    extract_major_notices,
    extract_signals,
    now_local_str,
    send_email,
)
from scripts.build_site import main as build_site
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MonitorTests(unittest.TestCase):
    def test_extract_signals_finds_german_ticket_notice(self) -> None:
        text = (
            "Der Vorverkauf für das Heimspiel beginnt am 12. Januar. "
            "Weitere Informationen folgen."
        )

        self.assertIn("Vorverkauf", extract_signals(text)[0])

    def test_local_timestamp_uses_summer_time(self) -> None:
        instant = datetime(2027, 4, 24, 10, 0, tzinfo=timezone.utc)

        self.assertEqual(
            now_local_str(instant, "Europe/Helsinki"),
            "2027-04-24 13:00 EEST",
        )

    def test_extract_major_notice_includes_ticket_sale_date(self) -> None:
        text = (
            "Tickets für das Heimspiel. Der Vorverkauf beginnt am "
            "12. Januar 2027 um 10 Uhr."
        )

        notices = extract_major_notices(text)

        self.assertEqual(len(notices), 1)
        self.assertIn("12. Januar 2027", notices[0])

    def test_major_notice_comparison_ignores_initial_baseline(self) -> None:
        self.assertEqual(
            compare_major_notices(None, ["Vorverkauf ab 12. Januar"]),
            [],
        )

    def test_major_notice_comparison_reports_added_and_removed_text(self) -> None:
        changes = compare_major_notices(
            ["Vorverkauf ab 12. Januar"],
            ["Vorverkauf ab 19. Januar"],
        )

        self.assertEqual(len(changes), 2)
        self.assertTrue(any("New notice" in change for change in changes))
        self.assertTrue(
            any("Notice removed or changed" in change for change in changes)
        )

    @patch.dict(
        os.environ,
        {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "587",
            "SMTP_USER": "monitor@example.com",
            "SMTP_PASS": "test-app-password",
            "ALERT_EMAIL_TO": "recipient@example.com",
        },
        clear=True,
    )
    @patch("scripts.check_matches.smtplib.SMTP")
    def test_send_email_uses_configured_smtp(
        self, smtp_factory: Mock
    ) -> None:
        server = Mock()
        smtp_factory.return_value.__enter__.return_value = server

        send_email("Major update", "Check the official ticket source.")

        smtp_factory.assert_called_once_with(
            "smtp.example.com", 587, timeout=20
        )
        server.starttls.assert_called_once()
        server.send_message.assert_called_once()

    def test_generated_page_has_league_team_and_date_filters(self) -> None:
        build_site()
        page = (ROOT / "docs/index.html").read_text(encoding="utf-8")

        self.assertIn('id="filter-league"', page)
        self.assertIn('id="filter-team"', page)
        self.assertIn('id="filter-date"', page)
        self.assertEqual(page.count('class="fixture-card'), 10)
        self.assertEqual(page.count('class="source-links"'), 10)
        self.assertEqual(page.count('class="club-crest"'), 20)
        self.assertIn(">BVB</text>", page)
        self.assertIn(">F95</text>", page)
        self.assertEqual(page.count('class="ticket-strip"'), 10)
        self.assertEqual(page.count('class="league-mark"'), 10)
        self.assertIn("Ennakkomyynti", page)
        self.assertIn("Lippukiintiö", page)
        self.assertIn("Jälleenmyynti", page)
        self.assertIn("Sarjan otteluohjelma", page)
        self.assertIn("www.bundesliga.com/en/bundesliga/matchday", page)
        self.assertIn("www.bundesliga.com/en/2bundesliga/matchday", page)
        self.assertIn("www.dfb.de/3-liga/spieltag", page)
        self.assertIn('class="page-backdrop"', page)
        self.assertIn('id="page-background-video"', page)
        self.assertIn("backgroundVideoSources", page)
        self.assertEqual(page.count("<video "), 1)
        self.assertEqual(page.count('class="backdrop-photos"'), 1)
        self.assertNotIn('class="atmosphere"', page)
        self.assertIn("media/stadium-moment-1.mp4", page)
        self.assertIn("media/stadium-moment-2.mp4", page)
        self.assertIn("media/stadium-moment-3.mp4", page)
        self.assertIn("media/dortmund-stadium.jpg", page)
        self.assertNotIn("date-tracker", page)
        self.assertNotIn("source-details", page)


if __name__ == "__main__":
    unittest.main()
