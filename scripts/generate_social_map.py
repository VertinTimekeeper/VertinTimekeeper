#!/usr/bin/env python3
"""Generate the static bright SOCIAL CONSTELLATION section for the profile."""

from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape


INK = "#211540"
CREAM = "#fff9ed"
PAPER = "#fffef9"
PINK = "#ff4d93"
VIOLET = "#7755ff"
CYAN = "#2fd1d0"
ORANGE = "#ff9a47"
YELLOW = "#ffe263"
MINT = "#82edc7"


def text(x, y, value, size, fill, family="mono", anchor="start", weight="900", extra=""):
    if family == "mono":
        fonts = "'SFMono-Regular',Consolas,monospace"
    else:
        fonts = "'Avenir Next','Arial Rounded MT Bold','Hiragino Maru Gothic ProN',sans-serif"
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{fonts}" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" {extra}>{escape(value)}</text>'
    )


def planet(cx, cy, radius, fill, title, handle, status, title_size, ring_fill=None):
    parts = ['<g>']
    # Back ring gives each door a tiny Saturn silhouette.
    if ring_fill:
        parts.append(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{radius + 40}" ry="{radius * .30:.1f}" '
            f'fill="none" stroke="{ring_fill}" stroke-width="8" opacity=".9" '
            f'transform="rotate(-12 {cx} {cy})"/>'
        )
    parts.append(f'<circle cx="{cx + 6}" cy="{cy + 6}" r="{radius}" fill="{INK}"/>')
    parts.append(
        f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{fill}" stroke="{INK}" stroke-width="4"/>'
    )
    parts.append(text(cx, cy + title_size * .28, title, title_size, INK, anchor="middle", weight="1000"))
    parts.append(
        f'<rect x="{cx - 105}" y="{cy + radius + 10}" width="210" height="30" rx="15" '
        f'fill="{INK}"/>'
    )
    parts.append(text(cx, cy + radius + 31, handle, 14, CREAM, anchor="middle"))
    parts.append(text(cx, cy + radius + 62, status, 13, VIOLET, anchor="middle", weight="900"))
    parts.append("</g>")
    return "".join(parts)


def build() -> str:
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="460" viewBox="0 0 1280 460" role="img" aria-labelledby="title desc">',
        '<title id="title">SOCIAL CONSTELLATION — four quiet doors around GitHub</title>',
        '<desc id="desc">X, Bluesky, Reddit and Steam orbit the GitHub profile. GitHub comments and Issues are the preferred channel. The other accounts are not actively operated yet.</desc>',
        "<defs>",
        '<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r="1.7" fill="#b9a4ff" opacity=".45"/></pattern>',
        "</defs>",
        f'<rect width="1280" height="460" fill="#faf5ff"/><rect width="1280" height="460" fill="url(#dots)"/>',
        f'<rect width="1280" height="44" fill="{INK}"/>',
        text(28, 29, "✦ SOCIAL CONSTELLATION // FOUR QUIET DOORS", 16, CREAM, extra='letter-spacing="1.2"'),
        text(1250, 29, "GITHUB COMMENTS / ISSUES = PREFERRED", 14, YELLOW, anchor="end", extra='letter-spacing=".8"'),
        # Flat colour clouds.
        f'<circle cx="17" cy="293" r="125" fill="{CYAN}" stroke="{INK}" stroke-width="4"/>',
        f'<circle cx="1260" cy="386" r="130" fill="{YELLOW}" stroke="{INK}" stroke-width="4"/>',
        # Orbital paths.
        f'<ellipse cx="640" cy="242" rx="520" ry="140" fill="none" stroke="{VIOLET}" stroke-width="4" stroke-dasharray="8 12"/>',
        f'<ellipse cx="640" cy="242" rx="354" ry="88" fill="none" stroke="{PINK}" stroke-width="4" stroke-dasharray="3 10" opacity=".7"/>',
        # Decorative stars on the orbits.
        f'<path d="M430 96l7 17 17 7-17 7-7 17-7-17-17-7 17-7z" fill="{YELLOW}" stroke="{INK}" stroke-width="3"/>',
        f'<path d="M864 114l6 14 14 6-14 6-6 14-6-14-14-6 14-6z" fill="{CYAN}" stroke="{INK}" stroke-width="3"/>',
        f'<path d="M364 354l6 15 15 6-15 6-6 15-6-15-15-6 15-6z" fill="{PINK}" stroke="{INK}" stroke-width="3"/>',
        f'<path d="M906 369l7 17 17 7-17 7-7 17-7-17-17-7 17-7z" fill="{YELLOW}" stroke="{INK}" stroke-width="3"/>',
        # GitHub hub.
        '<g id="github-hub">',
        f'<circle cx="646" cy="248" r="84" fill="{INK}"/>',
        f'<circle cx="640" cy="242" r="84" fill="{YELLOW}" stroke="{INK}" stroke-width="4"/>',
        text(640, 250, "GH", 55, INK, family="sans", anchor="middle", weight="1000"),
        f'<rect x="530" y="339" width="220" height="36" rx="18" fill="{INK}"/>',
        text(640, 363, "@VertinTimekeeper", 16, CREAM, anchor="middle"),
        f'<rect x="512" y="386" width="256" height="31" rx="15.5" fill="{PINK}"/>',
        text(640, 407, "COMMENTS / ISSUES", 14, CREAM, anchor="middle", extra='letter-spacing=".8"'),
        "</g>",
        # Four actual social doors.
        planet(155, 140, 57, CYAN, "X", "@stallenzxg", "QUIET DOOR", 38, PINK),
        planet(1125, 140, 61, "#c8b6ff", "Bsky", "@stallenzxg.bsky.social", "QUIET DOOR", 30, CYAN),
        planet(232, 327, 60, ORANGE, "Reddit", "@_Stallen_", "QUIET DOOR", 25, YELLOW),
        planet(1058, 327, 59, "#ff9eb8", "Steam", "FRIEND CODE 1344597477", "QUIET DOOR", 27, MINT),
        # Bottom hint: this image is the map; Markdown below holds the links.
        f'<rect x="347" y="421" width="586" height="27" rx="13.5" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>',
        text(640, 439, "THE MAP LIVES HERE · THE CLICKABLE LINKS FOLLOW IN MARKDOWN", 12, INK, anchor="middle", extra='letter-spacing=".4"'),
        "</svg>",
    ]
    return "\n".join(parts)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    output = root / "assets" / "social-constellation.svg"
    output.write_text(build(), encoding="utf-8")
    print(output)
