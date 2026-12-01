"""Live values for placeholders: GitHub numbers and uptime."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"


def github_token() -> str | None:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token
    if shutil.which("gh"):
        try:
            out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=5)
            return out.stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            return None
    return None


def gh_get(path: str, token: str | None):
    req = urllib.request.Request(
        f"{API}{path}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "portfetch"},
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def github_profile(user: str) -> dict:
    return gh_get(f"/users/{user}", github_token())


def github_stats(user: str) -> dict[str, str]:
    """Fetch public numbers for `user`. Missing values are left out, not faked."""
    token = github_token()
    stats: dict[str, str] = {}
    try:
        profile = gh_get(f"/users/{user}", token)
        stats["followers"] = f"{profile.get('followers', 0):,}"
        stats["following"] = f"{profile.get('following', 0):,}"
        stats["gists"] = f"{profile.get('public_gists', 0):,}"
        if profile.get("created_at"):
            stats["joined"] = profile["created_at"][:4]

        repos, page = [], 1
        while True:
            batch = gh_get(f"/users/{user}/repos?per_page=100&type=owner&page={page}", token)
            repos += batch
            if len(batch) < 100:
                break
            page += 1
        own = [r for r in repos if not r.get("fork")]
        stats["repos"] = f"{len(own):,}"
        stats["stars"] = f"{sum(r.get('stargazers_count', 0) for r in own):,}"
        stats["forks"] = f"{sum(r.get('forks_count', 0) for r in own):,}"

        langs: dict[str, int] = {}
        for r in own:
            if r.get("language"):
                langs[r["language"]] = langs.get(r["language"], 0) + 1
        ranked = sorted(langs, key=langs.get, reverse=True)
        stats["top_language"] = ranked[0] if ranked else ""
        stats["top_languages"] = ", ".join(ranked[:3])

        commits = gh_get(f"/search/commits?q=author:{user}&per_page=1", token)
        stats["commits"] = f"{commits.get('total_count', 0):,}"
        prs = gh_get(f"/search/issues?q=author:{user}+type:pr&per_page=1", token)
        stats["prs"] = f"{prs.get('total_count', 0):,}"
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"warning: some GitHub stats unavailable ({exc})", file=sys.stderr)
    return stats


def offline_stats() -> dict[str, str]:
    """Stand-in numbers so layouts can be previewed without network access."""
    return {
        "followers": "128", "following": "64", "gists": "4", "joined": "2020",
        "repos": "42", "stars": "1,337", "forks": "99", "commits": "2,048", "prs": "256",
        "top_language": "Python", "top_languages": "Python, R, TypeScript",
    }


def uptime(since, today: dt.date | None = None) -> str:
    start = since if isinstance(since, dt.date) else dt.date.fromisoformat(str(since))
    today = today or dt.date.today()
    years = today.year - start.year
    months = today.month - start.month
    days = today.day - start.day
    if days < 0:
        months -= 1
        days += (today.replace(day=1) - dt.timedelta(days=1)).day
    if months < 0:
        years -= 1
        months += 12
    parts = []
    for n, unit in ((years, "year"), (months, "month"), (days, "day")):
        if n or (unit == "day" and not parts):
            parts.append(f"{n} {unit}{'' if n == 1 else 's'}")
    return ", ".join(parts)


def fill(text: str, values: dict[str, str]) -> str:
    """Replace {name} with values[name]; unknown placeholders stay as written."""
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), text)
