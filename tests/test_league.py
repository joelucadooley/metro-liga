"""The league rules. Run with: python -m unittest discover tests"""

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import league
from cities.common import clear, closed, for_display_only, incident, minor, unknown


def spain(text):
    return datetime.fromisoformat(text).replace(tzinfo=league.SPAIN)


class Season:
    """Plays readings through one line, one every five minutes."""

    def __init__(self, start):
        self.table = league.new_league(["L1"])
        self.now = spain(start)

    def play(self, reading, times=1):
        for _ in range(times):
            league.update(self.table, {"L1": reading}, self.now)
            self.now += timedelta(minutes=5)
        return self

    def jump(self, to):
        self.now = spain(to)
        return self

    @property
    def line(self):
        return self.table["lines"]["L1"]

    @property
    def record(self):
        line = self.line
        return line["seasonPts"], line["wins"], line["draws"], line["losses"]


class ScoringADay(unittest.TestCase):
    def test_points_arrive_at_midnight_not_during_the_day(self):
        season = Season("2026-12-10T06:00").play(clear(), 200)
        self.assertEqual(season.record, (0, 0, 0, 0))
        season.jump("2026-12-11T00:02").play(clear())
        self.assertEqual(season.record, (3, 1, 0, 0))
        self.assertEqual(season.line["recentForm"], ["W"])

    def test_the_worst_thing_that_happened_decides_the_day(self):
        season = Season("2026-12-10T06:00").play(clear(), 50).play(minor("lift"), 3)
        season.play(incident("no trains"), 2).play(clear(), 100)
        season.jump("2026-12-11T00:02").play(clear())
        self.assertEqual(season.record, (0, 0, 0, 1))

    def test_a_station_problem_is_a_draw(self):
        season = Season("2026-12-10T06:00").play(clear(), 50).play(minor("lift"), 2)
        season.jump("2026-12-11T00:02").play(clear())
        self.assertEqual(season.record, (1, 0, 1, 0))

    def test_a_single_odd_reading_does_not_count(self):
        season = Season("2026-12-10T06:00")
        for _ in range(10):
            season.play(clear(), 5).play(incident("glitch"))
        season.jump("2026-12-11T00:02").play(clear())
        self.assertEqual(season.record, (3, 1, 0, 0))

    def test_an_incident_between_station_problems_still_counts_as_a_station_problem(self):
        season = Season("2026-12-10T06:00").play(clear(), 20)
        season.play(minor("lift")).play(incident("glitch")).play(clear(), 20)
        season.jump("2026-12-11T00:02").play(clear())
        self.assertEqual(season.record, (1, 0, 1, 0))

    def test_what_happens_before_six_is_ignored(self):
        season = Season("2026-12-10T01:00").play(incident("night works"), 40)
        season.jump("2026-12-10T06:00").play(clear(), 100)
        season.jump("2026-12-11T00:02").play(clear())
        self.assertEqual(season.record, (3, 1, 0, 0))

    def test_early_closing_at_christmas_is_nobodys_fault(self):
        season = Season("2026-12-24T06:00").play(clear(), 160)
        season.jump("2026-12-24T22:00").play(incident("No service"), 24)
        season.jump("2026-12-25T00:02").play(incident("No service"), 100)  # until 08:15
        self.assertEqual(season.record, (3, 1, 0, 0))
        season.jump("2026-12-25T10:00").play(clear(), 100)
        season.jump("2026-12-26T00:02").play(clear())
        self.assertEqual(season.record, (6, 2, 0, 0))

    def test_a_real_incident_at_christmas_still_counts(self):
        season = Season("2026-12-24T12:00").play(incident("No trains"), 3).play(clear(), 50)
        season.jump("2026-12-25T00:02").play(clear())
        self.assertEqual(season.record, (0, 0, 0, 1))

    def test_the_day_ends_at_midnight_in_spain_not_utc(self):
        season = Season("2026-07-10T06:00").play(clear(), 100)
        league.update(season.table, {"L1": clear()}, datetime.fromisoformat("2026-07-10T21:55:00+00:00"))
        self.assertEqual(season.record, (0, 0, 0, 0))  # 23:55 in Spain
        league.update(season.table, {"L1": clear()}, datetime.fromisoformat("2026-07-10T22:05:00+00:00"))
        self.assertEqual(season.record, (3, 1, 0, 0))  # 00:05 in Spain


class PagesThatCannotBeRead(unittest.TestCase):
    def test_no_free_win_when_nothing_could_be_read(self):
        season = Season("2026-12-10T06:00").play(unknown("site down"), 200)
        season.jump("2026-12-11T00:02").play(unknown("site down"))
        self.assertEqual(season.record, (0, 0, 0, 0))
        self.assertEqual(season.line["recentForm"], [])

    def test_a_handful_of_readings_is_not_a_clean_day(self):
        season = Season("2026-12-10T06:00").play(clear(), league.MIN_READINGS - 1)
        season.play(unknown("site down"), 150).jump("2026-12-11T00:02").play(clear())
        self.assertEqual(season.record, (0, 0, 0, 0))

    def test_a_short_outage_does_not_spoil_the_day(self):
        season = Season("2026-12-10T06:00").play(clear(), 60).play(unknown("site down"), 30)
        season.play(clear(), 60).jump("2026-12-11T00:02").play(clear())
        self.assertEqual(season.record, (3, 1, 0, 0))

    def test_the_last_status_stays_for_an_hour_then_turns_to_a_question_mark(self):
        season = Season("2026-12-10T10:00").play(minor("lift")).play(unknown("site down"), 12)
        self.assertEqual(season.line["severity"], "minor")
        season.play(unknown("site down"), 2)
        self.assertEqual(season.line["severity"], "unknown")
        self.assertEqual(season.line["description"], "site down")

    def test_closed_keeps_the_last_status(self):
        season = Season("2026-12-10T19:00").play(minor("lift")).play(closed(), 40)
        self.assertEqual(season.line["severity"], "minor")


    def test_display_only_readings_show_up_but_do_not_score(self):
        season = Season("2026-12-10T06:00").play(for_display_only(clear()), 200)
        self.assertEqual(season.line["severity"], "clear")
        season.jump("2026-12-11T00:02").play(clear())
        self.assertEqual(season.record, (0, 0, 0, 0))


class NewMonth(unittest.TestCase):
    def test_last_day_counts_then_everything_goes_to_zero(self):
        season = Season("2026-12-30T06:00").play(clear(), 100)
        season.jump("2026-12-31T06:00").play(minor("lift"), 100)
        self.assertEqual(season.record, (3, 1, 0, 0))
        season.jump("2027-01-01T00:02").play(minor("lift"))
        self.assertEqual(season.record, (0, 0, 0, 0))
        self.assertEqual(season.line["recentForm"], [])
        self.assertEqual(season.line["severity"], "minor")
        self.assertEqual(season.table["month"], "2027-01")
        self.assertEqual(season.table["lastMonth"], {"month": "2026-12", "lines": {
            "L1": {"seasonPts": 4, "wins": 1, "draws": 1, "losses": 0}}})

    def test_still_resets_if_nothing_ran_on_the_first(self):
        season = Season("2026-12-30T06:00").play(clear(), 100).jump("2027-01-03T09:00").play(clear())
        self.assertEqual(season.record, (0, 0, 0, 0))
        self.assertEqual(season.table["lastMonth"]["lines"]["L1"]["seasonPts"], 3)


class Files(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "status.json"

    def tearDown(self):
        self.folder.cleanup()

    def test_old_files_start_again_from_zero(self):
        self.path.write_text(json.dumps({"matchday": 22, "lines": {"L1": {"seasonPts": 66}}}))
        self.assertEqual(league.load(self.path, ["L1"])["lines"]["L1"]["seasonPts"], 0)

    def test_saved_tables_come_back_the_same(self):
        season = Season("2026-12-10T06:00").play(minor("ascensor averiado"), 100)
        season.jump("2026-12-11T00:02").play(clear())
        league.save(self.path, season.table)
        self.assertEqual(league.load(self.path, ["L1"]), season.table)

    def test_lines_can_join_and_leave(self):
        table = league.new_league(["L1", "L4"])
        table["lines"]["L1"]["seasonPts"] = 9
        league.save(self.path, table)
        lines = league.load(self.path, ["L1", "L9"])["lines"]
        self.assertEqual(list(lines), ["L1", "L9"])
        self.assertEqual((lines["L1"]["seasonPts"], lines["L9"]["seasonPts"]), (9, 0))

    def test_a_damaged_file_is_not_replaced_by_an_empty_table(self):
        self.path.write_text('{"format": 2, "lines": {<<<<<<< HEAD')
        with self.assertRaises(json.JSONDecodeError):
            league.load(self.path, ["L1"])


if __name__ == "__main__":
    unittest.main()
