import unittest
from datetime import datetime, timezone

from scripts.check_matches import extract_signals, now_local_str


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


if __name__ == "__main__":
    unittest.main()
