#!/usr/bin/env python3
"""Draw the yearly activity ring and language counts as assets/activity-{light,dark}.svg."""

from __future__ import annotations

import html
import json
import math
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

from update_readme import HTTP_TIMEOUT, USER_AGENT

API_URL = "https://api.suzuuuuu09.com/github"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
PROFILE_REPOSITORY = "suzuuuuu09"
LANGUAGE_LIMIT = 6
LEAP_YEAR = 2000
CENTER_X, CENTER_Y = 172, 160
INNER_RADIUS, LONGEST_SPOKE = 78, 54

OPENING_ANIMATION = """<style>
@media (prefers-reduced-motion: no-preference) {
.sweep { animation: sweep 1.4s ease-in-out backwards }
.today { animation: appear .4s ease-out 1.2s backwards }
.bar { animation: grow .9s ease-out .3s backwards; transform-box: fill-box }
}
@keyframes sweep { from { stroke-dashoffset: 1 } }
@keyframes appear { from { opacity: 0 } }
@keyframes grow { from { transform: scaleX(0) } }
</style>"""

THEMES = {
    "light": {
        "text": "#1f2328",
        "muted": "#59636e",
        "last_year": ["#dfe3e8", "#c4ccd4", "#a8b1bb", "#8c959f", "#6e7781"],
        "levels": ["#dfe3e8", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
    },
    "dark": {
        "text": "#f0f6fc",
        "muted": "#9198a1",
        "last_year": ["#2a313c", "#464e59", "#606a76", "#7d8793", "#a3acb7"],
        "levels": ["#2a313c", "#1b7f3b", "#2ea043", "#4cc663", "#8ef0a0"],
    },
}


def fetch(path: str) -> dict:
    request = urllib.request.Request(f"{API_URL}/{path}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
        return json.load(response)


def count_languages(repositories: list[dict]) -> list[tuple[str, int, str | None]]:
    counts: Counter[str] = Counter()
    colors = {}
    for repository in repositories:
        language = repository["primaryLanguage"]
        name = repository["name"]
        if language is None or name == PROFILE_REPOSITORY or name.endswith("-slidev"):
            continue
        counts[language["name"]] += 1
        colors[language["name"]] = language["color"]

    ranking = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [(name, count, colors[name]) for name, count in ranking[:LANGUAGE_LIMIT]]


def angle_of(month: int, day: int) -> float:
    day_of_year = date(LEAP_YEAR, month, day).timetuple().tm_yday
    return (day_of_year - 1) / 366 * math.tau - math.pi / 2


def point(angle: float, radius: float) -> tuple[float, float]:
    return CENTER_X + math.cos(angle) * radius, CENTER_Y + math.sin(angle) * radius


def draw_spoke(angle: float, end: float, color: str) -> str:
    x1, y1 = point(angle, INNER_RADIUS)
    x2, y2 = point(angle, end)
    return f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" stroke="{color}"/>'


def draw_label(angle: float, radius: float, text: str) -> str:
    x, y = point(angle, radius)
    return f'<text x="{x:.1f}" y="{y + 6:.1f}">{text}</text>'


def draw_ring(contributions: dict, theme: dict) -> str:
    days = [day for week in contributions["weeks"] for day in week["days"]][-365:]
    today = date.fromisoformat(days[-1]["date"])
    today_angle = angle_of(today.month, today.day)
    busiest = max(day["count"] for day in days) or 1

    spokes = []
    for day in days:
        when = date.fromisoformat(day["date"])
        palette = theme["levels"] if when.year == today.year else theme["last_year"]
        length = 3 + math.sqrt(day["count"] / busiest) * LONGEST_SPOKE
        spokes.append(draw_spoke(angle_of(when.month, when.day), INNER_RADIUS + length, palette[day["level"]]))

    months = "".join(draw_label(angle_of(month, 15), 62, str(month)) for month in range(1, 13))

    return f"""<mask id="year"><circle class="sweep" cx="{CENTER_X}" cy="{CENTER_Y}" r="106" fill="none" stroke="#fff" stroke-width="72" pathLength="1" stroke-dasharray="1" transform="rotate(-90.5 {CENTER_X} {CENTER_Y})"/></mask>
<g mask="url(#year)" stroke-width="2" stroke-linecap="round">{"".join(spokes)}</g>
<g text-anchor="middle">
<text x="{CENTER_X}" y="{CENTER_Y + 9}" font-size="26" font-weight="600">{contributions["total"]:,}</text>
<g class="today" stroke-width="2" stroke-linecap="round" font-size="17" font-weight="600">{draw_spoke(today_angle, 140, theme["text"])}{draw_label(today_angle, 151, "Today")}</g>
<g font-size="17" fill="{theme["muted"]}">{months}</g>
</g>"""


def draw_languages(languages: list[tuple[str, int, str | None]], theme: dict) -> str:
    rows = []
    for index, (name, count, color) in enumerate(languages):
        y = 59 + index * 38
        length = count / languages[0][1] * 195
        rows.append(
            f'<text x="380" y="{y + 13}">{html.escape(name)}</text>'
            f'<rect class="bar" x="555" y="{y}" width="{length:.1f}" height="12" rx="2" fill="{color or theme["muted"]}"/>'
            f'<text x="{563 + length:.1f}" y="{y + 13}" fill="{theme["muted"]}">{count}</text>'
        )

    return "\n".join(rows)


def draw(contributions: dict, languages: list[tuple[str, int, str | None]], theme: dict) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -6 800 328" role="img" font-family="-apple-system,'Segoe UI','Noto Sans JP',sans-serif" font-size="20" fill="{theme["text"]}">
{OPENING_ANIMATION}
{draw_ring(contributions, theme)}
{draw_languages(languages, theme)}
</svg>
"""


def main() -> None:
    contributions = fetch("contrib")
    languages = count_languages(fetch("repos")["repositories"])
    drawings = {name: draw(contributions, languages, theme) for name, theme in THEMES.items()}

    ASSETS.mkdir(exist_ok=True)
    for name, svg in drawings.items():
        (ASSETS / f"activity-{name}.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
