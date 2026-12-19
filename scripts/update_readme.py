"""Refresh the "Latest pushes" table in README.md. Standard library only."""
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

USER = "Jayz-yuors"
COUNT = 5
IST = timezone(timedelta(hours=5, minutes=30))
README = Path(__file__).resolve().parent.parent / "README.md"
BLOCK = re.compile(r"(<!-- LATEST:START -->\n).*?(<!-- LATEST:END -->)", re.S)


def fetch_repos():
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    url = f"https://api.github.com/users/{USER}/repos?sort=pushed&per_page=30"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return json.load(response)


def build_table(repos):
    own = [r for r in repos if not r["fork"] and not r["archived"] and r["name"] != USER]
    own.sort(key=lambda r: r["pushed_at"], reverse=True)
    if not own:
        raise SystemExit("No repositories returned; README left unchanged.")
    rows = ["| Repository | Language | Last push |", "|---|---|---|"]
    for repo in own[:COUNT]:
        pushed = datetime.fromisoformat(repo["pushed_at"].replace("Z", "+00:00")).astimezone(IST)
        date = f"{pushed.day} {pushed:%b %Y}"
        rows.append(f"| [{repo['name']}]({repo['html_url']}) | {repo['language'] or '-'} | {date} |")
    return "\n".join(rows) + "\n"


def update(text, table):
    new, found = BLOCK.subn(lambda m: m.group(1) + table + m.group(2), text)
    if found != 1:
        raise SystemExit("LATEST markers missing or duplicated in README.md.")
    return new


if __name__ == "__main__":
    README.write_text(update(README.read_text(encoding="utf-8"), build_table(fetch_repos())), encoding="utf-8")
