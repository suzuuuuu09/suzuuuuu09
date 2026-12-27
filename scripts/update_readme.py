#!/usr/bin/env python3
"""Update Latest Blog Posts section of README.md from RSS using Python 3 stdlib only."""

from __future__ import annotations

import argparse
import datetime
import email.utils
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

RSS_URL = "https://suzuuuuu09.com/rss.xml"
USER_AGENT = "suzuuuuu09-profile-readme-updater"
HTTP_TIMEOUT = 15
JST = datetime.timezone(datetime.timedelta(hours=9))

BLOG_START = "<!-- BLOG-POST-LIST:START -->"
BLOG_END = "<!-- BLOG-POST-LIST:END -->"


def fetch_rss(url: str = RSS_URL) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/xml, text/xml",
        },
    )
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        return resp.read().decode("utf-8")


def _parse_pub_date(raw: str) -> tuple[datetime.datetime, str]:
    if not raw:
        return datetime.datetime.min.replace(tzinfo=JST), ""
    try:
        dt = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return datetime.datetime.min.replace(tzinfo=JST), ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    dt_jst = dt.astimezone(JST)
    return dt_jst, dt_jst.strftime("%Y-%m-%d")


def parse_blog_posts(xml_text: str, limit: int = 5) -> list[dict]:
    root = ET.fromstring(xml_text)
    posts: list[tuple[datetime.datetime, dict]] = []
    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date_raw = (item.findtext("pubDate") or "").strip()

        if not title or not link:
            continue
        if not urllib.parse.urlparse(link).path.startswith("/blog/"):
            continue

        dt_jst, date_str = _parse_pub_date(pub_date_raw)
        posts.append((dt_jst, {"title": title, "link": link, "date": date_str}))

    posts.sort(key=lambda pair: pair[0], reverse=True)
    return [post for _, post in posts[:limit]]


def escape_md_title(title: str) -> str:
    collapsed = " ".join(title.split())
    return collapsed.replace("[", r"\[").replace("]", r"\]")


def format_blog_posts(posts: list[dict]) -> str:
    lines: list[str] = []
    for post in posts:
        title = escape_md_title(post["title"])
        link = post["link"]
        date = post.get("date", "")
        if date:
            lines.append(f"- `{date}` [{title}]({link})")
        else:
            lines.append(f"- [{title}]({link})")
    return "\n".join(lines)


def replace_section(
    content: str, start_marker: str, end_marker: str, replacement: str
) -> str:
    if content.count(start_marker) != 1:
        raise ValueError(f"Expected exactly 1 start marker: {start_marker}")
    if content.count(end_marker) != 1:
        raise ValueError(f"Expected exactly 1 end marker: {end_marker}")

    start_idx = content.index(start_marker)
    end_idx = content.index(end_marker)
    if start_idx >= end_idx:
        raise ValueError(
            f"Start marker appears after end marker: {start_marker} / {end_marker}"
        )

    before = content[: start_idx + len(start_marker)]
    after = content[end_idx:]
    return f"{before}\n{replacement}\n{after}"


def build_parser() -> argparse.ArgumentParser:
    default_readme = Path(__file__).resolve().parent.parent / "README.md"
    parser = argparse.ArgumentParser(
        description="Update Latest Blog Posts section in README.md from RSS."
    )
    parser.add_argument(
        "--readme",
        type=Path,
        default=default_readme,
        help=f"Path to README.md (default: {default_readme})",
    )
    parser.add_argument(
        "--blog-limit",
        type=int,
        default=5,
        help="Maximum number of blog posts to display (default: 5)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and render updates without writing README.md",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    original = args.readme.read_text(encoding="utf-8")

    try:
        rss_xml = fetch_rss()
        posts = parse_blog_posts(rss_xml, limit=args.blog_limit)
        if not posts:
            print(
                "No /blog/ posts found in RSS feed; keeping existing blog section.",
                file=sys.stderr,
            )
            return 1
        blog_block = format_blog_posts(posts)
        updated = replace_section(original, BLOG_START, BLOG_END, blog_block)
    except Exception as exc:
        print(f"Failed to update blog section: {exc}", file=sys.stderr)
        return 1

    if updated == original:
        print("No changes.")
    elif args.dry_run:
        print("Dry run: would update README.md.")
    else:
        args.readme.write_text(updated, encoding="utf-8")
        print("Updated README.md.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
