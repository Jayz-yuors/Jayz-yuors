"""Refresh the live parts of the profile README.

Draws assets/contributions.svg, an isometric skyline of the last year of
contributions, and updates the "fresh commits" line and merged upstream pull
requests in README.md. Standard library only.
"""
import json
import math
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

USER = "Jayz-yuors"
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
SKYLINE = ROOT / "assets" / "contributions.svg"
GLYPHS = ROOT / "scripts" / "glyphs.json"
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
COLORS = ["#1d2529", "#9d85ff", "#6cc7f5", "#ff805f", "#c6f36a"]
HEIGHTS = [4, 26, 44, 64, 92]
QUERY = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
  totalContributions weeks { contributionDays { contributionLevel weekday } } } } } }"""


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
    color, height, size = COLORS[level], HEIGHTS[level], 0.84
    a, b = (week, day), (week + size, day)
    c, d = (week + size, day + size), (week, day + size)
    front = path([project(*d), project(*c), project(*c, height), project(*d, height)], shade(color, 0.6))
    side = path([project(*a), project(*d), project(*d, height), project(*a, height)], shade(color, 0.4))
    top = path([project(*p, height) for p in (a, b, c, d)], color)
    if not level:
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


def draw_skyline(weeks, total):
    """weeks is a list of {weekday: level}."""
    towers = "".join(tower(w, d, week[d]) for w, week in reversed(list(enumerate(weeks))) for d in sorted(week))
    active = [(w, d, week[d]) for w, week in enumerate(weeks) for d in sorted(week) if week[d]]
    css, cube = courier(active)
    css += (".t{animation:t 6s ease-in-out infinite}@keyframes t{0%,16%,100%{transform:none}8%{transform:translateY(-12px)}}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    glyphs = json.loads(GLYPHS.read_text())
    amount = f"{total:,}"
    number = "".join(lettering(glyphs["s"], amount, 44 + k * 0.9, 84 + k * 0.9, 60, "#5d7a2a" if k else "#f0f2e9")
                     for k in range(9, -1, -1))
    offset = 70 + sum(glyphs["s"][c][1] for c in amount) * 0.06
    text = (lettering(glyphs["m"], "contributions in the last year", offset, 58, 21, "#f0f2e9")
            + lettering(glyphs["m"], f"{len(active)} active days, one tower each", offset, 86, 18, "#a8b2ac"))
    label = f"3D skyline of {total} GitHub contributions across {len(active)} active days in the last year"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 440" width="1200" height="440" role="img" aria-label="{label}">'
            f'<title>{label}</title><style>{css}</style>'
            '<rect x=".75" y=".75" width="1198.5" height="438.5" rx="17.5" fill="#090b0d" stroke="#2a3236" stroke-width="1.5"/>'
            f"{towers}{cube}{number}{text}</svg>\n")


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
    result = call("/graphql", {"query": QUERY, "variables": {"login": USER}})
    if result.get("errors"):
        raise SystemExit(f"GitHub returned an error: {result['errors']}")
    calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [{d["weekday"]: LEVELS[d["contributionLevel"]] for d in w["contributionDays"]} for w in calendar["weeks"]]
    query = urllib.parse.quote(f"is:pr is:merged is:public author:{USER} -user:{USER}")
    repos = call(f"/users/{USER}/repos?sort=pushed&per_page=30")
    prs = call(f"/search/issues?q={query}&sort=updated&order=desc&per_page=8")["items"]
    text = README.read_text(encoding="utf-8")
    text = replace_block(text, "FRESH", fresh_commits(repos))
    text = replace_block(text, "UPSTREAM", merged_upstream(prs))
    README.write_text(text, encoding="utf-8")
    SKYLINE.write_text(draw_skyline(weeks, calendar["totalContributions"]), encoding="utf-8")


if __name__ == "__main__":
    main()
