import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta

from draw_activity import THEMES, count_languages, draw

THEME = THEMES["dark"]


def contributions_until(end: date) -> dict:
    days = [
        {"date": (end - timedelta(days=ago)).isoformat(), "count": 1, "level": 1}
        for ago in range(365, -1, -1)
    ]
    return {"total": 366, "weeks": [{"days": days}]}


class DrawActivityTest(unittest.TestCase):
    def test_only_this_year_is_green(self):
        for end in (date(2027, 1, 1), date(2026, 8, 15), date(2028, 2, 29), date(2028, 12, 31)):
            with self.subTest(end=end):
                svg = draw(contributions_until(end), [("C#", 1, None)], THEME)

                ET.fromstring(svg)
                this_year = min(end.timetuple().tm_yday, 365)
                self.assertEqual(svg.count(f'stroke="{THEME["levels"][1]}"'), this_year)
                self.assertEqual(svg.count(f'stroke="{THEME["last_year"][1]}"'), 365 - this_year)

    def test_no_activity_and_no_languages_still_draws(self):
        contributions = contributions_until(date(2026, 8, 15))
        for day in contributions["weeks"][0]["days"]:
            day["count"] = 0

        ET.fromstring(draw(contributions, [], THEME))

    def test_languages_with_equal_counts_keep_their_order(self):
        nix = {"name": "nix-repo", "primaryLanguage": {"name": "Nix", "color": "#7e7eff"}}
        shell = {"name": "shell-repo", "primaryLanguage": {"name": "Shell", "color": "#89e051"}}

        self.assertEqual(count_languages([shell, nix]), count_languages([nix, shell]))

    def test_profile_slidev_themes_and_unknown_languages_are_not_counted(self):
        css = {"name": "CSS", "color": "#663399"}
        rust = {"name": "Rust", "color": "#dea584"}
        repositories = [
            {"name": "riso-slidev", "primaryLanguage": css},
            {"name": "suzuuuuu09", "primaryLanguage": {"name": "Python", "color": "#3572A5"}},
            {"name": "empty", "primaryLanguage": None},
            {"name": "prepo", "primaryLanguage": rust},
        ]

        self.assertEqual(count_languages(repositories), [("Rust", 1, "#dea584")])


if __name__ == "__main__":
    unittest.main()
