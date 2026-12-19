"""Refresh the latest pushes and merged upstream pull requests in README.md.

Standard library only.
"""
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

USER = "Jayz-yuors"
COUNT = 5
IST = timezone(timedelta(hours=5, minutes=30))
README = Path(__file__).resolve().parent.parent / "README.md"


def api(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    url = f"https://api.github.com{path}"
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


def build_upstream(prs):
    """Merged pull requests in other people's repositories. Empty until there is one."""
    if not prs:
        return ""
    rows = ["**Merged upstream**", "", "| Pull request | Project | Merged |", "|---|---|---|"]
    for pr in prs:
        project = pr["repository_url"].split("/repos/")[1]
        title = pr["title"].replace("|", "\\|").replace("[", "\\[").replace("]", "\\]").replace("<", "&lt;")
        merged = datetime.fromisoformat(pr["closed_at"].replace("Z", "+00:00")).astimezone(IST)
        rows.append(f"| [{title}]({pr['html_url']}) | {project} | {merged.day} {merged:%b %Y} |")
    return "\n" + "\n".join(rows) + "\n\n"


def replace_block(text, name, content):
    pattern = re.compile(rf"(<!-- {name}:START -->\n).*?(<!-- {name}:END -->)", re.S)
    new, found = pattern.subn(lambda m: m.group(1) + content + m.group(2), text)
    if found != 1:
        raise SystemExit(f"{name} markers missing or duplicated in README.md.")
    return new


def main():
    query = urllib.parse.quote(f"is:pr is:merged is:public author:{USER} -user:{USER}")
    repos = api(f"/users/{USER}/repos?sort=pushed&per_page=30")
    prs = api(f"/search/issues?q={query}&sort=updated&order=desc&per_page=10")["items"]
    text = README.read_text(encoding="utf-8")
    text = replace_block(text, "LATEST", build_table(repos))
    text = replace_block(text, "UPSTREAM", build_upstream(prs))
    README.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
