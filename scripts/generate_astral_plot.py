#!/usr/bin/env python3
"""Generate the live ASTRAL PLOT dashboard from real GitHub data.

The output is a self-contained SVG: no scripts, external URLs, or remote fonts.
GitHub Actions runs this once a day and commits the regenerated image.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape


JST = timezone(timedelta(hours=9))

INK = "#211540"
CREAM = "#fff9ed"
PAPER = "#fffef9"
LILAC = "#e8dcff"
PINK = "#ff4d93"
VIOLET = "#7755ff"
CYAN = "#2fd1d0"
ORANGE = "#ff9a47"
YELLOW = "#ffe263"
MINT = "#82edc7"

QUERY = r"""
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    login
    name
    createdAt
    followers { totalCount }
    following { totalCount }
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
            weekday
          }
        }
      }
      totalCommitContributions
      totalIssueContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      restrictedContributionsCount
    }
    repositories(
      privacy: PUBLIC
      ownerAffiliations: OWNER
      first: 100
      orderBy: {field: STARGAZERS, direction: DESC}
    ) {
      totalCount
      nodes {
        name
        stargazerCount
        forkCount
        isFork
        primaryLanguage { name }
      }
    }
  }
}
"""


def read_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token
    try:
        result = subprocess.run(
            ["gh", "auth", "token"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(
            "Set GITHUB_TOKEN or sign in with the GitHub CLI before running."
        ) from exc
    return result.stdout.strip()


def fetch_metrics(login: str, today: date, token: str) -> dict[str, Any]:
    start = today - timedelta(days=364)
    variables = {
        "login": login,
        "from": f"{start.isoformat()}T00:00:00Z",
        "to": f"{today.isoformat()}T23:59:59Z",
    }
    env = os.environ.copy()
    env["GH_TOKEN"] = token
    result = None
    for attempt in range(4):
        result = subprocess.run(
            ["gh", "api", "graphql", "--input", "-"],
            input=json.dumps({"query": QUERY, "variables": variables}),
            capture_output=True,
            text=True,
            env=env,
            timeout=45,
        )
        if result.returncode == 0:
            break
        if attempt < 3:
            time.sleep(1.5 * (attempt + 1))
    if result is None or result.returncode:
        detail = result.stderr[:700] if result is not None else "no response"
        raise RuntimeError(f"GitHub GraphQL failed: {detail}")
    payload = json.loads(result.stdout)
    if payload.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {payload['errors']}")
    user = (payload.get("data") or {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user not found: {login}")
    return user


def derive_stats(user: dict[str, Any], today: date) -> dict[str, Any]:
    collection = user["contributionsCollection"]
    calendar = collection["contributionCalendar"]
    weeks = calendar["weeks"]
    days: list[dict[str, Any]] = []
    for week_index, week in enumerate(weeks):
        for item in week["contributionDays"]:
            counted = int(item["contributionCount"])
            if item["date"] > today.isoformat():
                continue
            days.append(
                {
                    "date": item["date"],
                    "count": counted,
                    "weekday": int(item["weekday"]),
                    "week": week_index,
                }
            )
    days.sort(key=lambda item: item["date"])
    if not days:
        raise RuntimeError("GitHub returned an empty contribution calendar")

    longest = 0
    running = 0
    for item in days:
        if item["count"] > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    current = 0
    for item in reversed(days):
        if item["date"] == today.isoformat() and item["count"] == 0:
            continue
        if item["count"] > 0:
            current += 1
        else:
            break

    repos = user["repositories"]["nodes"]
    owned_nonforks = [repo for repo in repos if not repo["isFork"]]
    stars = sum(int(repo["stargazerCount"]) for repo in owned_nonforks)
    forks = sum(int(repo["forkCount"]) for repo in owned_nonforks)
    created = datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
    return {
        "login": user["login"],
        "display_name": user["name"] or user["login"],
        "created_year": created.year,
        "followers": int(user["followers"]["totalCount"]),
        "following": int(user["following"]["totalCount"]),
        "public_repos": int(user["repositories"]["totalCount"]),
        "owned_nonfork_repos": len(owned_nonforks),
        "stars": stars,
        "forks": forks,
        "total_contributions": int(calendar["totalContributions"]),
        "active_days": sum(1 for item in days if item["count"] > 0),
        "peak_day": max(item["count"] for item in days),
        "longest_streak": longest,
        "current_streak": current,
        "commits": int(collection["totalCommitContributions"]),
        "pull_requests": int(collection["totalPullRequestContributions"]),
        "issues": int(collection["totalIssueContributions"]),
        "reviews": int(collection["totalPullRequestReviewContributions"]),
        "restricted": int(collection["restrictedContributionsCount"]),
        "days": days,
        "weeks": len(weeks),
        "range_start": days[0]["date"],
        "range_end": days[-1]["date"],
    }


def mono(x: float, y: float, text: str, size: int, fill: str, **attrs: Any) -> str:
    extra = " ".join(f'{key.replace("_", "-")}="{escape(str(value))}"' for key, value in attrs.items())
    return (
        f'<text x="{x}" y="{y}" font-family="\'SFMono-Regular\',Consolas,monospace" '
        f'font-size="{size}" font-weight="900" fill="{fill}" {extra}>{escape(text)}</text>'
    )


def sans(x: float, y: float, text: str, size: int, fill: str, **attrs: Any) -> str:
    extra = " ".join(f'{key.replace("_", "-")}="{escape(str(value))}"' for key, value in attrs.items())
    return (
        f'<text x="{x}" y="{y}" font-family="\'Hiragino Maru Gothic ProN\',\'Noto Sans CJK JP\',sans-serif" '
        f'font-size="{size}" font-weight="900" fill="{fill}" {extra}>{escape(text)}</text>'
    )


def metric_card(
    x: int,
    y: int,
    width: int,
    height: int,
    label: str,
    value: str,
    unit: str,
    fill: str,
    text_fill: str = INK,
    rotate: int = 0,
) -> str:
    transform = f' transform="rotate({rotate} {x + width / 2} {y + height / 2})"' if rotate else ""
    parts = [
        f'<g{transform}>',
        f'<rect x="{x + 5}" y="{y + 5}" width="{width}" height="{height}" rx="12" fill="{INK}"/>',
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="12" fill="{fill}" stroke="{INK}" stroke-width="3"/>',
        mono(x + 14, y + 23, label, 15, VIOLET if text_fill == INK else text_fill),
        mono(x + 14, y + height - 12, value, 32, text_fill),
        mono(x + width - 13, y + height - 14, unit, 13, text_fill, text_anchor="end"),
        "</g>",
    ]
    return "".join(parts)


def contribution_plane(stats: dict[str, Any]) -> str:
    """Return the isometric contribution field using one bar per real calendar day."""
    # A steeper diagonal (about 28°) gives the year a skyline-like sweep.
    origin_x, origin_y = 390.0, 345.0
    ux, uy = 17.0, 9.0
    vx, vy = -11.5, 4.5
    max_count = max(1, int(stats["peak_day"]))

    def point(week: float, weekday: float, z: float = 0.0) -> tuple[float, float]:
        return (
            origin_x + week * ux + weekday * vx,
            origin_y + week * uy + weekday * vy - z,
        )

    def polygon(points: list[tuple[float, float]], fill: str, stroke: str, width: float = 1.2, opacity: float = 1.0) -> str:
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        return (
            f'<polygon points="{coords}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{width}" stroke-linejoin="round" opacity="{opacity}"/>'
        )

    palette = {
        "low": (YELLOW, "#f1b82f", "#ffd34d"),
        "mid": (MINT, "#16a9b6", "#55d9d2"),
        "high": ("#b9a4ff", VIOLET, "#967cff"),
        "top": ("#ff9ac1", "#d6337b", PINK),
    }

    def colors(count: int) -> tuple[str, str, str]:
        if count >= 11:
            return palette["top"]
        if count >= 6:
            return palette["high"]
        if count >= 3:
            return palette["mid"]
        return palette["low"]

    parts = ['<g id="contribution-garden">']
    # The full year is always drawn, including empty days. Empty tiles are the
    # honest space where future work can appear.
    for week in range(int(stats["weeks"])):
        for weekday in range(7):
            p = point(week, weekday)
            q = point(week + 1, weekday)
            r = point(week + 1, weekday + 1)
            s = point(week, weekday + 1)
            parts.append(polygon([p, q, r, s], PAPER, "#d8c8f2", 1.0))

    # Painter's order: back to front. Only real non-zero days become towers.
    for item in sorted(stats["days"], key=lambda row: (row["week"], row["weekday"])):
        count = int(item["count"])
        if count <= 0:
            continue
        week, weekday = int(item["week"]), int(item["weekday"])
        height = 10.0 + 92.0 * math.sqrt(count / max_count)
        top_color, left_color, right_color = colors(count)
        p0 = point(week, weekday)
        p1 = point(week + 1, weekday)
        p2 = point(week + 1, weekday + 1)
        p3 = point(week, weekday + 1)
        t0 = point(week, weekday, height)
        t1 = point(week + 1, weekday, height)
        t2 = point(week + 1, weekday + 1, height)
        t3 = point(week, weekday + 1, height)
        # Translucent faces keep every tower readable when the year gets dense.
        # Back-to-front painter order plus alpha lets rear edges show through.
        parts.append(polygon([p1, p2, t2, t1], left_color, INK, 1.35, opacity=0.68))
        parts.append(polygon([p3, p2, t2, t3], right_color, INK, 1.35, opacity=0.76))
        parts.append(polygon([t0, t1, t2, t3], top_color, INK, 1.45, opacity=0.88))
        if count == max_count:
            # Mark the real peak day; this number also appears in the HUD.
            cx, cy = (t0[0] + t1[0] + t2[0] + t3[0]) / 4, (t0[1] + t1[1] + t2[1] + t3[1]) / 4
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.2" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
            )

    # Forest of decorative sparkles stays outside the data field.
    for x, y, size, fill in [(1090, 548, 12, YELLOW), (1148, 610, 8, CYAN), (1121, 708, 11, PINK), (153, 485, 8, VIOLET)]:
        parts.append(
            f'<path d="M{x} {y-size}l{size*0.32:.1f} {size*0.68:.1f} {size*0.68:.1f} {size*0.32:.1f}-{size*0.68:.1f} {size*0.32:.1f}-{size*0.32:.1f} {size*0.68:.1f}-{size*0.32:.1f}-{size*0.68:.1f}-{size*0.68:.1f}-{size*0.32:.1f} {size*0.68:.1f}-{size*0.32:.1f}z" fill="{fill}" stroke="{INK}" stroke-width="2"/>'
        )
    parts.append("</g>")
    return "".join(parts)


def build_svg(stats: dict[str, Any], avatar_bytes: bytes, updated_jst: datetime) -> str:
    stamp = updated_jst.strftime("%Y.%m.%d")
    avatar = base64.b64encode(avatar_bytes).decode("ascii")
    contributions = f'{stats["total_contributions"]:,}'
    active_days = f'{stats["active_days"]:02d}'
    streak = f'{stats["current_streak"]:02d}'
    peak = f'{stats["peak_day"]:,}'
    name = escape(stats["display_name"])
    login = escape(stats["login"])

    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'width="1280" height="850" viewBox="0 0 1280 850" role="img" '
        'aria-labelledby="title desc">',
        '<title id="title">ASTRAL PLOT — live GitHub growth instrument</title>',
        '<desc id="desc">Real GitHub statistics and a three-dimensional contribution calendar generated from '
        f'{stats["range_start"]} through {stats["range_end"]}.</desc>',
        "<defs>",
        '<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">'
        '<circle cx="3" cy="3" r="1.7" fill="#b9a4ff" opacity=".45"/></pattern>',
        '<clipPath id="avatarClip"><circle cx="970" cy="252" r="112"/></clipPath>',
        "</defs>",
        '<rect width="1280" height="850" fill="#faf5ff"/>',
        '<rect width="1280" height="850" fill="url(#dots)"/>',
        # Large flat colour shapes anchor the composition without cheap gradients.
        f'<circle cx="-22" cy="408" r="188" fill="{CYAN}" stroke="{INK}" stroke-width="4"/>',
        f'<circle cx="1248" cy="780" r="185" fill="{YELLOW}" stroke="{INK}" stroke-width="4"/>',
        f'<rect x="0" y="0" width="1280" height="48" fill="{INK}"/>',
        mono(30, 31, "✦ ASTRAL PLOT // LIVE GROWTH INSTRUMENT", 17, CREAM, letter_spacing="1.5"),
        mono(740, 31, "REAL DATA · DAILY AUTO-UPDATE", 15, YELLOW, text_anchor="middle", letter_spacing="1"),
        mono(1248, 31, f"UPDATED {stamp} JST", 15, CREAM, text_anchor="end", letter_spacing="1"),
        # The real contribution field sits behind every card and label.
        contribution_plane(stats),
        # Left editorial block.
        mono(54, 93, "STARGAZER MODE · CHAPTER 00", 19, VIOLET, letter_spacing="1.4"),
        f'<circle cx="67" cy="124" r="13" fill="{YELLOW}" stroke="{INK}" stroke-width="3"/>',
        f'<path d="M67 116l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z" fill="{INK}"/>',
        mono(89, 131, "PROFILE SIGNAL / 365 DAYS", 16, INK, letter_spacing="1"),
        sans(54, 212, "星野瑤光", 76, YELLOW, letter_spacing="-3"),
        sans(51, 208, "星野瑤光", 76, INK, letter_spacing="-3"),
        f'<ellipse cx="170" cy="267" rx="119" ry="8" fill="{YELLOW}" stroke="{INK}" stroke-width="2"/>',
        '<text x="51" y="272" font-family="\'Arial Rounded MT Bold\',\'Avenir Next\',sans-serif" '
        f'font-size="82" font-weight="1000" fill="{PINK}" letter-spacing="-4">Stallen</text>',
        f'<rect x="56" y="292" width="474" height="43" rx="10" fill="{CYAN}" stroke="{INK}" stroke-width="3"/>',
        mono(72, 321, f"@{login} / AESTHETIC AVATAR", 19, INK, letter_spacing=".5"),
        f'<rect x="56" y="397" width="325" height="9" rx="4.5" fill="{YELLOW}" opacity=".8"/>',
        sans(57, 390, "かわいくて、本気。", 38, INK),
        f'<rect x="56" y="421" width="421" height="48" rx="13" fill="{INK}"/>',
        f'<circle cx="79" cy="445" r="7" fill="{YELLOW}" stroke="{CREAM}" stroke-width="2"/>',
        mono(96, 452, "NO PUBLIC PROJECT YET · 構想中", 19, CREAM, letter_spacing=".5"),
        # Main character instrument.
        '<g id="character-hud">',
        f'<circle cx="970" cy="252" r="207" fill="{CREAM}" stroke="{INK}" stroke-width="4"/>',
        '<circle cx="970" cy="252" r="187" fill="url(#dots)"/>',
        '<g fill="none" stroke-linecap="round">',
        f'<circle cx="970" cy="252" r="178" stroke="{INK}" stroke-width="3"/>',
        f'<circle cx="970" cy="252" r="178" pathLength="100" stroke="{PINK}" stroke-width="19" stroke-dasharray="19 81" transform="rotate(-82 970 252)"/>',
        f'<circle cx="970" cy="252" r="178" pathLength="100" stroke="{CYAN}" stroke-width="19" stroke-dasharray="18 82" transform="rotate(-5 970 252)"/>',
        f'<circle cx="970" cy="252" r="178" pathLength="100" stroke="{ORANGE}" stroke-width="19" stroke-dasharray="19 81" transform="rotate(72 970 252)"/>',
        f'<circle cx="970" cy="252" r="178" pathLength="100" stroke="{VIOLET}" stroke-width="19" stroke-dasharray="19 81" transform="rotate(150 970 252)"/>',
        f'<circle cx="970" cy="252" r="158" stroke="{INK}" stroke-width="3" stroke-dasharray="4 9"/>',
        f'<circle cx="970" cy="252" r="145" fill="{LILAC}" stroke="{INK}" stroke-width="4"/>',
        f'<circle cx="970" cy="252" r="124" fill="{PAPER}" stroke="{INK}" stroke-width="5"/>',
        "</g>",
        f'<image href="data:image/jpeg;base64,{avatar}" x="852" y="134" width="236" height="236" '
        'preserveAspectRatio="xMidYMid slice" clip-path="url(#avatarClip)"/>',
        f'<circle cx="970" cy="252" r="114" fill="none" stroke="{INK}" stroke-width="5"/>',
        f'<circle cx="970" cy="73" r="13" fill="{YELLOW}" stroke="{INK}" stroke-width="4"/>',
        f'<circle cx="970" cy="73" r="4" fill="{INK}"/>',
        f'<rect x="901" y="421" width="138" height="31" rx="15.5" fill="{INK}"/>',
        mono(970, 442, "LIVE ● DATA", 15, CREAM, text_anchor="middle", letter_spacing="1"),
        "</g>",
        # Four real headline figures orbit the character.
        metric_card(669, 110, 225, 68, "CONTRIBUTIONS", contributions, "365d", YELLOW, rotate=-3),
        metric_card(1066, 111, 184, 68, "ACTIVE DAYS", active_days, "days", CYAN, rotate=3),
        metric_card(669, 370, 225, 68, "CURRENT STREAK", streak, "days", PINK, "#fffef9", 2),
        metric_card(1046, 370, 204, 68, "PEAK DAY", peak, "on one day", MINT, rotate=-2),
        # Activity breakdown, pinned over only the empty rear corner of the data field.
        f'<g id="activity-mix" transform="translate(48 548)">',
        f'<rect x="6" y="6" width="296" height="236" rx="22" fill="{INK}"/>',
        f'<rect width="296" height="236" rx="22" fill="{PAPER}" stroke="{INK}" stroke-width="3"/>',
        mono(19, 31, "ACTIVITY MIX / LAST 365 DAYS", 15, VIOLET, letter_spacing=".7"),
        mono(19, 72, "COMMITS", 13, VIOLET),
        mono(19, 108, f'{stats["commits"]}', 36, INK),
        mono(155, 72, "PULL REQUESTS", 13, VIOLET),
        mono(155, 108, f'{stats["pull_requests"]}', 36, PINK),
        mono(19, 143, "ISSUES", 13, VIOLET),
        mono(19, 177, f'{stats["issues"]}', 31, INK),
        mono(155, 143, "REVIEWS", 13, VIOLET),
        mono(155, 177, f'{stats["reviews"]}', 31, INK),
        f'<path d="M19 190H277" stroke="{INK}" stroke-width="2" stroke-dasharray="4 6"/>',
        mono(19, 211, f'REPOS {stats["public_repos"]:02d} · FOLLOWERS {stats["followers"]:02d}', 13, INK, letter_spacing=".2"),
        mono(19, 228, f'FOLLOWING {stats["following"]:02d} · STARS {stats["stars"]:02d}', 13, INK, letter_spacing=".2"),
        "</g>",
        # Chart heading and real tiers.
        f'<g id="plot-heading"><rect x="48" y="477" width="540" height="38" rx="19" fill="{INK}"/>',
        mono(70, 502, "PLOT 01 // 3D CONTRIBUTION GARDEN", 17, CREAM, letter_spacing="1"),
        mono(568, 501, "REAL DAYS ONLY", 13, YELLOW, text_anchor="end", letter_spacing=".6"),
        "</g>",
        f'<g id="legend"><rect x="888" y="478" width="342" height="38" rx="13" fill="{PAPER}" stroke="{INK}" stroke-width="2.5"/>',
        mono(905, 502, "1", 14, INK), f'<rect x="921" y="487" width="17" height="17" rx="4" fill="{YELLOW}" stroke="{INK}" stroke-width="2"/>',
        mono(953, 502, "3", 14, INK), f'<rect x="969" y="487" width="17" height="17" rx="4" fill="{MINT}" stroke="{INK}" stroke-width="2"/>',
        mono(1001, 502, "6", 14, INK), f'<rect x="1017" y="487" width="17" height="17" rx="4" fill="#b9a4ff" stroke="{INK}" stroke-width="2"/>',
        mono(1049, 502, "11+", 14, INK), f'<rect x="1085" y="487" width="17" height="17" rx="4" fill="{PINK}" stroke="{INK}" stroke-width="2"/>',
        mono(1214, 502, "1 tile = 1 day", 13, VIOLET, text_anchor="end"),
        "</g>",
        # Footer status strip sits above the far front edge, not over the data.
        f'<g id="footer-note"><rect x="365" y="807" width="767" height="30" rx="15" fill="{CREAM}" stroke="{INK}" stroke-width="2.5"/>',
        mono(382, 827, f"REAL BASELINE · {stats['active_days']} ACTIVE DAYS · LONGEST STREAK {stats['longest_streak']} · STARS {stats['stars']} · FORKS {stats['forks']}", 13, INK, letter_spacing=".25"),
        mono(1116, 827, "SYNCED DAILY", 12, VIOLET, text_anchor="end"),
        "</g>",
        "</svg>",
    ]
    return "\n".join(parts)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--login", default=os.environ.get("PROFILE_LOGIN", "VertinTimekeeper"))
    parser.add_argument("--output", default="assets/astral-plot-live.svg")
    parser.add_argument("--avatar", default="assets/astral-avatar.jpg")
    parser.add_argument("--as-of", help="Optional YYYY-MM-DD for deterministic previews")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    now_utc = datetime.now(timezone.utc)
    updated = now_utc.astimezone(JST)
    today = date.fromisoformat(args.as_of) if args.as_of else updated.date()
    avatar_path = Path(args.avatar)
    if not avatar_path.is_file():
        raise FileNotFoundError(f"Avatar not found: {avatar_path}")
    user = fetch_metrics(args.login, today, read_token())
    stats = derive_stats(user, today)
    svg = build_svg(stats, avatar_path.read_bytes(), updated)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")
    print(json.dumps({key: value for key, value in stats.items() if key != "days"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
