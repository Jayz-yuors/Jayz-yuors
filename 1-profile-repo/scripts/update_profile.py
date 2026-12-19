"""Refresh the live parts of the profile README.

Draws one isometric skyline per contribution year (the current year is
assets/contributions.svg), saves the numbers to assets/contributions.json, and
updates the year picker, "fresh commits" and merged upstream pull requests in
README.md. Standard library only.
"""
import json
import math
import os
import re
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USER = "Jayz-yuors"
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ASSETS = ROOT / "assets"
EXPLORER = "https://jayz-yuors.github.io/skyline.html"
IST = timezone(timedelta(hours=5, minutes=30))
GLYPHS = ROOT / "scripts" / "glyphs.json"
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
COLORS = ["#1d2529", "#9d85ff", "#6cc7f5", "#ff805f", "#c6f36a"]
HEIGHTS = [4, 26, 44, 64, 92]
AHEAD = -1  # days still to come, drawn as a dark floor
YEARS_QUERY = "query($login: String!) { user(login: $login) { contributionsCollection { contributionYears } } }"
CALENDAR = """contributionCalendar { totalContributions weeks { contributionDays {
  date contributionCount contributionLevel } } }"""


def call(path, body=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body else None
    request = urllib.request.Request(f"https://api.github.com{path}", data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def shade(color, factor):
    return "#" + "".join(f"{min(255, round(int(color[i:i + 2], 16) * factor)):02x}" for i in (1, 3, 5))


def project(week, day, height=0):
    """Map a calendar cell to the canvas with a shallow isometric tilt."""
    return 40 + week * 19.6 + day * 10, 300 - week * 3.3 + day * 12.5 - height


def path(points, fill):
    return '<path d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + f'Z" fill="{fill}"/>'


def tower(week, day, level):
    color, height, size = ("#12171a", 2, 0.84) if level == AHEAD else (COLORS[level], HEIGHTS[level], 0.84)
    a, b = (week, day), (week + size, day)
    c, d = (week + size, day + size), (week, day + size)
    front = path([project(*d), project(*c), project(*c, height), project(*d, height)], shade(color, 0.6))
    side = path([project(*a), project(*d), project(*d, height), project(*a, height)], shade(color, 0.4))
    top = path([project(*p, height) for p in (a, b, c, d)], color)
    if level <= 0:
        return front + side + top
    return f'<g class="t" style="animation-delay:-{6 - week * 0.11:.2f}s">{front}{side}{top}</g>'


def courier(cells):
    """Keyframes for a cube that hops across active days, oldest to newest."""
    if not cells:
        return "", ""
    stops = [project(w + 0.42, d + 0.42, HEIGHTS[level]) for w, d, level in cells]
    stops = stops[-40:]
    frames, count = [], max(1, len(stops) - 1)
    for i, (x, y) in enumerate(stops):
        at = i / count * 94
        frames.append(f"{at:.2f}%{{transform:translate({x:.1f}px,{y:.1f}px)}}")
        if i + 1 < len(stops):
            nx, ny = stops[i + 1]
            lift = 16 + min(60, math.hypot(nx - x, ny - y) * 0.3)
            frames.append(f"{at + 47 / count:.2f}%{{transform:translate({(x + nx) / 2:.1f}px,{min(y, ny) - lift:.1f}px)}}")
    x, y = stops[-1]
    frames.append(f"100%{{transform:translate({x:.1f}px,{y:.1f}px)}}")
    css = f".c{{animation:c {max(8, len(stops) * 0.55):.0f}s linear infinite}}@keyframes c{{{''.join(frames)}}}"
    cube = ('<path d="M-9 -9L0 -5V6L-9 2Z" fill="#b9bdb2"/><path d="M9 -9L0 -5V6L9 2Z" fill="#7f857c"/>'
            '<path d="M0 -13.5L9 -9L0 -5L-9 -9Z" fill="#f0f2e9"/>')
    return css, f'<g class="c" style="transform:translate({x:.1f}px,{y:.1f}px)">{cube}</g>'


def lettering(glyphs, text, x, y, size, fill):
    """Draw text as shapes, because README images cannot rely on fonts."""
    out, cursor = [], 0
    for char in text:
        shape, width = glyphs[char]
        if shape:
            out.append(f'<path d="{shape}" transform="translate({cursor:.0f})"/>')
        cursor += width
    return f'<g fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({size / 1000:g})">{"".join(out)}</g>'


def year_rail(glyphs, years, year):
    """A slider drawn under the skyline, with the handle on the year shown."""
    left, right, y = 640, 1130, 396
    shown = sorted(years)[-6:]
    gap = (right - left) / max(1, len(shown) - 1)
    out = [f'<path d="M{left} {y}H{right}" stroke="#39444a" stroke-width="6" stroke-linecap="round"/>']
    for i, item in enumerate(shown):
        x = right if len(shown) == 1 else left + i * gap
        active = item == year
        out.append(lettering(glyphs, str(item), x - 24, y - 24, 20, "#c6f36a" if active else "#a8b2ac"))
        if active:
            out.append(f'<path d="M{x - 15} {y - 11}h30v22h-30z" transform="translate(4 5)" fill="#45591f"/>'
                       f'<g class="h"><path d="M{x - 15} {y - 11}h30v22h-30z" fill="#c6f36a"/>'
                       f'<path d="M{x - 5} {y - 5}v10M{x} {y - 5}v10M{x + 5} {y - 5}v10" stroke="#090b0d" stroke-width="2"/></g>')
        else:
            out.append(f'<circle cx="{x}" cy="{y}" r="8" fill="#4b565b"/>')
    out.append(lettering(glyphs, "click to drag through the years", left - 400, y + 6, 18, "#a8b2ac"))
    return "".join(out)


def draw_skyline(year, entry, years, today):
    """entry holds the year's total and its active days as {date: [count, level]}."""
    first = date(year, 1, 1)
    offset = (first.weekday() + 1) % 7
    cells = []
    for number in range((date(year + 1, 1, 1) - first).days):
        day = first + timedelta(days=number)
        level = AHEAD if day > today else entry["days"].get(day.isoformat(), [0, 0])[1]
        cells.append(((number + offset) // 7, (number + offset) % 7, level))
    towers = "".join(tower(*cell) for cell in sorted(cells, key=lambda c: (-c[0], c[1])))
    active = [cell for cell in cells if cell[2] > 0]
    css, cube = courier(active)
    css += (".t{animation:t 6s ease-in-out infinite}@keyframes t{0%,16%,100%{transform:none}8%{transform:translateY(-12px)}}"
            ".h{animation:h 3s ease-in-out infinite}@keyframes h{50%{transform:translateY(-4px)}}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    glyphs = json.loads(GLYPHS.read_text())
    total, amount = entry["total"], f"{entry['total']:,}"
    number = "".join(lettering(glyphs["s"], amount, 44 + k * 0.9, 84 + k * 0.9, 60, "#5d7a2a" if k else "#f0f2e9")
                     for k in range(9, -1, -1))
    start = 70 + sum(glyphs["s"][c][1] for c in amount) * 0.06
    when = f"contributions in {year}" + (" so far" if year == today.year else "")
    text = (lettering(glyphs["m"], when, start, 58, 21, "#f0f2e9")
            + lettering(glyphs["m"], f"{len(active)} active days, one tower each", start, 86, 18, "#a8b2ac"))
    label = f"3D skyline of {total} GitHub contributions across {len(active)} active days in {year}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 440" width="1200" height="440" role="img" aria-label="{label}">'
            f'<title>{label}</title><style>{css}</style>'
            '<rect x=".75" y=".75" width="1198.5" height="438.5" rx="17.5" fill="#090b0d" stroke="#2a3236" stroke-width="1.5"/>'
            f"{towers}{cube}{number}{text}{year_rail(glyphs['m'], years, year)}</svg>\n")


def image_name(year, today):
    return "contributions.svg" if year == today.year else f"contributions-{year}.svg"


def year_picker(data, today):
    """One collapsible skyline per year, newest first. Opening one closes the others."""
    blocks = []
    for year in sorted(map(int, data["years"]), reverse=True):
        total = data["years"][str(year)]["total"]
        state = " open" if year == today.year else ""
        blocks.append(
            f'<details name="contribution-year"{state}>\n<summary><b>{year}</b> &nbsp;/&nbsp; {total:,} contributions</summary>\n<br/>\n'
            f'<a href="{EXPLORER}?year={year}"><img src="./assets/{image_name(year, today)}" width="100%" '
            f'alt="3D skyline of {total:,} GitHub contributions in {year}. Opens the draggable version." /></a>\n</details>\n')
    return "\n".join(blocks)


def render(data, today):
    """Write every skyline and the data file. Returns the README year picker."""
    years = [int(year) for year in data["years"]]
    for year in years:
        (ASSETS / image_name(year, today)).write_text(draw_skyline(year, data["years"][str(year)], years, today), encoding="utf-8")
    (ASSETS / "contributions.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    return year_picker(data, today)


def graphql(query):
    result = call("/graphql", {"query": query, "variables": {"login": USER}})
    if result.get("errors"):
        raise SystemExit(f"GitHub returned an error: {result['errors']}")
    return result["data"]["user"]


def fetch_contributions(today):
    years = set(graphql(YEARS_QUERY)["contributionsCollection"]["contributionYears"]) | {today.year}
    parts = " ".join(f'y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z") {{ {CALENDAR} }}'
                     for y in sorted(years))
    user = graphql(f"query($login: String!) {{ user(login: $login) {{ {parts} }} }}")
    data = {"years": {}}
    for year in sorted(years):
        calendar = user[f"y{year}"]["contributionCalendar"]
        days = {d["date"]: [d["contributionCount"], LEVELS[d["contributionLevel"]]]
                for week in calendar["weeks"] for d in week["contributionDays"]
                if d["contributionCount"] and d["date"].startswith(str(year))}
        data["years"][str(year)] = {"total": calendar["totalContributions"], "days": days}
    return data


def fresh_commits(repos):
    own = [r for r in repos if not r["fork"] and not r["archived"] and r["name"] != USER]
    own.sort(key=lambda r: r["pushed_at"], reverse=True)
    if not own:
        raise SystemExit("No repositories returned; nothing changed.")
    links = " &nbsp;/&nbsp; ".join(f'<a href="{r["html_url"]}">{r["name"]}</a>' for r in own[:5])
    return f"<b>Fresh commits:</b> {links}\n"


def merged_upstream(prs):
    """Merged pull requests in other people's repositories. Empty until there is one."""
    if not prs:
        return ""
    items = []
    for pr in prs:
        title = pr["title"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        items.append(f'<a href="{pr["html_url"]}">{title}</a> in {pr["repository_url"].split("/repos/")[1]}')
    return "<br/><br/><b>Merged upstream:</b><br/>" + "<br/>".join(items) + "\n"


def replace_block(text, name, content):
    pattern = re.compile(rf"(<!-- {name}:START -->\n).*?(<!-- {name}:END -->)", re.S)
    new, found = pattern.subn(lambda m: m.group(1) + content + m.group(2), text)
    if found != 1:
        raise SystemExit(f"{name} markers missing or duplicated in README.md.")
    return new


def main():
    today = datetime.now(IST).date()
    data = fetch_contributions(today)
    query = urllib.parse.quote(f"is:pr is:merged is:public author:{USER} -user:{USER}")
    repos = call(f"/users/{USER}/repos?sort=pushed&per_page=30")
    prs = call(f"/search/issues?q={query}&sort=updated&order=desc&per_page=8")["items"]
    text = README.read_text(encoding="utf-8")
    text = replace_block(text, "YEARS", year_picker(data, today))
    text = replace_block(text, "FRESH", fresh_commits(repos))
    text = replace_block(text, "UPSTREAM", merged_upstream(prs))
    README.write_text(text, encoding="utf-8")
    render(data, today)


if __name__ == "__main__":
    main()
