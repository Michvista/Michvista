"""Draw assets/languages.svg: how many of my repos use each language.

Public repos only by default. If LANGUAGES_TOKEN is set (a personal access
token with read access to repo metadata), private repos are counted too.
Only totals are drawn, never repo names. Forks are skipped.
"""
import json
import os
import re
import urllib.request
from collections import Counter
from html import escape

USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "Michvista")
PRIVATE_TOKEN = os.environ.get("LANGUAGES_TOKEN")
TOKEN = PRIVATE_TOKEN or os.environ.get("GITHUB_TOKEN")
OUT = "assets/languages.svg"
TOP = 10
# GitHub's own language colours.
COLOURS_URL = "https://raw.githubusercontent.com/github-linguist/linguist/main/lib/linguist/languages.yml"

BG, INK, MUTED, GRID = "#f4efe6", "#121110", "#6e6960", "#ddd5c7"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def get(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "languages-chart"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = urllib.request.Request(f"https://api.github.com{path}", headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch():
    base = "/user/repos?affiliation=owner" if PRIVATE_TOKEN else f"/users/{USER}/repos?type=owner"
    repos, page = [], 1
    while batch := get(f"{base}&per_page=100&page={page}"):
        repos += batch
        page += 1
    repos = [r for r in repos if not r["fork"]]
    counts, size = Counter(), Counter()
    for repo in repos:
        languages = get(f"/repos/{repo['full_name']}/languages")
        counts.update(languages.keys())
        size.update(languages)
    # Most repos first, ties broken by bytes of code.
    return len(repos), sorted(counts.items(), key=lambda kv: (kv[1], size[kv[0]]), reverse=True)


def fetch_colours():
    with urllib.request.urlopen(COLOURS_URL, timeout=30) as response:
        text = response.read().decode("utf-8")
    colours, name = {}, None
    for line in text.splitlines():
        if match := re.fullmatch(r'"?([^\s"#][^"]*?)"?:', line):
            name = match[1]
        elif match := re.fullmatch(r'  color: "(#[0-9A-Fa-f]{6})"', line):
            colours[name] = match[1]
    return colours


def render(total, ranked, colours):
    top, rest = ranked[:TOP], ranked[TOP:]
    # The axis ends on a fixed step, so bars visibly grow between steps
    # instead of the longest one always filling the width.
    step = next(s for s in (5, 10, 25, 50, 100, 250, 1000) if top[0][1] <= s * 5)
    ceiling = -(-top[0][1] // step) * step
    width, left, right, y0, row = 720, 150, 50, 84, 28
    plot = width - left - right
    bottom = y0 + row * len(top)
    height = bottom + (62 if rest else 40)

    label = f"Languages across {total} repos: " + ", ".join(f"{n} in {c}" for n, c in ranked)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}" font-family="{FONT}">',
        f'<rect width="{width}" height="{height}" rx="6" fill="{BG}"/>',
        f'<text x="24" y="36" font-size="18" font-weight="600" fill="{INK}">languages across my repos</text>',
        f'<text x="24" y="58" font-size="13" fill="{MUTED}">{total} repos, {len(ranked)} languages. '
        "each bar is the number of repos using it.</text>",
    ]
    for tick in range(0, ceiling + 1, step):
        x = left + plot * tick / ceiling
        svg.append(f'<line x1="{x:.1f}" y1="{y0 - 6}" x2="{x:.1f}" y2="{bottom}" stroke="{GRID}"/>')
        svg.append(f'<text x="{x:.1f}" y="{bottom + 17}" font-size="11" text-anchor="middle" fill="{MUTED}">{tick}</text>')
    for i, (name, count) in enumerate(top):
        y, w = y0 + i * row, plot * count / ceiling
        r = min(4, w)
        svg.append(f'<text x="{left - 12}" y="{y + 13}" font-size="13" text-anchor="end" fill="{INK}">{escape(name)}</text>')
        svg.append(f'<path d="M{left} {y}h{w - r:.1f}a{r:.1f} {r:.1f} 0 0 1 {r:.1f} {r:.1f}v{16 - 2 * r:.1f}'
                   f'a{r:.1f} {r:.1f} 0 0 1 -{r:.1f} {r:.1f}h-{w - r:.1f}z" fill="{colours.get(name, MUTED)}"/>')
        svg.append(f'<text x="{left + w + 8:.1f}" y="{y + 13}" font-size="13" fill="{INK}" '
                   f'stroke="{BG}" stroke-width="4" paint-order="stroke">{count}</text>')
    if rest:
        names, more = [n for n, _ in rest], 0
        while len(", ".join(names)) > 85:
            names.pop()
            more += 1
        text = "also: " + ", ".join(names) + (f" +{more} more" if more else "")
        svg.append(f'<text x="24" y="{height - 16}" font-size="12" fill="{MUTED}">{escape(text)}</text>')
    return "\n".join(svg + ["</svg>", ""])


if __name__ == "__main__":
    total, ranked = fetch()
    if not ranked:
        raise SystemExit("No languages found, keeping the old chart.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    chart = render(total, ranked, fetch_colours())
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(chart)
    print(total, ranked)
