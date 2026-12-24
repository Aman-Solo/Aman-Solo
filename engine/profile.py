"""Builds the profile page: header, project cards and GitHub activity graphs.

You never need to edit this file. Change profile.json (header, styles, tech stack
and projects), or pick the styles from the "Run workflow" button in the Actions tab.

Runs in GitHub Actions (see workflows/profile.yml) with the built-in token and
only the Python standard library. If GitHub's data can't be fetched, the header
and projects are still updated and the last good graphs stay in place.

The tech stack is drawn by stack.py, next to this file.

Local use:  python engine/profile.py --data data.json
"""
import datetime as dt
import hashlib
import json
import math
import os
import random
import re
import sys
import textwrap
import urllib.request
import zipfile
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stack  # noqa: E402

ElementTree.register_namespace("", "http://www.w3.org/2000/svg")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
WINDOW = 60  # days covered by the contribution activity section
UTC_OFFSET = 3
MONTH_NAMES = "January February March April May June July August September October November December".split()
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

THEMES = {
    "dark": dict(
        bg="#12131d", edge="#3a4170", right="#1d2036", bottom="#262b4a",
        ink="#ffffff", muted="#aab4d8", rule="#2b3054", hot="#3fe0c5", link="#8fb8ff",
        chip=("#1e2136", "#4a5285", "#d5dbf2"),
        empty=("#272c49", "#1b1f36", "#15182b"), line="#454d7a",
        ramp=[("#4c62b8", "#34468f", "#26346d"), ("#6a8fee", "#4866bd", "#354c92"),
              ("#8fb8ff", "#5f86d9", "#4463a8"), ("#d3e3ff", "#8fb0ee", "#6484c4")],
        bar=("#70a5fd", "#3d63b5", "#a9c8ff"), bar2=("#bf91f3", "#7550a8", "#dcc2ff"), bar3=("#38d9be", "#1c8573")),
    "light": dict(
        bg="#ffffff", edge="#11142d", right="#3557ff", bottom="#11142d",
        ink="#0b0e24", muted="#454c6b", rule="#c9cfe6", hot="#c4106f", link="#2446e8",
        chip=("#eef1ff", "#11142d", "#0b0e24"),
        empty=("#e9edfb", "#aab4da", "#8e99c6"), line="#7f8bbd",
        ramp=[("#a9b9ff", "#7f93f2", "#6577d8"), ("#6f88ff", "#4a63e6", "#364bbf"),
              ("#2f51f5", "#1c37c4", "#132896"), ("#141c6e", "#0c124d", "#070a30")],
        bar=("#2446e8", "#0f1f8a", "#7d95ff"), bar2=("#7a22e6", "#3c0c80", "#b98af5"), bar3=("#008f7a", "#00493e")),
}


# ---------------------------------------------------------------- data

def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"],
                 "Content-Type": "application/json", "User-Agent": "profile-activity", "Time-Zone": "Africa/Addis_Ababa"})
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise RuntimeError(json.dumps(body["errors"]))
    return body["data"]["user"]


def fetch(login):
    user = gql("""query($login:String!){user(login:$login){createdAt
        repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){nodes{primaryLanguage{name}}}}}""",
               login=login)
    days, now = {}, dt.datetime.now(dt.timezone.utc)
    for year in range(int(user["createdAt"][:4]), now.year + 1):
        end = min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
        cal = gql("""query($login:String!,$a:DateTime!,$b:DateTime!){user(login:$login){
            contributionsCollection(from:$a,to:$b){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}""",
                  login=login, a=f"{year}-01-01T00:00:00Z", b=end.strftime("%Y-%m-%dT%H:%M:%SZ"))
        for week in cal["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                days[day["date"]] = day["contributionCount"]
    langs = {}
    for repo in user["repositories"]["nodes"]:
        if repo["primaryLanguage"]:
            name = repo["primaryLanguage"]["name"]
            langs[name] = langs.get(name, 0) + 1
    data = {"days": days, "langs": langs, "today": now.date().isoformat()}
    try:
        data["details"] = fetch_details(login, int(user["createdAt"][:4]), now)
    except (OSError, RuntimeError, KeyError, TypeError, ValueError) as e:
        print(f"::warning title=Hover details::Showing counts only ({e}).")
    try:
        data["recent"] = fetch_recent(login, now)
    except (OSError, RuntimeError, KeyError, TypeError, ValueError) as e:
        print(f"::warning title=Contribution activity::Kept the old version ({e}).")
    return data


def local_day(stamp):
    """GitHub's times are UTC; show them as days in Addis Ababa."""
    return (dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")) + dt.timedelta(hours=UTC_OFFSET)).date().isoformat()


def fetch_details(login, first_year, now):
    """What each day was made of: commits per public project, and other public activity."""
    found = {}
    for year in range(first_year, now.year + 1):
        end = min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
        c = gql("""query($login:String!,$a:DateTime!,$b:DateTime!){user(login:$login){contributionsCollection(from:$a,to:$b){
            commitContributionsByRepository(maxRepositories:100){repository{name isPrivate} contributions(first:100){nodes{occurredAt commitCount}}}
            repositoryContributions(first:100){nodes{occurredAt repository{name isPrivate}}}
            pullRequestContributions(first:100){nodes{occurredAt pullRequest{title repository{name isPrivate}}}}
            pullRequestReviewContributions(first:100){nodes{occurredAt pullRequest{title repository{name isPrivate}}}}
            issueContributions(first:100){nodes{occurredAt issue{title repository{name isPrivate}}}}}}}""",
                login=login, a=f"{year}-01-01T00:00:00Z", b=end.strftime("%Y-%m-%dT%H:%M:%SZ"))["contributionsCollection"]
        for row in c["commitContributionsByRepository"]:
            if not row["repository"]["isPrivate"]:
                for node in row["contributions"]["nodes"]:
                    commits = found.setdefault(local_day(node["occurredAt"]), {}).setdefault("commits", {})
                    commits[row["repository"]["name"]] = commits.get(row["repository"]["name"], 0) + node["commitCount"]
        for kind, key, words in (("repositoryContributions", None, "Created {repo}"), ("pullRequestContributions", "pullRequest", "Opened a pull request in {repo}: {title}"),
                                 ("pullRequestReviewContributions", "pullRequest", "Reviewed a pull request in {repo}: {title}"), ("issueContributions", "issue", "Opened an issue in {repo}: {title}")):
            for node in c[kind]["nodes"]:
                item = (node or {}).get(key) if key else node
                if item and item.get("repository") and not item["repository"]["isPrivate"]:
                    found.setdefault(local_day(node["occurredAt"]), {}).setdefault("other", []).append(
                        words.format(repo=item["repository"]["name"], title=short(item.get("title") or "", 48)))
    return found


def fetch_recent(login, now):
    """What happened in the last WINDOW days. Private repositories are only ever counted, never named."""
    c = gql("""query($login:String!,$a:DateTime!,$b:DateTime!){user(login:$login){contributionsCollection(from:$a,to:$b){
        restrictedContributionsCount latestRestrictedContributionDate
        commitContributionsByRepository(maxRepositories:50){repository{name isPrivate url description primaryLanguage{name}} contributions(first:100){totalCount nodes{occurredAt commitCount}}}
        repositoryContributions(first:50){nodes{occurredAt repository{name isPrivate isFork primaryLanguage{name}}}}
        pullRequestContributions(first:50){nodes{occurredAt pullRequest{repository{name isPrivate}}}}}}}""",
            login=login, a=(now - dt.timedelta(days=WINDOW)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            b=now.strftime("%Y-%m-%dT%H:%M:%SZ"))["contributionsCollection"]
    private, commits, events, info = c["restrictedContributionsCount"], [], [], {}
    for row in c["commitContributionsByRepository"]:
        repo, n = row["repository"], row["contributions"]["totalCount"]
        if repo["isPrivate"]:
            private += n
        elif repo["name"].lower() != login.lower():  # skip this profile page itself
            commits.append([repo["name"], n])
            days = {}
            for node in row["contributions"].get("nodes") or []:
                day = local_day(node["occurredAt"])
                days[day] = days.get(day, 0) + node["commitCount"]
            info[repo["name"]] = {"language": (repo.get("primaryLanguage") or {}).get("name", ""), "about": repo.get("description") or "",
                                  "url": repo.get("url") or "", "days": days}
    for node in c["repositoryContributions"]["nodes"]:
        repo = node["repository"]
        if not (repo["isPrivate"] or repo["isFork"]):
            events.append([local_day(node["occurredAt"]), "Started", repo["name"], (repo["primaryLanguage"] or {}).get("name", "")])
    for node in c["pullRequestContributions"]["nodes"]:
        repo = node["pullRequest"]["repository"]
        if not repo["isPrivate"]:
            events.append([local_day(node["occurredAt"]), "Pull request to", repo["name"], ""])
    return {"commits": commits, "events": events, "private": private, "info": info,
            "private_last": (c["latestRestrictedContributionDate"] or "")[:10]}


def streaks(days, today):
    """Longest run and current run, each as (length, first day, last day)."""
    best = run = (0, None, None)
    active = sorted(d for d, n in days.items() if n > 0 and d <= today.isoformat())
    prev = None
    for d in map(dt.date.fromisoformat, active):
        run = (run[0] + 1, run[1], d) if prev and (d - prev).days == 1 else (1, d, d)
        best = max(best, run, key=lambda r: r[0])
        prev = d
    current = run if prev and (today - prev).days <= 1 else (0, None, None)
    return best, current


# ------------------------------------------------------------- drawing

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")


def say(x, y, s, size, fill, weight=400, anchor="start"):
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(s)}</text>'


DETAILS = {}  # day -> what it was made of, filled in by build_activity
WEEKDAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


def many(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def tip(text):
    """Hover text. Browsers show it on their own, and docs/index.html shows it nicely."""
    return f"<title>{esc(text)}</title>"


def about_day(d, n):
    head = f"{many(n, 'contribution') if n else 'No contributions'} on {WEEKDAYS[d.weekday()]}, {nice(d)}, {d.year}"
    made = DETAILS.get(d.isoformat(), {})
    lines = [f"{many(c, 'commit')} to {repo}" for repo, c in sorted(made.get("commits", {}).items(), key=lambda r: -r[1])] + made.get("other", [])
    rest = n - sum(made.get("commits", {}).values()) - len(made.get("other", []))
    if len(lines) > 6:
        lines = lines[:5] + [f"and {len(lines) - 5} more things"]
    if rest > 0:
        lines.append(f"{rest} in private or other work" if lines else "Private or other work")
    return "\n".join([head] + (lines if n else []))


def about_days(title, cells):
    """A week or a month: the total, the best day and the busiest projects."""
    total, busy, repos = sum(n for _, n in cells), [c for c in cells if c[1]], {}
    if not total:
        return f"{title}\nNo contributions"
    best = max(busy, key=lambda c: c[1])
    for d, _ in busy:
        for repo, c in DETAILS.get(d.isoformat(), {}).get("commits", {}).items():
            repos[repo] = repos.get(repo, 0) + c
    lines = [title, f"{many(total, 'contribution')} on {many(len(busy), 'active day')}", f"Best day: {nice(best[0])}, with {best[1]}"]
    lines += [f"{many(c, 'commit')} to {repo}" for repo, c in sorted(repos.items(), key=lambda r: -r[1])[:4]]
    return "\n".join(lines)


def about_month(cells, y, m):
    return about_days(f"{MONTH_NAMES[m - 1]} {y}", [c for c in cells if (c[0].year, c[0].month) == (y, m)])


def about_week(cells):
    return about_days(f"Week of {nice(cells[0][0])}, {cells[0][0].year}", cells)


def mark(text, shapes):
    return f"<g>{tip(text)}{shapes}</g>"


def commit_days(recent, name):
    """The day of every recent commit to a project, oldest first."""
    days = recent.get("info", {}).get(name, {}).get("days", {})
    return [dt.date.fromisoformat(d) for d in sorted(days) for _ in range(days[d])]


def started_on(recent, name):
    return next((dt.date.fromisoformat(e[0]) for e in recent["events"] if e[1] == "Started" and e[2] == name), None)


def about_project(recent, name, count, private):
    if private:
        last = recent.get("private_last")
        return "\n".join(["Private work", f"{many(count, 'contribution')} in the last {WINDOW} days"] + ([f"Latest on {nice(dt.date.fromisoformat(last))}"] if last else []))
    lines = [name, f"{many(count, 'commit')} in the last {WINDOW} days"]
    if name in recent.get("grouped", {}):
        return "\n".join(lines + recent["grouped"][name][:6])
    info, days, began = recent.get("info", {}).get(name, {}), commit_days(recent, name), started_on(recent, name)
    if days:
        lines.append((f"Started {nice(began)}, last commit " if began else "Last commit ") + nice(days[-1]))
        active = sorted(set(days))
        if len(active) > 1:
            lines.append(("Latest days: " if len(active) > 5 else "By day: ") + ", ".join(f"{nice(d)} ({days.count(d)})" for d in active[-5:]))
    if info.get("language"):
        lines.append(f"Mostly {info['language']}")
    about = (info.get("about") or "").strip()
    first = re.split(r"(?<=[.!?])\s", about)[0]
    return "\n".join(lines + textwrap.wrap(short(first if len(first) > 20 else about, 130), 52))


def about_recent(recent):
    """The whole of the last weeks in one hover text."""
    rows = sorted(recent["commits"], key=lambda r: (-r[1], r[0]))
    lines = [f"The last {WINDOW} days", f"{many(sum(n for _, n in rows), 'commit')} to {many(len(rows), 'public project')}"]
    if recent["private"]:
        lines.append(many(recent["private"], "private contribution"))
    lines += [f"{n}: {c}" for n, c in rows[:7]] + ([f"and {len(rows) - 7} more"] if len(rows) > 7 else [])
    last = max(((commit_days(recent, n) or [dt.date.min])[-1], n) for n, _ in rows) if rows else (dt.date.min, "")
    return "\n".join(lines + ([f"Latest commit: {nice(last[0])}, {last[1]}"] if last[0] > dt.date.min else []))


def about_commit(recent, name, count, private, k, unit=1):
    """The k-th block, star or signal of a project, oldest commit first."""
    days = commit_days(recent, name)
    if private or unit > 1 or len(days) != count or k >= count:
        return about_project(recent, name, count, private)
    return f"{name}\nCommit {k + 1} of {count}, on {WEEKDAYS[days[k].weekday()]}, {nice(days[k])}"


def panel(t, w, h, title, body, e=7):
    """A solid block: front face plus two extruded sides."""
    a, b = w - e - 1, h - e - 1
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{esc(title)}" font-family="{FONT}">'
            f'<path d="M{a} 1l{e} {e}V{h}L{a} {b}z" fill="{t["right"]}"/><path d="M1 {b}l{e} {e}H{w}L{a} {b}z" fill="{t["bottom"]}"/>'
            f'<rect x="1" y="1" width="{a-1}" height="{b-1}" fill="{t["bg"]}" stroke="{t["edge"]}" stroke-width="1.5"/>{body}</svg>\n')


def nice(d):
    return f"{MONTHS[d.month-1]} {d.day}"


def span(r):
    return "No active streak" if not r[0] else nice(r[1]) if r[0] == 1 else f"{nice(r[1])} to {nice(r[2])}"


def first_sunday(today):
    """Same start as GitHub's own calendar: the Sunday of the week one year ago."""
    d = today - dt.timedelta(days=364)
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


# Every view below draws the same thing, a list of (day, contributions), in its
# own way. Add a function here and to VIEWS and it becomes a choice.

VW, VH = 860, 440


def shade(t, n, top):
    return t["ramp"][min(3, int(4 * (n / top) ** 0.6 - 1e-9))]


def headline(t, cells, caption):
    best = max(cells, key=lambda c: c[1])
    s = say(VW - 32, 50, f"{sum(n for _, n in cells):,}", 44, t["ink"], 800, "end") + say(VW - 32, 74, caption, 15, t["muted"], 500, "end")
    if best[1]:
        s += say(VW - 32, 96, f"Best day: {best[1]} on {nice(best[0])}", 14, t["hot"], 700, "end")
    return s


def month_starts(cells):
    """(position in the list, month name) for each month that begins inside it."""
    return [(i, MONTHS[d.month - 1]) for i, (d, _) in enumerate(cells) if d.day == 1]


def close(t, cells, caption, body):
    best = max(cells, key=lambda c: c[1])
    return panel(t, VW, VH, f"{sum(n for _, n in cells)} {caption}, busiest day {best[1]} on {nice(best[0])}", body, 9)


def skyline(t, cells, caption):
    """A city of days: one block per day, taller for more contributions."""
    a, b, x0, y0, g = 13, 5.6, 122, 78, 0.8
    start = cells[0][0] - dt.timedelta(days=(cells[0][0].weekday() + 1) % 7)
    grid = [((d - start).days // 7, (d - start).days % 7, d, n) for d, n in cells]
    top = max(n for *_, n in grid) or 1
    peak, label, out = max(grid, key=lambda c: c[3]), "", []
    for w, k, d, n in sorted(grid, key=lambda c: (c[0] + c[1], c[0])):
        x, y = x0 + (w - k) * a, y0 + (w + k) * b
        z = 3 if n == 0 else 5 + 105 * n / top
        c = t["empty"] if n == 0 else shade(t, n, top)
        A, B = a - g, b - g * b / a
        out.append(f'<g>{tip(about_day(d, n))}<path d="M{x-A:.1f} {y-z:.1f}l{A:.1f} {B:.1f}v{z:.1f}l{-A:.1f} {-B:.1f}z" fill="{c[1]}"/>'
                   f'<path d="M{x+A:.1f} {y-z:.1f}l{-A:.1f} {B:.1f}v{z:.1f}l{A:.1f} {-B:.1f}z" fill="{c[2]}"/>'
                   f'<path d="M{x:.1f} {y-z-B:.1f}l{A:.1f} {B:.1f}l{-A:.1f} {B:.1f}l{-A:.1f} {-B:.1f}z" fill="{c[0]}"'
                   + (f' stroke="{t["line"]}" stroke-width=".7"' if n == 0 else "") + '/></g>')
        if d == peak[2] and n:
            label = (f'<path d="M{x:.1f} {y-z-B-2:.1f}v-22" stroke="{t["hot"]}" stroke-width="2"/>'
                     + say(x, y - z - B - 30, f"{n} on {nice(d)}", 15, t["hot"], 700, "middle"))
    months = "".join(say(x0 + (w - 7) * a - 4, y0 + (w + 7) * b + 15, m, 13, t["muted"], 600, "end")
                     for w, m in ((-(-((cells[i][0] - start).days) // 7), m) for i, m in month_starts(cells)))
    head = (say(VW - 32, 50, f"{sum(n for *_, n in grid):,}", 44, t["ink"], 800, "end") + say(VW - 32, 74, caption, 15, t["muted"], 500, "end"))
    key = say(32, VH - 66, "One block per day", 15, t["ink"], 700) + say(32, VH - 46, "Taller means more contributions", 14, t["muted"])
    return close(t, cells, caption, "".join(out) + months + label + head + key)


def brain(t, cells, caption):
    """A brain that remembers the year: one spot per day, joined in the order they happened."""
    m = json.loads((ROOT / "engine" / "brain.json").read_text())
    dark, s, ox, oy = t is THEMES["dark"], 5.5, 40, 22
    faint = ("#2a3264", "#c0cbf6")[not dark]
    body = f'<g transform="translate({ox} {oy}) scale({s})" fill="none" stroke="{faint}" stroke-linecap="round" stroke-dasharray="0 1">'
    body += "".join(f'<path d="{d}" stroke-width="{w}"/>' for d, w in zip(m["dark" if dark else "light"], (0.24, 0.42, 0.6, 0.78))) + "</g>"
    top = max(n for _, n in cells) or 1
    spots = [(ox + (x + 0.5) * s, oy + (y + 0.5) * s, d, n) for (x, y), (d, n) in zip(m["days"], cells)]
    live = [p for p in spots if p[3]]
    if len(live) > 1:
        path = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y, *_ in live)
        body += (f'<path d="{path}" fill="none" stroke="{t["bar"][0]}" stroke-width="1.3" opacity=".55"/>'
                 f'<circle r="4.5" fill="{t["hot"]}"><animateMotion dur="{max(12, len(live) * 0.7):.0f}s" repeatCount="indefinite" path="{path}"/></circle>')
    for i, (x, y, d, n) in enumerate(live):
        r = 3 + 8.5 * (n / top) ** 0.5
        body += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="none" stroke="{t["bar"][0]}" stroke-width="1.6" opacity="0">'
                 f'<animate attributeName="r" values="{r:.1f};{r+11:.1f}" dur="4s" begin="{-(i * 0.37 % 4):.2f}s" repeatCount="indefinite"/>'
                 f'<animate attributeName="opacity" values=".8;0" dur="4s" begin="{-(i * 0.37 % 4):.2f}s" repeatCount="indefinite"/></circle>'
                 f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{t["hot"] if n == top else t["bar"][0]}" stroke="{t["bg"]}" stroke-width="1.5">{tip(about_day(d, n))}</circle>')
    last = -99
    for i, name in month_starts(cells):
        x = spots[i][0] if i < len(spots) else 0
        if x - last > 25:
            body += say(x, VH - 28, name, 13, t["muted"], 600, "middle")
            last = x
    body += headline(t, cells, caption)
    body += say(VW - 32, 300, "One spot per day,", 14, t["ink"], 600, "end") + say(VW - 32, 320, "January at the front", 14, t["muted"], 400, "end")
    if cells[0][0].month != 1 or cells[0][0].day != 1:
        body = body.replace("January at the front", "oldest at the front")
    return close(t, cells, caption, body)


def orbiting(shape, path, seconds, phase):
    """Send a shape round an ellipse twice over: once for the far half, once for the near half."""
    begin, layers = f"{-phase * seconds:.2f}s", []
    for near in (False, True):
        values = "visible;hidden" if near else "hidden;visible"
        layers.append(f'<g>{shape}<animateMotion dur="{seconds}s" begin="{begin}" repeatCount="indefinite" path="{path}"/>'
                      f'<animate attributeName="visibility" dur="{seconds}s" begin="{begin}" repeatCount="indefinite" calcMode="discrete" keyTimes="0;.5" values="{values}"/></g>')
    return layers


def ellipse(cx, cy, rx, ry):
    return f"M{cx+rx:.1f} {cy:.1f}A{rx:.1f} {ry:.1f} 0 0 1 {cx-rx:.1f} {cy:.1f}A{rx:.1f} {ry:.1f} 0 0 1 {cx+rx:.1f} {cy:.1f}"


def planets(t, cells, caption):
    """Every month is an orbit and every active day a planet on it."""
    cx, cy, top = 398, 244, max(n for _, n in cells) or 1
    keys = sorted({(d.year, d.month) for d, _ in cells})
    if len(keys) > 12 and not any(n for d, n in cells if (d.year, d.month) == keys[0]):
        keys = keys[1:]
    gap, rings, far, near, names = 312 / max(1, len(keys) - 1), "", "", "", ""
    for i, key in enumerate(keys):
        rx = 62 + i * gap
        ry, path, secs = rx * 0.42, ellipse(cx, cy, rx, rx * 0.42), 34 + i * 7
        rings += f'<path d="{path}" fill="none" stroke="{t["edge"] if t is THEMES["dark"] else "#b4bfe6"}" stroke-width="1.3"/>'
        names += (f'<rect x="{cx-rx-13:.1f}" y="{cy-8}" width="26" height="16" fill="{t["bg"]}"/>' + say(cx - rx, cy + 4, MONTHS[key[1] - 1], 11.5, t["muted"], 600, "middle"))
        for d, n in cells:
            if n and (d.year, d.month) == key:
                r = 3 + 2.3 * n ** 0.5 if top <= 25 else 3 + 11.5 * (n / top) ** 0.5
                hue = t["hot"] if n == top else (t["bar"], t["bar2"], t["bar3"])[i % 3][0]
                a, b = orbiting(tip(about_day(d, n)) + f'<circle r="{r:.1f}" fill="{hue}" stroke="{t["bg"]}" stroke-width="1.5"/>', path, secs, (d.day - 1) / 31)
                far, near = far + a, near + b
    c = t["ramp"]
    body = (f'<radialGradient id="sun" cx=".35" cy=".3" r=".8"><stop stop-color="{c[3][0] if t is THEMES["dark"] else c[0][0]}"/><stop offset=".55" stop-color="{t["bar"][0]}"/><stop offset="1" stop-color="{t["bar"][1]}"/></radialGradient>'
            + rings + far + f'<circle cx="{cx}" cy="{cy}" r="30" fill="url(#sun)"/>' + names + near + headline(t, cells, caption)
            + say(32, 50, "Each ring is a month", 15, t["ink"], 700) + say(32, 70, "Each planet is a day I shipped", 14, t["muted"]))
    return close(t, cells, caption, body)


def carousel(t, cells, caption):
    """The weeks of the year riding a slow carousel."""
    cx, cy, rx, ry, secs = 424, 286, 338, 92, 75
    weeks = [(cells[i][0], sum(n for _, n in cells[i:i + 7])) for i in range(0, len(cells), 7)]
    top, path = max(n for _, n in weeks) or 1, ellipse(cx, cy, rx, ry)
    c = t["empty"]
    disc = (f'<path d="M{cx-rx-24} {cy}v16A{rx+24} {ry+20} 0 0 0 {cx+rx+24} {cy+16}v-16z" fill="{c[2]}"/><ellipse cx="{cx}" cy="{cy}" rx="{rx+24}" ry="{ry+20}" fill="{c[0]}" stroke="{t["line"]}"/>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx-40}" ry="{ry-26}" fill="none" stroke="{t["line"]}"/>')
    far = near = ""
    for i, (d, n) in enumerate(weeks):
        h, col = (150 * n / top, shade(t, n, top)) if n else (0, None)
        shape = (f'<path d="M-7 {-h:.1f}V0A7 2.6 0 0 0 7 0V{-h:.1f}z" fill="{col[1]}"/><path d="M1 {-h:.1f}V2.5A7 2.6 0 0 0 7 0V{-h:.1f}z" fill="{col[2]}"/><ellipse cy="{-h:.1f}" rx="7" ry="2.6" fill="{col[0]}"/>'
                 if n else f'<ellipse rx="3.4" ry="1.4" fill="{t["line"]}"/>')
        if n == top and n:
            shape += f'<g>{say(0, -h - 12, f"{n} that week", 13, t["hot"], 700, "middle")}</g>'
        a, b = orbiting(tip(about_week(cells[i * 7:i * 7 + 7])) + shape, path, secs, i / len(weeks))
        far, near = far + a, near + b
    for i, name in month_starts(cells):
        a, b = orbiting(say(0, 5, name, 13, t["ink"], 700, "middle"), ellipse(cx, cy, rx - 84, ry - 46), secs, i / len(cells))
        far, near = far + a, near + b
    return close(t, cells, caption, disc + far + near + headline(t, cells, caption)
                 + say(32, 50, "One pillar per week", 15, t["ink"], 700) + say(32, 70, "Taller means more contributions", 14, t["muted"]))


def spring(t, cells, caption):
    """The year wound into a coil: about one turn per month, with a light running through it."""
    n_days, top = len(cells), max(n for _, n in cells) or 1
    turns, x0, x1, cy, amp = n_days / 30.44, 62, 790, 262, 84

    def at(i):
        a = 2 * math.pi * turns * i / n_days
        return x0 + (x1 - x0) * i / n_days + 21 * math.cos(a), cy - amp * math.sin(a), math.cos(a)

    pts = [at(i / 2) for i in range(2 * n_days + 1)]
    back = front = ""
    i = 0
    while i < len(pts) - 1:
        side, j = pts[i][2] >= 0, i
        while j < len(pts) - 1 and (pts[j][2] >= 0) == side:
            j += 1
        seg = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y, _ in pts[i:j + 1])
        if side:
            front += f'<path d="{seg}" stroke="{t["bar"][0]}" stroke-width="4"/>'
        else:
            back += f'<path d="{seg}" stroke="{t["ramp"][0][2] if t is THEMES["dark"] else t["ramp"][0][0]}" stroke-width="2.6"/>'
        i = j
    beads = {True: "", False: ""}
    for k, (d, n) in enumerate(cells):
        if n:
            x, y, z = at(k + 0.5)
            r = (4 + 9.5 * (n / top) ** 0.5) * (0.88 + 0.12 * z)
            beads[z >= 0] += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{t["hot"] if n == top else t["bar2"][0]}" stroke="{t["bg"]}" stroke-width="1.8">{tip(about_day(d, n))}</circle>'
    whole = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y, _ in pts[::2])
    run = f'<circle r="5" fill="{t["ink"]}"><animateMotion dur="26s" repeatCount="indefinite" path="{whole}"/></circle>'
    names = "".join(say(x0 + (x1 - x0) * (i + 15) / n_days, 388, m, 13, t["muted"], 600, "middle") for i, m in month_starts(cells) if i + 8 < n_days)
    return close(t, cells, caption, f'<g fill="none" stroke-linecap="round" stroke-linejoin="round">{back}</g>' + beads[False]
                 + f'<g fill="none" stroke-linecap="round" stroke-linejoin="round">{front}</g>' + beads[True] + run + names + headline(t, cells, caption)
                 + say(32, 50, "The year as a coil", 15, t["ink"], 700) + say(32, 70, "Bigger beads are busier days", 14, t["muted"]))


def mountains(t, cells, caption):
    """Seven mountain ranges, one for each day of the week."""
    start = cells[0][0] - dt.timedelta(days=(cells[0][0].weekday() + 1) % 7)
    weeks = (cells[-1][0] - start).days // 7 + 1
    rows, top = [[0] * weeks for _ in range(7)], max(n for _, n in cells) or 1
    for d, n in cells:
        rows[(d - start).days % 7][(d - start).days // 7] = n
    x0, x1, body = 84, 800, ""
    X = lambda w: x0 + (x1 - x0) * (w + 0.5) / weeks
    for r, row in enumerate(rows):
        base, pts = 172 + r * 34, []
        for i in range(weeks * 4 + 1):
            w = i / 4 - 0.5
            h = max(n * math.exp(-((w - k) / 0.62) ** 2) for k, n in enumerate(row[max(0, int(w) - 3):int(w) + 5], max(0, int(w) - 3)))
            pts.append((X(w), base - 104 * (h / top) ** 0.8))
        line = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        body += (f'<path d="{line}V{base+26}H{x0}z" fill="{t["bg"]}"/><path d="{line}V{base}H{pts[0][0]:.1f}z" fill="{t["bar"][0]}" opacity="{0.16 + r * 0.05:.2f}"/>'
                 f'<path d="{line}" fill="none" stroke="{t["bar"][0]}" stroke-width="2.2" stroke-linejoin="round"/>'
                 f'<path d="{line}" pathLength="100" class="g" style="animation-delay:{-r * 1.3:.1f}s" fill="none" stroke="{t["hot"]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>'
                 + say(x0 - 14, base, "Sun Mon Tue Wed Thu Fri Sat".split()[r], 13, t["muted"], 600, "end"))
    for d, n in cells:  # invisible targets, so each peak can be hovered
        if n:
            r, w = (d - start).days % 7, (d - start).days // 7
            body += f'<circle cx="{X(w):.1f}" cy="{172 + r * 34 - 104 * (n / top) ** 0.8 + 5:.1f}" r="9" fill="transparent">{tip(about_day(d, n))}</circle>'
    names = "".join(say(X((cells[i][0] - start).days / 7), 404, m, 13, t["muted"], 600) for i, m in month_starts(cells) if (cells[i][0] - start).days / 7 < weeks - 1.5)
    css = "<style>.g{stroke-dasharray:3 200;stroke-dashoffset:3;animation:g 10s linear infinite}@keyframes g{to{stroke-dashoffset:-100}}@media(prefers-reduced-motion:reduce){.g{animation:none;opacity:0}}</style>"
    return close(t, cells, caption, css + body + names + headline(t, cells, caption)
                 + say(32, 50, "One range per weekday", 15, t["ink"], 700) + say(32, 70, "Peaks are my busiest days", 14, t["muted"]))


def month_keys(cells):
    """The months to draw, dropping an empty leftover month at the start."""
    keys = sorted({(d.year, d.month) for d, _ in cells})
    if len(keys) > 12 and not any(n for d, n in cells if (d.year, d.month) == keys[0]):
        keys = keys[1:]
    return keys


def legend(t, title, text):
    return say(32, 50, title, 15, t["ink"], 700) + say(32, 70, text, 14, t["muted"])


def turn_on(seconds, phase, dim=0.3, fade=0.5):
    """Flash at one moment of a loop, then settle back."""
    return (f'<animate attributeName="opacity" values="1;{dim};{dim}" keyTimes="0;{fade};1" dur="{seconds}s" '
            f'begin="{-(1 - phase) * seconds:.2f}s" repeatCount="indefinite"/>')


def galaxy(t, cells, caption):
    """A spiral galaxy: the year starts at the core and winds outwards."""
    cx, cy, tilt, secs, n_days = 408, 252, 0.43, 150, len(cells)
    top, rnd, dark = max(n for _, n in cells) or 1, random.Random(7), t is THEMES["dark"]

    def place(i):
        u = i / 366
        return 46 + 292 * u ** 0.85, 2 * math.pi * 2.35 * u

    dust = ["", "", ""]
    for i in range(0, 366):
        r, a = place(i)
        for _ in range(7):
            rr, aa = r + rnd.gauss(0, 11), a + rnd.gauss(0, 0.09)
            dust[rnd.randrange(3)] += f"M{rr*math.cos(aa):.0f} {rr*math.sin(aa):.0f}h0"
    hues = (t["bar"][0], t["bar2"][0], t["muted"])
    body = (f'<radialGradient id="core"><stop stop-color="{"#ffffff" if dark else t["bar2"][0]}"/><stop offset=".35" stop-color="{t["bar2"][0]}" stop-opacity=".75"/><stop offset="1" stop-color="{t["bar"][0]}" stop-opacity="0"/></radialGradient>'
            f'<g transform="translate({cx} {cy}) scale(1 {tilt})"><g fill="none" stroke-linecap="round"><animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="{secs}s" repeatCount="indefinite"/>'
            + "".join(f'<path d="{d}" stroke="{h}" stroke-width="{w}" opacity="{o}"/>' for d, h, w, o in zip(dust, hues, (4.2, 3.6, 3), (0.62, 0.6, 0.5)))
            + f'</g></g><ellipse cx="{cx}" cy="{cy}" rx="86" ry="46" fill="url(#core)"/>')
    for i, (d, n) in enumerate(cells):
        if n:
            r, a = place(i)
            s = 5.5 + 13 * (n / top) ** 0.5
            hue = t["hot"] if n == top else t["ink"]
            star = f'<path d="M0 {-s:.1f}Q{s*.12:.1f} {-s*.12:.1f} {s:.1f} 0Q{s*.12:.1f} {s*.12:.1f} 0 {s:.1f}Q{-s*.12:.1f} {s*.12:.1f} {-s:.1f} 0Q{-s*.12:.1f} {-s*.12:.1f} 0 {-s:.1f}z" fill="{hue}"/><circle r="{s*.3:.1f}" fill="{hue}"/>'
            body += (f'<g>{tip(about_day(d, n))}{star}<circle r="{s:.1f}" fill="transparent"/><animateMotion dur="{secs}s" begin="{-(a / (2 * math.pi) % 1) * secs:.2f}s" repeatCount="indefinite" path="{ellipse(cx, cy, r, r * tilt)}"/></g>')
    for i, name in month_starts(cells):
        r, a = place(i)
        body += (f'<g>{say(0, 4, name, 12.5, t["ink"], 700, "middle")}<animateMotion dur="{secs}s" begin="{-(a / (2 * math.pi) % 1) * secs:.2f}s" repeatCount="indefinite" path="{ellipse(cx, cy, r + 21, (r + 21) * tilt)}"/></g>')
    return close(t, cells, caption, body + headline(t, cells, caption) + legend(t, "Each star is an active day", "The year begins at the core"))


def garden(t, cells, caption):
    """A field of adey abeba, the yellow flower of the Ethiopian new year."""
    dark, top, rnd, n_days = t is THEMES["dark"], max(n for _, n in cells) or 1, random.Random(3), len(cells)
    petal, eye, stem, grass, soil = (("#ffd34d", "#c26a00", "#46b877", "#2c5f49", "#15231f") if dark else ("#f5ad00", "#8a4300", "#1f8a50", "#8fc7a5", "#eaf6ee"))
    ground = [(202 + k * 30, 0.66 + k * 0.055) for k in range(7)]
    spread = lambda u, k: 430 + (u - 0.5) * 760 * (0.80 + 0.033 * k)
    body = (f'<defs><g id="fl">' + "".join(f'<ellipse cy="-7.6" rx="3.5" ry="6.6" fill="{petal}" stroke="{t["bg"]}" stroke-width=".5" transform="rotate({a})"/>' for a in range(0, 360, 45))
            + f'<circle r="3.9" fill="{eye}"/></g></defs><style>.f{{animation:f 5s ease-in-out infinite}}@keyframes f{{0%,100%{{transform:rotate(-3.5deg)}}50%{{transform:rotate(3.5deg)}}}}'
            f'.w{{animation:w .35s ease-in-out infinite alternate}}@keyframes w{{to{{transform:scaleX(.35)}}}}@media(prefers-reduced-motion:reduce){{.f,.w{{animation:none}}}}</style>'
            f'<path d="M2 {ground[0][0]-14}Q430 {ground[0][0]-44} {VW-12} {ground[0][0]-14}V{VH-12}H2z" fill="{soil}"/>')
    for k, (gy, s) in enumerate(ground):
        blades = flowers = ""
        for i, (d, n) in enumerate(cells):
            if (d.weekday() + 1) % 7 != k:
                continue
            x = spread((i + 0.5) / n_days, k) + rnd.uniform(-2, 2)
            if not n:
                blades += f"M{x-3:.0f} {gy-6*s:.0f}L{x:.0f} {gy}L{x+3:.0f} {gy-8*s:.0f}"
                continue
            h, r = (20 + 74 * (n / top) ** 0.7) * s, (0.62 + 0.9 * (n / top) ** 0.5) * s
            flowers += (f'<g class="f" style="transform-origin:{x:.0f}px {gy}px;animation-delay:{-i * 0.21 % 5:.1f}s">{tip(about_day(d, n))}<path d="M{x:.1f} {gy}Q{x+4*s:.1f} {gy-h/2:.1f} {x:.1f} {gy-h:.1f}M{x+1.6*s:.1f} {gy-h*.35:.1f}q{9*s:.1f} {-3*s:.1f} {11*s:.1f} {-11*s:.1f}" stroke="{stem}" stroke-width="{2.4*s:.1f}" fill="none" stroke-linecap="round"/>'
                        f'<use href="#fl" transform="translate({x:.1f} {gy-h:.1f}) scale({r:.2f})"/></g>')
        body += f'<path d="{blades}" stroke="{grass}" stroke-width="1.5" fill="none" stroke-linecap="round"/>' + flowers
    body += (f'<g><g class="w"><ellipse cx="-5" rx="5.5" ry="7.5" fill="{t["bar2"][0]}"/><ellipse cx="5" rx="5.5" ry="7.5" fill="{t["bar2"][0]}"/></g><path d="M0 -6V7" stroke="{t["ink"]}" stroke-width="1.8" stroke-linecap="round"/>'
             f'<animateMotion dur="24s" repeatCount="indefinite" path="M90 190C190 80 260 230 370 140S560 190 660 150 780 240 690 290 420 200 300 270 60 270 90 190z"/></g>')
    names = "".join(say(spread((i + 15) / n_days, 6), VH - 24, m, 13, t["muted"], 600, "middle") for i, m in month_starts(cells) if i + 8 < n_days)
    return close(t, cells, caption, body + names + headline(t, cells, caption) + legend(t, "Each flower is an active day", "Adey abeba, taller on busier days"))


def dna(t, cells, caption):
    """The year as a turning double helix, one rung per week."""
    weeks = [(cells[i][0], sum(n for _, n in cells[i:i + 7])) for i in range(0, len(cells), 7)]
    top, count, cy, amp, secs, steps = max(n for _, n in weeks) or 1, len(weeks), 262, 92, 16, 16
    X = lambda i: 58 + 740 * (i + 0.5) / count
    ang = lambda i, f: 2 * math.pi * (3.1 * i / 53 + f / steps)
    move = lambda name, values: f'<animate attributeName="{name}" dur="{secs}s" repeatCount="indefinite" values="{";".join(values)}"/>'
    rungs = {}
    for i, (_, n) in enumerate(weeks):
        rungs.setdefault(-1 if not n else 9 if n == top else min(3, int(4 * (n / top) ** 0.6 - 1e-9)), []).append(i)
    body = ""
    for level in sorted(rungs):
        d = ["".join(f"M{X(i):.1f} {cy-amp*math.sin(ang(i, f)):.1f}V{cy+amp*math.sin(ang(i, f)):.1f}" for i in rungs[level]) for f in range(steps + 1)]
        colour = t["empty"][1] if level < 0 else t["hot"] if level == 9 else t["ramp"][max(level, 1)][0]
        body += f'<path d="{d[0]}" stroke="{colour}" stroke-width="{2 if level < 0 else 6}" stroke-linecap="round" fill="none">{move("d", d)}</path>'
    for sign, hue in ((1, t["bar"][0]), (-1, t["bar2"][0])):
        d = ["M" + "L".join(f"{X(i / 2):.1f} {cy-sign*amp*math.sin(ang(i / 2, f)):.1f}" for i in range(-1, 2 * count)) for f in range(steps + 1)]
        body += f'<path d="{d[0]}" stroke="{hue}" stroke-width="4.5" fill="none" stroke-linejoin="round" stroke-linecap="round">{move("d", d)}</path>'
    for i, (_, n) in enumerate(weeks):
        if n:
            for sign, hue in ((1, t["bar"][0]), (-1, t["bar2"][0])):
                size = 5 + 5 * (n / top) ** 0.5
                ys = [f"{cy-sign*amp*math.sin(ang(i, f)):.1f}" for f in range(steps + 1)]
                rs = [f"{size*(1+.28*sign*math.cos(ang(i, f))):.1f}" for f in range(steps + 1)]
                body += f'<circle cx="{X(i):.1f}" cy="{ys[0]}" r="{rs[0]}" fill="{t["hot"] if n == top else hue}" stroke="{t["bg"]}" stroke-width="1.5">{move("cy", ys)}{move("r", rs)}</circle>'
    for i in range(count):
        body += f'<rect x="{X(i)-370/count:.1f}" y="{cy-amp-12}" width="{740/count:.1f}" height="{2*amp+24}" fill="transparent">{tip(about_week(cells[i * 7:i * 7 + 7]))}</rect>'
    names = "".join(say(X(i / 7), 400, m, 13, t["muted"], 600) for i, m in month_starts(cells) if i / 7 < count - 1.5)
    best = max(range(count), key=lambda i: weeks[i][1])
    tag = say(X(best), cy - amp - 18, f"{weeks[best][1]} that week", 13, t["hot"], 700, "middle") if weeks[best][1] else ""
    return close(t, cells, caption, body + names + tag + headline(t, cells, caption) + legend(t, "One rung per week", "Brighter rungs are busier weeks"))


def neuron(t, cells, caption):
    """One brain cell: a branch per month, and a spike from every active day to the centre."""
    keys, cx, cy, top, rnd = month_keys(cells), 404, 254, max(n for _, n in cells) or 1, random.Random(5)
    limb = t["ramp"][0][0] if t is THEMES["dark"] else "#8fa2f5"
    back = spots = sparks = names = ""
    order = 0
    for k, (y, m) in enumerate(keys):
        a = 2 * math.pi * (k + 0.5) / len(keys) - math.pi / 2 - 2 * math.pi / len(keys) * 0.5 + 0.13
        ex, ey = math.cos(a), math.sin(a)
        reach_x, reach_y, bend = 318, 138, (1 if k % 2 else -1) * 0.16
        pts = []
        for j in range(33):
            u = j / 32
            b = a + bend * math.sin(math.pi * u) + 0.035 * math.sin(9 * u + k)
            pts.append((cx + math.cos(b) * (26 + (reach_x - 26) * u), cy + math.sin(b) * (22 + (reach_y - 22) * u)))
        for lo, hi, w in ((q * 4, q * 4 + 5, 10.5 * 0.85 ** q) for q in range(8)):
            back += f'<path d="M{"L".join(f"{x:.1f} {yy:.1f}" for x, yy in pts[lo:hi])}" stroke-width="{w}"/>'
        tx, ty = pts[-1]
        for s in (-0.5, 0.45):
            back += f'<path d="M{pts[25][0]:.1f} {pts[25][1]:.1f}q{ex*14:.1f} {ey*8:.1f} {math.cos(a+s)*34:.1f} {math.sin(a+s)*22:.1f}" stroke-width="2"/>'
        names += say(cx + ex * (reach_x + 26), cy + ey * (reach_y + 19) + 5, MONTHS[m - 1], 13, t["muted"], 700, "middle")
        for d, n in cells:
            if n and (d.year, d.month) == (y, m):
                j = 7 + round(25 * (d.day - 1) / 30)
                x, yy = pts[j]
                r = 4.2 + 8.5 * (n / top) ** 0.5
                hue = t["hot"] if n == top else t["bar"][0]
                spots += f'<circle cx="{x:.1f}" cy="{yy:.1f}" r="{r:.1f}" fill="{hue}" stroke="{t["bg"]}" stroke-width="1.5">{tip(about_day(d, n))}</circle>'
                route = "M" + "L".join(f"{p:.1f} {q:.1f}" for p, q in reversed(pts[:j + 1])) + f"L{cx} {cy}"
                sparks += f'<circle r="3.6" fill="{t["ink"]}"><animateMotion dur="{2.2 + j / 14:.1f}s" begin="{-(order * 0.63 % 5):.2f}s" repeatCount="indefinite" path="{route}"/></circle>'
                order += 1
    c = t["bar2"]
    soma = (f'<radialGradient id="so" cx=".38" cy=".32" r=".75"><stop stop-color="{c[2]}"/><stop offset=".55" stop-color="{c[0]}"/><stop offset="1" stop-color="{c[1]}"/></radialGradient>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="44" ry="36" fill="none" stroke="{c[0]}" stroke-width="2"><animate attributeName="rx" values="40;70" dur="2.4s" repeatCount="indefinite"/><animate attributeName="ry" values="33;56" dur="2.4s" repeatCount="indefinite"/><animate attributeName="opacity" values=".7;0" dur="2.4s" repeatCount="indefinite"/></ellipse>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="40" ry="33" fill="url(#so)"/><circle cx="{cx+5}" cy="{cy+3}" r="10" fill="{c[1]}"/>')
    return close(t, cells, caption, f'<g fill="none" stroke="{limb}" stroke-linecap="round" stroke-linejoin="round">{back}</g>' + spots + sparks + soma + names
                 + headline(t, cells, caption) + legend(t, "One branch per month", "Every active day fires a signal"))


def radar(t, cells, caption):
    """A radar sweeping the year. Days light up as the beam passes."""
    cx, cy, R, tilt, secs, n_days = 404, 262, 280, 0.5, 14, len(cells)
    top, dark = max(n for _, n in cells) or 1, t is THEMES["dark"]
    line = t["edge"] if dark else "#aab6e6"
    body = f'<ellipse cx="{cx}" cy="{cy+9}" rx="{R}" ry="{R*tilt}" fill="{t["bottom"] if dark else "#8f9cd6"}"/><ellipse cx="{cx}" cy="{cy}" rx="{R}" ry="{R*tilt}" fill="{t["empty"][2] if dark else "#eef1fd"}" stroke="{line}" stroke-width="1.6"/>'
    body += "".join(f'<ellipse cx="{cx}" cy="{cy}" rx="{R*f:.0f}" ry="{R*f*tilt:.0f}" fill="none" stroke="{line}"/>' for f in (0.33, 0.66))
    spot = lambda i, r: (cx + r * math.sin(2 * math.pi * i / n_days), cy - r * tilt * math.cos(2 * math.pi * i / n_days))
    names = ""
    for i, name in month_starts(cells):
        x, y = spot(i, R)
        body += f'<path d="M{cx} {cy}L{x:.1f} {y:.1f}" stroke="{line}"/>'
        x, y = spot(i, R + 22)
        names += say(x, y + 5, name, 13, t["muted"], 700, "middle")
    beam = "".join(f'<path d="M0 0L{R*math.sin(-math.radians(a)):.1f} {-R*math.cos(math.radians(a)):.1f}A{R} {R} 0 0 1 {R*math.sin(-math.radians(a-3.1)):.1f} {-R*math.cos(math.radians(a-3.1)):.1f}z" opacity="{0.34*(1-a/62):.3f}"/>' for a in range(3, 61, 3))
    body += (f'<g transform="translate({cx} {cy}) scale(1 {tilt})"><g fill="{t["bar3"][0]}"><animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="{secs}s" repeatCount="indefinite"/>{beam}<path d="M0 0V{-R}" stroke="{t["hot"]}" stroke-width="3"/></g></g>')
    marks = []
    for i, (d, n) in enumerate(cells):
        if n:
            r = R * (0.3 + 0.6 * ((d.weekday() + 1) % 7) / 6)
            x, y = spot(i, r)
            h, size, hue = 12 + 78 * (n / top) ** 0.8, 4 + 6.5 * (n / top) ** 0.5, t["hot"] if n == top else t["bar"][0]
            marks.append((y, f'<g opacity=".5">{tip(about_day(d, n))}<path d="M{x:.1f} {y:.1f}V{y-h:.1f}" stroke="{hue}" stroke-width="2"/><ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{size*.8:.1f}" ry="{size*.4:.1f}" fill="none" stroke="{hue}"/>'
                             f'<circle cx="{x:.1f}" cy="{y-h:.1f}" r="{size:.1f}" fill="{hue}" stroke="{t["bg"]}" stroke-width="1.5"/>{turn_on(secs, (i + 0.5) / n_days, 0.45, 0.45)}</g>'))
    return close(t, cells, caption, body + "".join(m for _, m in sorted(marks)) + names + headline(t, cells, caption) + legend(t, "The year, going round", "Taller pins are busier days"))


def fireworks(t, cells, caption):
    """Every active day is a firework over a city built from the months."""
    keys, n_days, top, secs, rnd = month_keys(cells), len(cells), max(n for _, n in cells) or 1, 22, random.Random(9)
    dark, hues = t is THEMES["dark"], (t["bar"][0], t["bar2"][0], t["bar3"][0], "#ffb84d" if t is THEMES["dark"] else "#e07b00")
    sums = [sum(n for d, n in cells if (d.year, d.month) == k) for k in keys]
    step, most, city = 784 / len(keys), max(sums) or 1, ""
    for i, (k, s) in enumerate(zip(keys, sums)):
        x, w, h, e = 34 + i * step + step * 0.12, step * 0.66, 16 + 92 * s / most, 9
        y, c = 392 - h, (t["empty"] if not s else t["ramp"][0] if dark else ("#c3cdfb", "#8d9ff0", "#7486de"))
        city += (f'<path d="M{x+w:.1f} {y:.1f}l{e} {-e}V{392-e}L{x+w:.1f} 392z" fill="{c[2]}"/><path d="M{x:.1f} {y:.1f}l{e} {-e}h{w:.1f}l{-e} {e}z" fill="{c[0]}"/><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{c[1]}"/>')
        for wy in range(int(y) + 9, 384, 13):
            for wx in range(3):
                if rnd.random() < 0.62:
                    lit = f'<animate attributeName="opacity" values="1;.15;1" dur="{rnd.uniform(4, 11):.1f}s" begin="{-rnd.uniform(0, 9):.1f}s" repeatCount="indefinite"/>' if rnd.random() < 0.3 else ""
                    city += f'<rect x="{x+w*(.16+.27*wx):.1f}" y="{wy}" width="{w*.15:.1f}" height="6" fill="{"#ffd98a" if dark else "#ffffff"}">{lit}</rect>'
        city += f'<rect x="{x:.1f}" y="{y-e:.1f}" width="{w+e:.1f}" height="{h+e:.1f}" fill="transparent">{tip(about_month(cells, *k))}</rect>'
        city += say(x + w / 2, 414, MONTHS[k[1] - 1], 13, t["muted"], 600, "middle") + (say(x + w / 2 + 4, y - 14, s, 12.5, t["ink"], 700, "middle") if s else "")
    sky = ""
    for i, (d, n) in enumerate(cells):
        if n:
            f = (n / top) ** 0.5
            x, y, r = 50 + 750 * (i + 0.5) / n_days, 124 + ((d.weekday() * 3) % 7) * 21 + rnd.uniform(-5, 5), 11 + 34 * f
            if x > 610 and y < 134:
                y += 34
            hue, rays = t["hot"] if n == top else hues[i % 4], 8 + round(8 * f)
            star = "".join(f"M{math.cos(a)*r*.3:.1f} {math.sin(a)*r*.3:.1f}L{math.cos(a)*r*(1 if j % 2 else .74):.1f} {math.sin(a)*r*(1 if j % 2 else .74):.1f}" for j in range(rays) for a in [2 * math.pi * j / rays + i])
            tips = "".join(f"M{math.cos(a)*r*1.12:.1f} {math.sin(a)*r*1.12:.1f}h0" for j in range(1, rays, 2) for a in [2 * math.pi * j / rays + i])
            phase = (i + 0.5) / n_days
            sky += (f'<g transform="translate({x:.1f} {y:.1f})">{tip(about_day(d, n))}<circle r="{r:.1f}" fill="transparent"/><g opacity=".7"><path d="{star}" stroke="{hue}" stroke-width="{1.7+f:.1f}" stroke-linecap="round"/><path d="{tips}" stroke="{hue}" stroke-width="{3+f:.1f}" stroke-linecap="round"/>'
                    f'<animateTransform attributeName="transform" type="scale" values=".1;1.12;1;1" keyTimes="0;.035;.08;1" dur="{secs}s" begin="{-(1 - phase) * secs:.2f}s" repeatCount="indefinite"/>{turn_on(secs, phase, 0.55, 0.2)}</g></g>')
    return close(t, cells, caption, sky + city + headline(t, cells, caption) + legend(t, "Fireworks are active days", "Buildings are months"))


def bookshelf(t, cells, caption):
    """A library of the year: a compartment per month and a book per active day."""
    keys, top, dark = month_keys(cells), max(n for _, n in cells) or 1, t is THEMES["dark"]
    cols, x0, wide, y0, high, e = -(-len(keys) // 3), 34, 780, 106, 96, 8
    each, wood = wide / cols, (("#2b3054", "#1c2040", "#3d4578", "#15172a") if dark else ("#c9d2fb", "#93a2e8", "#e6ebff", "#f3f5ff"))
    paint = [t["bar"], t["bar2"], t["bar3"] + (t["bar3"][0],), ("#ffb84d", "#a8691a", "#ffd699") if dark else ("#e07b00", "#8a4700", "#ffb45e")]
    body = ('<style>.k{animation:k 12s ease-in-out infinite}@keyframes k{0%,5%,100%{transform:none}2.5%{transform:translateY(-9px)}}@media(prefers-reduced-motion:reduce){.k{animation:none}}</style>'
            f'<rect x="{x0}" y="{y0-6}" width="{wide}" height="{3*high+18}" fill="{wood[3]}"/>')
    order = 0
    for i, (y, m) in enumerate(keys):
        row, col = divmod(i, cols)
        left, floor = x0 + col * each, y0 + (row + 1) * high - 4
        books = [(d, n) for d, n in cells if n and (d.year, d.month) == (y, m)]
        widths = [9 + 15 * (n / top) ** 0.6 for _, n in books]
        fit = min(1, (each - 30) / max(1, sum(widths)))
        x = left + 12
        for (d, n), w in zip(books, widths):
            w, h = w * fit, 38 + 32 * (n / top) ** 0.5 + (d.day * 7 % 9)
            c = (t["hot"], t["bar3"][1], t["hot"]) if n == top else paint[(d.day * 5 + m) % 4]
            body += (f'<g class="k" style="animation-delay:{order * 0.17:.2f}s">{tip(about_day(d, n))}<path d="M{x+w:.1f} {floor-h:.1f}l5 -5V{floor-5}L{x+w:.1f} {floor}z" fill="{c[1]}"/><path d="M{x:.1f} {floor-h:.1f}l5 -5h{w:.1f}l-5 5z" fill="{t["ink"] if dark else "#ffffff"}" stroke="{c[1]}" stroke-width=".7"/>'
                     f'<rect x="{x:.1f}" y="{floor-h:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{c[0]}" stroke="{t["bg"]}" stroke-width=".8"/>'
                     + (f'<path d="M{x+w*.25:.1f} {floor-h+9:.1f}h{w*.5:.1f}M{x+w*.25:.1f} {floor-h+13:.1f}h{w*.5:.1f}" stroke="{t["bg"]}" stroke-width="1.4"/>' if w > 7 else "") + "</g>")
            x += w
            order += 1
        if not books:
            px = left + each / 2 - 14
            body += (f'<path d="M{px} {floor-20}h26l-4 20h-18z" fill="{wood[2]}" stroke="{wood[1]}"/><path d="M{px+13} {floor-20}q-3 -16 -14 -20M{px+13} {floor-20}q1 -20 3 -28M{px+13} {floor-20}q4 -14 15 -17" stroke="{t["bar3"][0]}" stroke-width="3" fill="none" stroke-linecap="round"/>')
        if col:
            body += f'<path d="M{left:.1f} {floor-high+8}V{floor}" stroke="{wood[1]}" stroke-width="4"/>'
    for r in range(3):
        y = y0 + (r + 1) * high - 4
        body += f'<rect x="{x0-6}" y="{y}" width="{wide+12}" height="15" fill="{wood[0]}"/><path d="M{x0-6} {y}h{wide+12}" stroke="{wood[2]}" stroke-width="2"/>'
        for c in range(cols):
            if r * cols + c < len(keys):
                body += say(x0 + c * each + each / 2, y + 12, MONTHS[keys[r * cols + c][1] - 1], 12, t["ink"], 700, "middle")
    return close(t, cells, caption, body + headline(t, cells, caption).replace('y="96"', 'y="50" dx="-232"') + legend(t, "One book per active day", "Thicker books are busier days"))


VIEWS = {"skyline": skyline, "brain": brain, "planets": planets, "carousel": carousel, "spring": spring, "mountains": mountains,
         "galaxy": galaxy, "garden": garden, "dna": dna, "neuron": neuron, "radar": radar, "fireworks": fireworks, "bookshelf": bookshelf}


def streak_card(t, days, today):
    best, cur = streaks(days, today)
    total = sum(days.values())
    first = min((d for d, n in days.items() if n), default="")
    since = f"since {MONTHS[int(first[5:7]) - 1]} {first[:4]}" if first else ""
    cols = [(f"{total:,}", "contributions", since, t["ink"]),
            (cur[0], "current streak", span(cur), t["hot"]),
            (best[0], "longest streak", span(best), t["ink"])]
    body = say(24, 38, "Streaks", 18, t["ink"], 700)
    for i, (n, l, s, c) in enumerate(cols):
        x = 24 + i * 130
        if i:
            body += f'<path d="M{x-14} 66V172" stroke="{t["rule"]}" stroke-width="1.5"/>'
        hint = (f"{l.capitalize()}: {many(n, 'day')}" if i else f"{n} {l}") + (f"\n{s}" if s else "")
        unit = f'<tspan font-size="15" font-weight="600" dx="5">{"day" if n == 1 else "days"}</tspan>' if i else ""
        body += f'<rect x="{x-8}" y="66" width="122" height="106" fill="transparent">{tip(hint)}</rect>'
        body += say(x, 112, n, 46, c, 800).replace("</text>", unit + "</text>") + say(x, 141, l, 14, t["ink"], 600) + say(x, 161, s, 13, t["muted"])
    return panel(t, 420, 206, f"{total} contributions, current streak {cur[0]} days, longest streak {best[0]} days", body)


def columns(t, title, items, colour, note, tips):
    """Column chart with a small extruded side on each bar."""
    W, H, base, room = 420, 206, 160, 82
    top = max(n for _, n in items) or 1
    step = (W - 8 - 44) / len(items)
    bw = min(26, step * 0.6)
    peak = max(range(len(items)), key=lambda i: items[i][1])
    body = say(24, 38, title, 18, t["ink"], 700) + say(W - 30, 38, note, 13, t["muted"], 400, "end")
    front, side, cap = colour
    for i, (l, n) in enumerate(items):
        x = 24 + i * step + (step - bw) / 2
        h, y, e = room * n / top, base - room * n / top, 5
        if n:
            body += (f'<path d="M{x+bw:.1f} {y:.1f}l{e} {-e}V{base-e}L{x+bw:.1f} {base}z" fill="{side}"/>'
                     f'<path d="M{x:.1f} {y:.1f}l{e} {-e}h{bw:.1f}l{-e} {e}z" fill="{cap}"/>'
                     f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="{front}"/>')
        body += f'<rect x="{24+i*step:.1f}" y="{base-room-18}" width="{step:.1f}" height="{room+42}" fill="transparent">{tip(tips[i])}</rect>'
        if n:
            body += say(x + bw / 2 + 2, y - 10, n, 13, t["ink"] if i == peak else t["muted"], 700 if i == peak else 500, "middle")
        body += say(x + bw / 2, base + 20, l, 12.5, t["muted"], 500, "middle")
    body += f'<path d="M24 {base}H{W-32}" stroke="{t["muted"]}" stroke-width="1.5"/>'
    return panel(t, W, H, title + ": " + ", ".join(f"{l} {n}" for l, n in items), body)


def languages(t, langs):
    rows = sorted(langs.items(), key=lambda r: (-r[1], r[0]))[:5]
    top = rows[0][1] if rows else 1
    body = say(24, 38, "Top languages", 18, t["ink"], 700) + say(390, 38, "public repositories", 13, t["muted"], 400, "end")
    for i, (l, n) in enumerate(rows):
        y, w, c = 58 + i * 27, 200 * n / top, t["bar3"]
        body += (f'<rect x="20" y="{y-3}" width="376" height="26" fill="transparent">{tip(f"{l}: {n} public {'repository' if n == 1 else 'repositories'}")}</rect>' + say(24, y + 14, l.replace(" Notebook", ""), 14, t["ink"], 600)
                 + f'<path d="M122 {y+17}l4 4h{w:.1f}l-4 -4z" fill="{c[1]}"/><path d="M{122+w:.1f} {y+1}l4 4v16l-4 -4z" fill="{c[1]}"/>'
                 + f'<rect x="122" y="{y+1}" width="{w:.1f}" height="16" fill="{c[0]}"/>' + say(122 + w + 14, y + 14, n, 14, t["ink"], 700))
    return panel(t, 420, 206, "Languages by public repository: " + ", ".join(f"{l} {n}" for l, n in rows), body)


def short(name, limit):
    return name if len(name) <= limit else name[:limit - 1].rstrip("-_. ") + "\u2026"


def cube(x, y, a, e, colours, delay, ghost=False, hint=""):
    """One commit. Every cube takes its turn to hop, so a wave runs along the row."""
    front, side, cap = colours
    line = f' stroke="{front}" stroke-width="1.3"' if ghost else ""
    f1, f2, f3 = ("none",) * 3 if ghost else (front, side, cap)
    return (f'<g class="c" style="animation-delay:{delay:.2f}s">{tip(hint)}<path d="M{x+a:g} {y:g}l{e} {-e}v{a}l{-e} {e}z" fill="{f2}"{line}/>'
            f'<path d="M{x:g} {y:g}l{e} {-e}h{a}l{-e} {e}z" fill="{f3}"{line}/><rect x="{x:g}" y="{y:g}" width="{a}" height="{a}" fill="{f1}"{line}/></g>')


ROWS, CARD_H = 7, 440


def group(recent, rest):
    """Projects that don't fit on their own share one row."""
    name = f"{len(rest)} more projects"
    recent.setdefault("grouped", {})[name] = [f"{n}: {c}" for n, c in rest]
    return [name, sum(c for _, c in rest)]


def commit_cubes(t, recent):
    rows = sorted(recent["commits"], key=lambda r: (-r[1], r[0]))
    room = ROWS - (1 if recent["private"] else 0)
    if len(rows) > room:
        rows = rows[:room - 1] + [group(recent, rows[room - 1:])]
    rows = [(n, c, False) for n, c in rows]
    if recent["private"]:
        rows.append(("Private contributions", recent["private"], True))
    top = max((c for _, c, _ in rows), default=0)
    unit = max(1, -(-top // 21))
    note = "one cube per commit" if unit == 1 else f"one cube = {unit} commits"
    body = ('<style>.c{animation:hop 7s ease-in-out infinite}@keyframes hop{0%,7%,100%{transform:none}3.5%{transform:translateY(-6px)}}'
            '@media(prefers-reduced-motion:reduce){.c{animation:none}}</style>'
            + say(24, 38, "What I've been building", 18, t["ink"], 700) + say(24, 60, f"Last {WINDOW} days, {note}", 13, t["muted"]))
    if not rows:
        body += say(24, 110, "Quiet lately. New commits will show up here.", 14, t["muted"])
    for i, (name, count, private) in enumerate(rows):
        y = 94 + i * 48
        body += mark(about_project(recent, name, count, private), f'<rect x="18" y="{y-16}" width="378" height="46" fill="transparent"/>'
                     + say(24, y, short(name, 34), 13.8, t["ink"], 600) + say(390, y, count, 14.5, t["ink"], 700, "end"))
        colours = t["bar2"] if private else t["bar"]
        for k in range(max(1, round(count / unit))):
            body += cube(24 + k * 17, y + 14, 12, 4, colours, i * 0.35 + k * 0.09, private, about_commit(recent, name, count, private, k, unit))
    return panel(t, 420, CARD_H, f"Last {WINDOW} days: " + ", ".join(f"{n} {c}" for n, c, _ in rows), body)


def about_event(recent, d, what, name):
    if what == "Private work":
        return about_project(recent, name, recent["private"], True)
    count = dict(map(tuple, recent["commits"])).get(name)
    return about_project(recent, name, count, False) if count else f"{name}\n{what} on {WEEKDAYS[d.weekday()]}, {nice(d)}"


def timeline(t, recent, today):
    events = [list(e) for e in recent["events"]]
    if recent["private"] and recent["private_last"]:
        events.append([recent["private_last"], "Private work", f'{recent["private"]} contributions', ""])
    events.sort(key=lambda e: e[0], reverse=True)
    lines, month = [], ""
    for day, what, name, extra in events:
        d = dt.date.fromisoformat(day)
        if f"{d:%Y-%m}" != month:
            month = f"{d:%Y-%m}"
            lines.append(("month", f"{MONTH_NAMES[d.month - 1]} {d.year}"))
        lines.append(("event", d, what, name, extra))
    y, kept = 92, []
    for line in lines:  # keep the newest that fit
        if line[0] == "month" and kept:
            y += 8
        step = 30 if line[0] == "month" else 38
        if y + step > CARD_H - 12:
            break
        kept.append((y, line))
        y += step
    if kept and kept[-1][1][0] == "month":
        kept.pop()
    body = say(24, 38, "Latest activity", 18, t["ink"], 700) + say(24, 60, f"Newest first, updated {nice(today)}", 13, t["muted"])
    if not kept:
        return panel(t, 420, CARD_H, "Latest activity", body + say(24, 110, "Nothing new in the last two months.", 14, t["muted"]))
    ends = [y for y, line in kept if line[0] == "event"]
    body += f'<path d="M36 {ends[0]}V{ends[-1]}" stroke="{t["edge"]}" stroke-width="3"/>'
    glow = "".join(f'<path d="M36 {ends[0]}V{ends[-1]}" pathLength="100" class="r" stroke="{t["hot"]}" stroke-width="3.5" fill="none"/>')
    body = ('<style>.r{stroke-dasharray:12 200;stroke-dashoffset:12;animation:run 6s linear infinite}@keyframes run{to{stroke-dashoffset:-100}}'
            '@media(prefers-reduced-motion:reduce){.r{animation:none;opacity:0}}</style>') + body + glow
    for y, line in kept:
        if line[0] == "month":
            body += say(60, y - 2, line[1], 13, t["muted"], 700)
            continue
        _, d, what, name, extra = line
        front, side, cap = t["bar2"] if what == "Private work" else t["bar3"] + (t["bar3"][0],)
        body += (f'<path d="M43 {y-8}l4 -4v14l-4 4z" fill="{side}"/><path d="M29 {y-8}l4 -4h14l-4 4z" fill="{cap}" opacity=".75"/>'
                 f'<rect x="29" y="{y-8}" width="14" height="14" fill="{front}"/>'
                 + say(60, y - 1, short(name, 33), 13.8, t["ink"], 600) + say(390, y - 1, nice(d), 13, t["muted"], 500, "end")
                 + say(60, y + 16, what + (f", {extra.replace(' Notebook', '')}" if extra else ""), 12.8, t["muted"])
                 + f'<rect x="20" y="{y-16}" width="376" height="37" fill="transparent">{tip(about_event(recent, d, what, name))}</rect>')
    return panel(t, 420, CARD_H, "Latest activity: " + "; ".join(f"{nice(l[1])} {l[2]} {l[3]}" for _, l in kept if l[0] == "event"), body)


# Ways to draw the contribution activity section. Add one here and to WORK and
# it becomes a choice.

def work_rows(recent, limit=7):
    """[name, commits, private, day it started] for the busiest projects."""
    rows = sorted(recent["commits"], key=lambda r: (-r[1], r[0]))
    room = limit - (1 if recent["private"] else 0)
    if len(rows) > room:
        rows = rows[:room - 1] + [group(recent, rows[room - 1:])]
    started = {e[2]: e[0] for e in recent["events"] if e[1] == "Started"}
    rows = [(n, c, False, started.get(n, "")) for n, c in rows]
    return rows + ([("Private work", recent["private"], True, "")] if recent["private"] else [])


def two_lines(name, limit=15):
    """Break a repository name at its dashes so it fits under a drawing."""
    lines = [""]
    for part in re.findall(r"[^-_ ]+[-_ ]?", name) or [name]:
        if lines[-1] and len(lines[-1] + part.rstrip("-_ ")) > limit:
            lines.append("")
        lines[-1] += part
    lines = [short(l.strip(), limit + 1) for l in lines]
    if len(lines) > 2:
        lines = [lines[0], short(lines[1].rstrip("-_") + "\u2026", limit + 1)]
    return lines


def caption_under(t, x, y, name, count, private, hint):
    s = "".join(say(x, y + i * 15, line, 12.5, t["ink"], 600, "middle") for i, line in enumerate(two_lines(name)))
    return mark(hint, s + say(x, y + 15 * len(two_lines(name)) + 2, many(count, "contribution" if private else "commit"), 12.5, t["muted"], 400, "middle"))


def caption_beside(t, x, y, name, count, private, anchor, hint):
    lines = two_lines(name, 22)
    s = "".join(say(x, y + i * 15, line, 12.5, t["ink"], 600, anchor) for i, line in enumerate(lines))
    return mark(hint, s + say(x, y + 15 * len(lines) + 2, many(count, "contribution" if private else "commit"), 12.5, t["muted"], 400, anchor))


def work_panel(t, recent, today, title, text, body):
    rows = work_rows(recent, 99)
    total = sum(c for _, c, p, _ in rows if not p)
    head = (say(VW - 32, 50, total, 44, t["ink"], 800, "end") + say(VW - 32, 74, f"commits in the last {WINDOW} days", 15, t["muted"], 500, "end")
            + (say(VW - 32, 96, f"plus {recent['private']} private contributions", 14, t["bar2"][0], 700, "end") if recent["private"] else ""))
    if not rows:
        body = say(VW / 2, 230, "Quiet lately. New work will show up here.", 17, t["muted"], 500, "middle")
    stamp = say(32, 90, f"Updated {nice(today)}", 13, t["muted"])
    return panel(t, VW, VH, f"Last {WINDOW} days: " + ", ".join(f"{n} {c}" for n, c, *_ in rows), body + head + legend(t, title, text) + stamp, 9)


def cubes(t, recent, today):
    return {"recent-1": (commit_cubes(t, recent), 417, "My recent commits by project, one cube per commit"),
            "recent-2": (timeline(t, recent, today), 417, "Timeline of my latest activity")}


def towers(t, recent, today):
    """A building site: a tower per project, a floor per commit, and a crane still working."""
    rows, rnd, dark = work_rows(recent), random.Random(4), t is THEMES["dark"]
    top, step, base, a, b = max((c for _, c, *_ in rows), default=1), 760 / max(1, len(rows)), 334, 30, 13
    unit = max(1, -(-top // 24))
    floor = min(15, 168 / (top / unit))
    body = f'<path d="M12 {base+6}L430 {base-62}L{VW-22} {base+6}L430 {base+74}z" fill="{t["empty"][2] if dark else "#eef1fd"}"/>'
    busiest = max(range(len(rows)), key=lambda i: (not rows[i][2], rows[i][1]), default=0)
    for i, (name, count, private, _) in enumerate(rows):
        x, h = 50 + step * (i + 0.5), max(1, round(count / unit)) * floor
        c = t["bar2"] if private else t["bar"]
        y, hint = base - h, about_project(recent, name, count, private)
        body += f"<g>{tip(hint)}"
        if private:
            body += (f'<path d="M{x-a:.1f} {y:.1f}L{x:.1f} {y+b:.1f}V{base+b}L{x-a:.1f} {base}zM{x+a:.1f} {y:.1f}L{x:.1f} {y+b:.1f}V{base+b}L{x+a:.1f} {base}zM{x:.1f} {y-b:.1f}l{a} {b}l{-a} {b}l{-a} {-b}z" fill="{t["bg"]}" stroke="{c[0]}" stroke-width="2" stroke-linejoin="round"/>'
                     + "".join(f'<path d="M{x-a:.1f} {base-k*floor:.1f}L{x:.1f} {base+b-k*floor:.1f}L{x+a:.1f} {base-k*floor:.1f}" fill="none" stroke="{c[0]}" stroke-width="1.2"/>' for k in range(1, max(1, round(count / unit)))))
        else:
            body += (f'<path d="M{x-a:.1f} {y:.1f}L{x:.1f} {y+b:.1f}V{base+b}L{x-a:.1f} {base}z" fill="{c[0]}"/><path d="M{x+a:.1f} {y:.1f}L{x:.1f} {y+b:.1f}V{base+b}L{x+a:.1f} {base}z" fill="{c[1]}"/><path d="M{x:.1f} {y-b:.1f}l{a} {b}l{-a} {b}l{-a} {-b}z" fill="{c[2]}"/>')
            for k in range(max(1, round(count / unit))):
                fy = base - k * floor
                body += f'<path d="M{x-a:.1f} {fy:.1f}L{x:.1f} {fy+b:.1f}L{x+a:.1f} {fy:.1f}" fill="none" stroke="{t["bg"]}" stroke-width="1.3"/>'
                for q in (0.2, 0.6):
                    on = f'<animate attributeName="opacity" values="1;.2;1" dur="{rnd.uniform(4, 10):.1f}s" begin="{-rnd.uniform(0, 9):.1f}s" repeatCount="indefinite"/>'
                    wx, wy, ww, wh = x - a + a * q, fy + b * q - floor * 0.72, a * 0.24, floor * 0.42
                    body += f'<path d="M{wx:.1f} {wy:.1f}l{ww:.1f} {ww*b/a:.1f}v{wh:.1f}l{-ww:.1f} {-ww*b/a:.1f}z" fill="{"#fff3cf" if dark else "#ffffff"}">{on if rnd.random() < .4 else ""}</path>'
            for k in range(max(1, round(count / unit))):  # one hover target per floor
                fy = base - k * floor
                body += f'<path d="M{x-a:.1f} {fy:.1f}L{x:.1f} {fy+b:.1f}L{x+a:.1f} {fy:.1f}v{-floor:.1f}L{x:.1f} {fy+b-floor:.1f}L{x-a:.1f} {fy-floor:.1f}z" fill="transparent">{tip(about_commit(recent, name, count, private, k, unit))}</path>'
        body += "</g>" + caption_under(t, x, base + 34, name, count, private, hint)
    if rows:  # the crane stands by the busiest tower and lowers a block onto its neighbour
        rise = lambda i: max(1, round(rows[i][1] / unit)) * floor
        x, y = 50 + step * (busiest + 0.5), base - rise(busiest)
        reach = -1 if x > 430 else 1
        beside = busiest + reach
        mx, my = x + (a + 12) * reach, y - 60
        hx, land = (50 + step * (beside + 0.5), base - rise(beside) - b) if 0 <= beside < len(rows) else (mx + 80 * reach, base - 6)
        body += (f'<g stroke="{t["hot"]}" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M{mx:.1f} {base+2}V{my-10:.1f}M{mx-28*reach:.1f} {my+8:.1f}H{hx+18*reach:.1f}L{mx:.1f} {my-10:.1f}L{mx-28*reach:.1f} {my+8:.1f}"/></g>'
                 f'<rect x="{mx-28*reach-7:.1f}" y="{my+8:.1f}" width="14" height="12" fill="{t["hot"]}"/>'
                 f'<path d="M{hx:.1f} {my+8:.1f}V{my+20:.1f}" stroke="{t["muted"]}" stroke-width="1.6"><animate attributeName="d" values="M{hx:.1f} {my+8:.1f}V{my+20:.1f};M{hx:.1f} {my+8:.1f}V{land-20:.1f};M{hx:.1f} {my+8:.1f}V{land-20:.1f};M{hx:.1f} {my+8:.1f}V{my+20:.1f}" keyTimes="0;.42;.55;1" dur="8s" repeatCount="indefinite"/></path>'
                 f'<g><path d="M{hx-15:.1f} {my+26:.1f}l15 -6l15 6l-15 6z" fill="{t["bar"][2]}"/><path d="M{hx-15:.1f} {my+26:.1f}l15 6v12l-15 -6z" fill="{t["bar"][0]}"/><path d="M{hx+15:.1f} {my+26:.1f}l-15 6v12l15 -6z" fill="{t["bar"][1]}"/>'
                 f'<animateTransform attributeName="transform" type="translate" values="0 0;0 {max(0, land-my-40):.1f};0 {max(0, land-my-40):.1f};0 0" keyTimes="0;.42;.55;1" dur="8s" repeatCount="indefinite"/></g>')
    note = "One floor per commit" if unit == 1 else f"One floor = {unit} commits"
    return {"recent-1": (work_panel(t, recent, today, "What I'm building", note, body), 838, "My recent projects as towers, one floor per commit")}


def rockets(t, recent, today):
    """A launch day: the more commits, the higher the rocket."""
    rows, rnd, dark = work_rows(recent), random.Random(12), t is THEMES["dark"]
    top, step, pad = max((c for _, c, *_ in rows), default=1), 760 / max(1, len(rows)), 348
    body = "".join(f'<circle cx="{rnd.uniform(20, 830):.0f}" cy="{rnd.uniform(90, 320):.0f}" r="{rnd.uniform(.9, 2):.1f}" fill="{t["muted"]}"><animate attributeName="opacity" values=".9;.15;.9" dur="{rnd.uniform(2.5, 7):.1f}s" begin="{-rnd.uniform(0, 6):.1f}s" repeatCount="indefinite"/></circle>' for _ in range(70))
    body += f'<path d="M2 {pad+2}H{VW-12}" stroke="{t["edge"] if dark else t["muted"]}" stroke-width="2.5"/>'
    fire, core = ("#ff9f43", "#ffe08a") if dark else ("#f26a00", "#ffc233")
    for i, (name, count, private, _) in enumerate(rows):
        x, y = 50 + step * (i + 0.5), pad - 52 - 148 * (count / top) ** 0.85
        c = t["bar2"] if private else (t["bar"], t["bar3"] + (t["bar3"][0],))[i % 2]
        g, hint = f"b{i}", about_project(recent, name, count, private)
        body += f"<g>{tip(hint)}"
        look = (f'fill="{t["bg"]}" stroke="{c[0]}" stroke-width="2" stroke-dasharray="4 3"' if private else f'fill="url(#{g})"')
        body += (f'<linearGradient id="{g}"><stop stop-color="{c[2] if len(c) > 2 else c[0]}"/><stop offset=".5" stop-color="{c[0]}"/><stop offset="1" stop-color="{c[1]}"/></linearGradient>'
                 f'<linearGradient id="t{i}" x1="0" x2="0" y1="0" y2="1"><stop stop-color="{fire}" stop-opacity=".75"/><stop offset="1" stop-color="{fire}" stop-opacity="0"/></linearGradient>'
                 f'<path d="M{x-6:.1f} {y+30:.1f}L{x-12:.1f} {pad}H{x+12:.1f}L{x+6:.1f} {y+30:.1f}z" fill="url(#t{i})"/><rect x="{x-20:.1f}" y="{pad-3}" width="40" height="7" fill="{c[1]}"/>'
                 f'<g><path d="M{x-7:.1f} {y+29:.1f}Q{x:.1f} {y+64:.1f} {x+7:.1f} {y+29:.1f}z" fill="{fire}"/><path d="M{x-4:.1f} {y+29:.1f}Q{x:.1f} {y+48:.1f} {x+4:.1f} {y+29:.1f}z" fill="{core}"/><animateTransform attributeName="transform" type="translate" values="0 0;0 3;0 -1;0 0" dur=".5s" repeatCount="indefinite"/></g>'
                 f'<g><path d="M{x-10:.1f} {y+12:.1f}L{x-20:.1f} {y+31:.1f}L{x-9:.1f} {y+27:.1f}zM{x+10:.1f} {y+12:.1f}L{x+20:.1f} {y+31:.1f}L{x+9:.1f} {y+27:.1f}z" fill="{c[1]}"/><path d="M{x:.1f} {y-34:.1f}C{x+13:.1f} {y-20:.1f} {x+13:.1f} {y+12:.1f} {x+9:.1f} {y+29:.1f}H{x-9:.1f}C{x-13:.1f} {y+12:.1f} {x-13:.1f} {y-20:.1f} {x:.1f} {y-34:.1f}z" {look}/>'
                 f'<circle cx="{x:.1f}" cy="{y-6:.1f}" r="4.6" fill="{t["bg"]}" stroke="{t["ink"] if private else "#ffffff"}" stroke-width="1.8"/><animateTransform attributeName="transform" type="translate" values="0 0;0 -4;0 0" dur="{3 + i % 3 * .6:.1f}s" repeatCount="indefinite"/></g>'
                 + "</g>" + caption_under(t, x, pad + 24, name, count, private, hint))
    return {"recent-1": (work_panel(t, recent, today, "Launch day", "More commits fly higher", body), 838, "My recent projects as rockets, higher for more commits")}


def constellations(t, recent, today):
    """A night sky where each project is a constellation with a star per commit."""
    rows, dark = work_rows(recent, 8), t is THEMES["dark"]
    top = max((c for _, c, *_ in rows), default=1)
    unit, cols = max(1, -(-top // 22)), max(1, -(-len(rows) // 2)) if len(rows) > 3 else max(1, len(rows))
    wide, tall, rnd = 796 / cols, 152, random.Random(21)
    body = "".join(f'<circle cx="{rnd.uniform(16, 834):.0f}" cy="{rnd.uniform(92, 400):.0f}" r="{rnd.uniform(.6, 1.3):.1f}" fill="{t["muted"]}" opacity="{rnd.uniform(.25, .7):.2f}"/>' for _ in range(110))
    for i, (name, count, private, started) in enumerate(rows):
        r, c = divmod(i, cols)
        cx, cy = 28 + wide * (c + 0.5), 156 + r * tall
        dice, stars = random.Random(name), []
        need, gap, tries = max(1, round(count / unit)), 22.0, 0
        if need == 1:
            stars = [(0, 0)]
        while len(stars) < need:
            p = (dice.uniform(-1, 1) * min(80, wide * 0.42), dice.uniform(-1, 1) * 40)
            tries += 1
            if tries % 60 == 0:
                gap *= 0.9
            if all(math.hypot(p[0] - q[0], p[1] - q[1]) > gap for q in stars):
                stars.append(p)
        hue, hint = t["bar2"][0] if private else t["bar"][0], about_project(recent, name, count, private)
        joined, loose, links = [stars[0]], stars[1:], ""
        while loose:  # always add the nearest star next, so the lines stay short
            p, q = min(((a, b) for a in loose for b in joined), key=lambda ab: math.hypot(ab[0][0] - ab[1][0], ab[0][1] - ab[1][1]))
            links += f"M{cx+p[0]:.1f} {cy+p[1]:.1f}L{cx+q[0]:.1f} {cy+q[1]:.1f}"
            joined.append(p)
            loose.remove(p)
        body += f'<path d="{links}" stroke="{hue}" stroke-width="1.4" fill="none" opacity=".7"{" stroke-dasharray=\"3 4\"" if private else ""}>{tip(hint)}</path>'
        for k, (x, y) in enumerate(sorted(stars)):  # left to right, oldest commit first
            s = dice.uniform(3.6, 5.6)
            body += (f'<circle cx="{cx+x:.1f}" cy="{cy+y:.1f}" r="{s:.1f}" fill="{t["bg"] if private else t["ink"] if dark else hue}" stroke="{hue}" stroke-width="{2 if private else 1.2}">{tip(about_commit(recent, name, count, private, k, unit))}'
                     f'<animate attributeName="r" values="{s:.1f};{s*.55:.1f};{s:.1f}" dur="{dice.uniform(2.6, 5.5):.1f}s" begin="{-dice.uniform(0, 5):.1f}s" repeatCount="indefinite"/></circle>')
        extra = f"{count} {'contributions' if private else 'commit' if count == 1 else 'commits'}" + (f", started {nice(dt.date.fromisoformat(started))}" if started else "")
        body += mark(hint, say(cx, cy + 62, short(name, int(wide / 8.3)), 13.2, t["ink"], 700, "middle") + say(cx, cy + 79, extra, 12.3, t["muted"], 400, "middle"))
    body += (f'<g opacity="0"><path d="M0 0L-64 -22" stroke="{t["hot"]}" stroke-width="2.6" stroke-linecap="round"/><animateMotion dur="9s" repeatCount="indefinite" path="M60 100L700 330" keyPoints="0;1;1" keyTimes="0;.13;1" calcMode="linear"/>'
             f'<animate attributeName="opacity" values="0;1;0;0" keyTimes="0;.03;.13;1" dur="9s" repeatCount="indefinite"/></g>')
    return {"recent-1": (work_panel(t, recent, today, "My night sky", "One star per commit" if unit == 1 else f"One star = {unit} commits", body), 838, "My recent projects as constellations, one star per commit")}


def metro(t, recent, today):
    """A metro map: each project leaves the main line on the day it started."""
    rows, dark = work_rows(recent), t is THEMES["dark"]
    x0, x1, y0, gap, e = 44, 560, 136, 39, 5
    begin = today - dt.timedelta(days=WINDOW)
    X = lambda d: x0 + (x1 - x0) * max(0, min(1, (d - begin).days / WINDOW))
    hues = [t["bar"][:2], t["bar3"], ("#ffb84d", "#a8691a") if dark else ("#e07b00", "#8a4700"), ("#ff8fb1", "#a34868") if dark else ("#d6247a", "#7d0d43"), ("#7fd1ff", "#3b7fa8") if dark else ("#0b84c6", "#064b73"), ("#c5e86c", "#76913a") if dark else ("#5b8c00", "#365400")]
    known = sorted([r for r in rows if not r[2]], key=lambda r: r[3] or "0", reverse=True)
    rows = known + [r for r in rows if r[2]]
    lines = trains = stops = labels = ""
    for w in range(0, WINDOW + 1, 15):
        d = begin + dt.timedelta(days=w)
        lines += f'<path d="M{X(d):.1f} {y0-16}V{y0+gap*len(rows)+14}" stroke="{t["rule"]}" stroke-width="1" stroke-dasharray="2 5"/>' + say(X(d), y0 - 22, nice(d), 12, t["muted"], 500, "middle")
    trunk = f"M{x0} {y0}H{x1}"
    for i, (name, count, private, started) in enumerate(rows):
        y = y0 + gap * (i + 1)
        sx = X(dt.date.fromisoformat(started)) if started else x0 + 6
        sx = min(sx, x1 - 74)
        c = t["bar2"][:2] if private else hues[i % len(hues)]
        path = f"M{sx:.1f} {y0}C{sx+30:.1f} {y0} {sx+8:.1f} {y} {sx+44:.1f} {y}H{x1}"
        dash = ' stroke-dasharray="9 7"' if private else ""
        hint = about_project(recent, name, count, private)
        lines += mark(hint, f'<path d="{path}" transform="translate(0 {e})" stroke="{c[1]}" stroke-width="7" fill="none"{dash}/><path d="{path}" stroke="{c[0]}" stroke-width="7" fill="none"{dash}/>')
        stops += "".join(f'<circle cx="{px:.1f}" cy="{py}" r="7" fill="{t["bg"]}" stroke="{t["ink"]}" stroke-width="3"/>' for px, py in ((sx, y0), (x1, y)))
        n_trains, secs = min(4, 1 + count // 5), 15 - min(8, count * 0.5)
        for k in range(n_trains):
            trains += (f'<g>{tip(hint)}<path d="M-13 -6h26v9h-26z" fill="{t["ink"]}"/><path d="M-13 3h26v4h-26z" fill="{c[1]}"/><path d="M-9 -3.5h5v4h-5zM-1.500 -3.500h5v4h-5zM6 -3.500h5v4h-5z" fill="{c[0]}"/>'
                       f'<animateMotion dur="{secs:.1f}s" begin="{-secs * k / n_trains - i * 1.3:.1f}s" repeatCount="indefinite" rotate="auto" path="{path}"/></g>')
        labels += mark(hint, say(x1 + 20, y - 1, short(name, 32), 13.6, t["ink"], 700) + say(x1 + 20, y + 15, f"{count} {'contributions' if private else 'commit' if count == 1 else 'commits'}" + (f", since {nice(dt.date.fromisoformat(started))}" if started else ""), 12.4, t["muted"]))
    lines += f'<path d="{trunk}" transform="translate(0 {e})" stroke="{t["edge"] if dark else "#6b7396"}" stroke-width="9"/><path d="{trunk}" stroke="{t["ink"]}" stroke-width="9"/>'
    return {"recent-1": (work_panel(t, recent, today, "My metro map", "Busier lines run more trains", lines + stops + trains + labels), 838, "My recent projects as metro lines, branching off on the day they started")}


def synapses(t, recent, today):
    """My brain in the middle, sending one signal per commit to each project."""
    rows, dark = work_rows(recent), t is THEMES["dark"]
    m = json.loads((ROOT / "engine" / "brain.json").read_text())
    top, cx, cy, s = max((c for _, c, *_ in rows), default=1), 424, 232, 2.15
    tones = ("#4c62b8", "#6a8fee", "#9dc0ff", "#e8efff") if dark else ("#8fa2f5", "#4a63f0", "#2437c8", "#0b0e24")
    brain_art = (f'<g transform="translate({cx-46*s} {cy-35*s}) scale({s})" fill="none" stroke-linecap="round" stroke-dasharray="0 1">'
                 + "".join(f'<path d="{d}" stroke="{c}" stroke-width="{w}"/>' for d, c, w in zip(m["dark" if dark else "light"], tones, (0.4, 0.6, 0.8, 1))) + "</g>")
    edges = nodes = sparks = ""
    for i, (name, count, private, _) in enumerate(rows):
        a = 2 * math.pi * (i + 0.5) / len(rows) - math.pi / 2 + (0.12 if len(rows) % 2 else 0)
        x, y = cx + 318 * math.cos(a), cy + 116 * math.sin(a) - 4
        sx, sy = cx + 84 * math.cos(a), cy + 56 * math.sin(a)
        bend = 26 * (1 if i % 2 else -1)
        path = f"M{sx:.1f} {sy:.1f}Q{(sx+x)/2 - math.sin(a)*bend:.1f} {(sy+y)/2 + math.cos(a)*bend:.1f} {x:.1f} {y:.1f}"
        c, r = t["bar2"] if private else t["bar3"] + (t["bar3"][0],), 11 + 15 * (count / top) ** 0.5
        hint = about_project(recent, name, count, private)
        edges += f'<path d="{path}" stroke="{c[0]}" stroke-width="{1.6 + 3.4 * (count / top):.1f}" fill="none" opacity=".5"{" stroke-dasharray=\"6 5\"" if private else ""}>{tip(hint)}</path>'
        n = min(count, 14)
        sparks += "".join(f'<circle r="4" fill="{t["hot"] if not private else c[0]}" stroke="{t["bg"]}" stroke-width="1.2">{tip(about_commit(recent, name, count, private, k, 1 if n == count else 2))}<animateMotion dur="6s" begin="{-6 * k / n - i * .4:.2f}s" repeatCount="indefinite" path="{path}"/></circle>' for k in range(n))
        nodes += (f'<radialGradient id="n{i}" cx=".35" cy=".3" r=".8"><stop stop-color="{"#ffffff" if dark else c[0]}"/><stop offset=".5" stop-color="{c[0]}"/><stop offset="1" stop-color="{c[1]}"/></radialGradient>'
                  + mark(hint, f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{t["bg"]}" stroke="{c[0]}" stroke-width="2.5" stroke-dasharray="5 4"/>' if private else f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="url(#n{i})"/>')
                  + (caption_under(t, x, y + r + 16, name, count, private, hint) if math.sin(a) > -0.5 else caption_beside(t, x + (r + 9) * (1 if x > cx else -1), y - 8, name, count, private, "start" if x > cx else "end", hint)))
    return {"recent-1": (work_panel(t, recent, today, "What's on my mind", "One signal per commit", edges + sparks + brain_art + nodes), 838, "My brain sending signals to my recent projects, one per commit")}


WORK = {"cubes": cubes, "towers": towers, "rockets": rockets, "constellations": constellations, "metro": metro, "synapses": synapses}


def project_card(t, title, text, tags):
    W, H = 420, 176
    lines = textwrap.wrap(text, 50)
    if len(lines) > 3:
        lines = lines[:3]
        lines[2] = lines[2][:47].rstrip(" ,.") + "..."
    body = say(24, 40, title, 17.5, t["ink"], 700)
    for i, line in enumerate(lines):
        body += say(24, 66 + i * 20, line, 13.8, t["muted"])
    x, (fill, edge, ink) = 24, t["chip"]
    for tag in tags:
        w = round(len(tag) * 7.6 + 20)
        if x + w > W - 24:
            break
        body += (f'<rect x="{x}" y="{H-50}" width="{w}" height="24" fill="{fill}" stroke="{edge}"/>'
                 + say(x + w / 2, H - 33.5, tag, 12.5, ink, 600, "middle"))
        x += w + 8
    body += f'<path d="M{W-44} 38l10 -10M{W-42} 28h8v8" stroke="{t["link"]}" stroke-width="2.4" fill="none"/>'
    return panel(t, W, H, f"{title}: {text}", body)


# ------------------------------------------------------ header, projects

def stop(message):
    print("::error title=profile.json::" + message)
    raise SystemExit(1)


def hover(text):
    """The same hover text, as an attribute in README.md."""
    return ' title="' + esc(text).replace('"', "&quot;").replace("\n", "&#10;") + '"' if text else ""


def picture(name, width, alt, text=""):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg">'
            f'<img src="./assets/{name}-light.svg" width="{width}" alt="{esc(alt)}"{hover(text)}></picture>')


# ------------------------------------------------------------- windows
#
# GitHub shows a graph as one flat picture, and a picture can only have one hover text. So a graph
# goes on the page as many small windows onto the same drawing, side by side without a gap, and
# every window has a hover text of its own. Together they look exactly like the one picture.
# <sub> is there because GitHub gives it no line height, which lets the rows touch.
# Phones have nothing to hover with, and zooming in there shows thin lines between the windows. So on
# a phone or tablet every window becomes an empty picture without height, and one whole picture
# in front of them, which is the empty one on a computer, shows the graph instead.

PAGE, WIDE = 846, 840  # a README is 846 pixels wide on GitHub, and a graph fills 840 of them
GRIDS = [(12, 24), (14, 26), (15, 30), (20, 30), (20, 36), (24, 40), (28, 44), (30, 54), (35, 60), (42, 72)]  # window sizes in whole pixels, finest first
SPANS = (35, 20, 10, 6, 4, 3, 2, 1)  # how many columns one window may cover, besides a full row
WINDOWS_MOVING = int(os.environ.get("MOVING", 60))
README_LIMIT = 430_000  # GitHub cuts a README off at 500 KiB


def arc_points(x, y, rx, ry, tilt, large, sweep, nx, ny):
    """The points along an arc of an ellipse, end included."""
    rx, ry, c, s = abs(rx), abs(ry), math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    if not rx or not ry or (x, y) == (nx, ny):
        return [(nx, ny)]
    ax, ay = (c * (x - nx) + s * (y - ny)) / 2, (c * (y - ny) - s * (x - nx)) / 2
    grow = max(1, math.sqrt((ax / rx) ** 2 + (ay / ry) ** 2))
    rx, ry = rx * grow, ry * grow
    k = math.sqrt(max(0, 1 / ((ax / rx) ** 2 + (ay / ry) ** 2) - 1)) * (1 if large != sweep else -1)
    ux, uy = k * rx * ay / ry, -k * ry * ax / rx
    a, b = math.atan2((ay - uy) / ry, (ax - ux) / rx), math.atan2((-ay - uy) / ry, (-ax - ux) / rx)
    turn = (b - a) % (2 * math.pi) - (0 if sweep else 2 * math.pi)
    cx, cy, steps = c * ux - s * uy + (x + nx) / 2, s * ux + c * uy + (y + ny) / 2, max(2, int(abs(turn) * max(rx, ry) / 9), int(abs(turn) * 4))
    ring = [(rx * math.cos(a + turn * i / steps), ry * math.sin(a + turn * i / steps)) for i in range(1, steps)]
    return [(cx + c * px - s * py, cy + s * px + c * py) for px, py in ring] + [(nx, ny)]


def outline(d):
    """The points along a path."""
    pts, x, y, x0, y0, cmd, arc = [], 0.0, 0.0, 0.0, 0.0, "", None
    last = (0.0, 0.0)
    tokens, at = [], 0
    while at < len(d):
        flag = len(tokens) and arc is not None and arc % 7 in (3, 4)  # the two flags of an arc may be glued to what follows
        found = re.compile(r"[\s,]*([01])" if flag else r"[\s,]*([A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)").match(d, at)
        if not found:
            break
        tokens.append(found[1])
        at = found.end()
        arc = (0 if found[1] in "Aa" else None) if found[1].isalpha() else arc + 1 if arc is not None else None
    i, need = 0, {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd, i = tokens[i], i + 1
        kind, rel = cmd.upper(), cmd.islower()
        v = [float(n) for n in tokens[i:i + need[kind]]]
        i += need[kind]
        bx, by = (x, y) if rel else (0, 0)
        if kind == "Z":
            nx, ny, bend = x0, y0, []
        elif kind == "H":
            nx, ny, bend = v[0] + bx, y, []
        elif kind == "V":
            nx, ny, bend = x, v[0] + by, []
        else:
            nx, ny = v[-2] + bx, v[-1] + by
            bend = [(v[k] + bx, v[k + 1] + by) for k in range(0, len(v) - 2, 2)] if kind in "CSQ" else []
            if kind in "ST":  # a smooth join mirrors the bend before it
                bend = [(2 * x - last[0], 2 * y - last[1])] + bend
        if kind == "M":
            x0, y0 = nx, ny
            pts.append((nx, ny))
            cmd = "l" if rel else "L"
        elif kind == "A":
            pts += arc_points(x, y, *v[:5], nx, ny)
        else:
            nodes = [(x, y)] + bend + [(nx, ny)]
            steps = max(1, int(sum(math.dist(p, q) for p, q in zip(nodes, nodes[1:])) / 9))
            for k in range(1, steps + 1):
                row, u = nodes, k / steps
                while len(row) > 1:
                    row = [(p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u) for p, q in zip(row, row[1:])]
                pts.append(row[0])
        last, x, y = bend[-1] if bend else (nx, ny), nx, ny
    return pts


def shapes_of(root, visit):
    """Walk a drawing and report every shape: visit(element, hover text, is it carried along a path, boxes, points)."""
    def walk(el, text, dx, dy, scale, ride):
        tag, get = el.tag.split("}")[-1], lambda k: float(el.get(k) or 0)
        if tag in ("title", "style", "defs", "linearGradient", "radialGradient") or tag.startswith("animate"):
            return
        text = text or next((k.text for k in el if k.tag.endswith("}title")), None)
        ride = ride or next((outline(k.get("path") or "") for k in el if k.tag.endswith("}animateMotion")), None)
        for name, args in re.findall(r"(\w+)\(([^)]*)\)", el.get("transform") or ""):
            v = [float(n) for n in re.findall(r"-?[\d.]+", args)]
            if name == "translate":
                dx, dy = dx + v[0] * scale, dy + (v[1] if len(v) > 1 else 0) * scale
            elif name == "scale":
                scale *= v[0]
        box, pts = None, []
        if tag == "circle" or tag == "ellipse":
            rx, ry = get("r") or get("rx"), get("r") or get("ry")
            box = (get("cx") - rx, get("cy") - ry, get("cx") + rx, get("cy") + ry)
        elif tag == "rect":
            box = (get("x"), get("y"), get("x") + get("width"), get("y") + get("height"))
        elif tag == "line":
            ys = [get("y1"), get("y2")] + [float(v) for k in el if k.get("attributeName") in ("y1", "y2") for v in k.get("values").split(";")]
            box = (min(get("x1"), get("x2")), min(ys), max(get("x1"), get("x2")), max(ys))
        elif tag == "text":
            size, wide = get("font-size"), len("".join(el.itertext())) * get("font-size") * 0.56
            left = get("x") + get("dx") - wide * {"middle": 0.5, "end": 1}.get(el.get("text-anchor"), 0)
            box = (left, get("y") - size * 0.9, left + wide, get("y") + size * 0.3)
        elif tag == "use":  # the flowers of the garden
            box = (-11, -11, 11, 11)
        elif tag == "path":
            pts = outline(el.get("d") or "")
            shapes = next((k.get("values") for k in el if k.get("attributeName") == "d"), None)
            if shapes:  # it changes shape: take the room of all its shapes
                pts = [p for shape in shapes.split(";") for p in outline(shape)]
                box, pts = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)), []
            elif pts and el.get("fill") != "none":
                box, pts = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)), []
        if box or pts:
            visit(el, text, ride, [tuple(v * scale + (dx, dy)[i % 2] for i, v in enumerate(box))] if box else [], [(x * scale + dx, y * scale + dy) for x, y in pts])
        for kid in el:
            walk(kid, text, dx, dy, scale, ride)

    walk(root, None, 0, 0, 1, None)


def marks_of(svg):
    """Everything in a drawing that has a hover text and stays in its place: [text, boxes, points]."""
    marks = {}

    def visit(el, text, ride, boxes, points):
        if text and not ride:
            b, p = marks.setdefault(text, ([], []))
            b += boxes
            p += points

    shapes_of(ElementTree.fromstring(svg), visit)
    return [(text, *shapes) for text, shapes in marks.items()]


def parts_of(svg):
    """The drawing taken apart: [element, the boxes it can appear in (none: always needed), does it move]."""
    parts = []
    animated = set(re.findall(r"\.(\w+)\{[^}]*animation:", svg))
    for el in ElementTree.fromstring(svg):
        spots = []

        def visit(shape, text, ride, boxes, points):
            line = float(shape.get("stroke-width") or 0) / 2 + (14 if shape.tag.endswith("}text") else 1.5)  # text is wider in some fonts
            for a, b, c, d in boxes + [(x, y, x, y) for x, y in points]:
                for x, y in ride or [(0, 0)]:
                    reach = max(abs(v) for v in (a, b, c, d)) if ride else 0  # it may turn on its way
                    spots.append((x - reach - line, y - reach - line, x + reach + line, y + reach + line) if ride else (a - line, b - line, c + line, d + line))

        shapes_of(el, visit)
        text = ElementTree.tostring(el, encoding="unicode")
        for values in re.findall(r'type="translate" values="([^"]*)"', text) + re.findall(r'values="([^"]*)"[^>]* type="translate"', text):  # it slides
            steps = [[float(v) for v in step.split()] for step in values.split(";")]
            left, up, right, down = min(0, *(v[0] for v in steps)), min(0, *(v[1] for v in steps)), max(0, *(v[0] for v in steps)), max(0, *(v[1] for v in steps))
            spots = [(a + left, b + up, c + right, d + down) for a, b, c, d in spots]
        turn = re.search(r"rotate\([-\d.]+[ ,]([-\d.]+)[ ,]([-\d.]+)\)", text) or re.search(r'type="rotate" values="\S+ (\S+) ([^;"\s]+)', text)
        if turn and spots:  # it turns round a point
            x, y = float(turn[1]), float(turn[2])
            r = max(math.hypot(max(abs(a - x), abs(c - x)), max(abs(b - y), abs(d - y))) for a, b, c, d in spots)
            spots = [(x - r, y - r, x + r, y + r)]
        clip = re.search(r'clip-path="url\(#(\w+)\)"', text)
        room = clip and re.search(rf'<clipPath id="{clip[1]}"><rect x="([-\d.]+)" y="([-\d.]+)" width="([-\d.]+)" height="([-\d.]+)"', svg)
        if room:
            x, y, w, h = map(float, room.groups())
            spots = [(max(a, x), max(b, y), min(c, x + w), min(d, y + h)) for a, b, c, d in spots if a < x + w and c > x and b < y + h and d > y] or spots
        moves = any("animate" in e.tag or e.get("class") in animated for e in el.iter())
        pad = 12 if moves else 0
        parts.append((el, [(a - pad, b - pad, c + pad, d + pad) for a, b, c, d in spots], moves))
    return parts


def plan_windows(svg, months, most, rest=""):
    """Decide which hover text belongs to which part of a drawing. Returns the size of a window and [row][start, span, text]."""
    width, height = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups())
    projects = {text.split("\n")[0]: text for text, *_ in marks_of(svg) if not re.search(r"\nCommit \d", text)}
    real, quiet = {}, {}
    for text, boxes, points in marks_of(svg):
        empty = re.match(r"No contributions on \w+, (\w+) \d+, (\d+)$", text)
        if empty:  # the floor of the skyline tells you about its month
            text, group = months.get((empty[1], empty[2])), quiet
        else:
            text, group = projects.get(text.split("\n")[0], text), real
        if text:
            b, p = group.setdefault(text, ([], []))
            b += boxes
            p += points
    if not real:
        return None
    centre = {}
    for text, (boxes, points) in real.items():
        spots = [((a + c) / 2, (b + d) / 2) for a, b, c, d in boxes] or points
        big = max(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), default=None)
        centre[text] = ((big[0] + big[2]) / 2, (big[1] + big[3]) / 2) if big else spots[len(spots) // 2]

    def covers(group, x, y, pad):
        found = None
        for text, (boxes, points) in group.items():  # the one drawn last is on top
            if any(a - pad <= x <= c + pad and b - pad <= y <= d + pad for a, b, c, d in boxes) or any(abs(x - q[0]) < 9 and abs(y - q[1]) < 9 for q in points):
                found = text
        return found

    for across, down in GRIDS:
        unit = width / WIDE
        cols, w, h, plan = WIDE // across, across * unit, down * unit, []
        rows = math.ceil(height / h)
        for r in range(rows):
            line = []
            for c in range(cols):
                here = [t for t, (x, y) in centre.items() if c * w <= x < (c + 1) * w and r * h <= y < (r + 1) * h]
                spots = [((c + i) * w, (r + j) * h) for i in (0.2, 0.5, 0.8) for j in (0.2, 0.5, 0.8)]
                seen = [t for t in (covers(real, x, y, 2) for x, y in spots) if t]
                best = max(seen, key=seen.count, default=None)
                if best and best not in here and seen.count(best) >= (5 if here else 2):
                    here.append(best)
                if not here:
                    seen = [t for t in (covers(quiet, x, y, 0) for x, y in spots[::4]) if t]
                    here = seen[:1]
                text = "\n\n".join(here) if len(here) < 3 else "\n".join(t.split("\n")[0] for t in here[:12]) + (f"\nand {len(here) - 12} more" if len(here) > 12 else "")
                text = text or rest  # no silent areas: the background tells you about the whole graph
                if line and line[-1][2] == text:
                    line[-1][1] += 1
                else:
                    line.append([c, 1, text])
            cut = []
            for start, span, text in line:
                while span:
                    k = next(k for k in (cols, *SPANS) if k <= span)
                    cut.append((start, k, text))
                    start, span = start + k, span - k
            plan.append(cut)
        if sum(map(len, plan)) <= most:
            break
    return w, h, across, plan


ASSETS = "./assets/"
FLAT = "./assets/flat.svg"  # the empty picture: as wide as you like, but without height
TOUCH, MOUSE = "(hover:none),(max-width:767px)", "(hover:hover) and (min-width:767.01px)"
PHONES = True  # does GitHub let a picture depend on the screen?


def windows_allowed():
    """Ask GitHub to render a sample, and only use windows if everything they need comes back untouched."""
    global ASSETS, PHONES
    raw = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{os.environ.get('GITHUB_REF_NAME') or 'main'}/assets/"
    for base in (raw, ASSETS):
        sample = base + "activity-dark.svg#w7"
        text = (f'<div>\n<sub>\n<p align="center"><picture><source media="{TOUCH}" srcset="{FLAT}"><source media="{MOUSE}" srcset="{FLAT}">'
                f'<source media="(prefers-color-scheme: dark)" srcset="{sample}">'
                f'<img src="{sample}" align="absmiddle" width="1.25%" title="one&#10;two"></picture></p>\n</sub>\n</div>')
        req = urllib.request.Request("https://api.github.com/markdown", json.dumps({"text": text, "mode": "gfm", "context": os.environ["GITHUB_REPOSITORY"]}).encode(),
                                     {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json", "User-Agent": "profile-activity"})
        with urllib.request.urlopen(req, timeout=30) as res:
            html = res.read().decode()
        missing = [part for part in (f'srcset="{sample}"', f'src="{sample}"', 'width="1.25%"', 'title="one', "<sub>") if part not in html.replace("\n", "")]
        if not missing:
            ASSETS = base
            PHONES = all(part in html for part in (f'media="{TOUCH}"', f'media="{MOUSE}"', "flat.svg"))
            if not PHONES:
                print("::notice title=Phones::GitHub changed the part for phones, so they get the same pieces as computers. It returned: " + html[:900].replace("\n", " "))
            return True
        print("::notice title=Hover::GitHub changed " + ", ".join(missing) + ". It returned: " + html[:900].replace("\n", " "))
    print("::warning title=Hover::GitHub does not allow the hover windows, so the graphs stay whole pictures.")
    return False


def trimmed(el, spots):
    """An element as text. The dotted brain has thousands of dots, so it only keeps the rows of dots that can be seen."""
    text = ElementTree.tostring(el, encoding="unicode")
    place = re.search(r"translate\(([-\d.]+)[ ,]([-\d.]+)\)(?: scale\(([\d.]+)\))?", el.get("transform") or "")
    if el.get("stroke-dasharray") != "0 1" or not place:
        return text
    dx, dy, scale = float(place[1]), float(place[2]), float(place[3] or 1)

    def keep(found):
        out = ""
        for run in re.findall(r"M[^M]+", found[1]):
            x, y, *rest = [float(n) for n in re.findall(r"-?[\d.]+", run)]
            x, y, long = x * scale + dx, y * scale + dy, (rest[0] if rest else 0) * scale
            if any(x - 3 < c and x + long + 3 > a and y - 3 < d and y + 3 > b for a, b, c, d in spots):
                out += run
        return f' d="{out}"'

    return re.sub(r' d="([^"]*)"', keep, text)


def windowed(name, width, alt, svgs, months, rest, most=WINDOWS_MOVING):
    """The files and the README html that show a drawing through windows, or None if everything in it moves."""
    moving = "<animate" in svgs["dark"] or "animation:" in svgs["dark"]
    plan = plan_windows(svgs["dark"], months, most if moving else 260, rest)
    if not plan:
        return None
    w, h, across, lines = plan
    files, n, groups, html = {}, 0, {}, []
    tall = h * 1.0001  # a hair more, so rounding never leaves a gap between two rows
    parts = {theme: parts_of(svg) for theme, svg in svgs.items()}
    stamp = hashlib.sha1("".join(svgs.values()).encode()).hexdigest()[:6]  # a new name for a new drawing, so nothing stale is shown
    meets = lambda boxes, b: not boxes or any(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3] for a in boxes)
    touch, mouse = (f'<source media="{media}" srcset="{FLAT}">' if PHONES else "" for media in (TOUCH, MOUSE))
    align = ' align="absmiddle"' if PHONES else ""  # keeps the lines of empty pictures from taking up room
    if PHONES:
        (OUT / "flat.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10000 1"/>\n', encoding="utf-8")
        whole = picture(name, f"{math.ceil(WIDE / PAGE * 1e6) / 1e4}%", alt, rest)
        html.append(whole.replace("<picture>", "<picture>" + mouse).replace("<img ", f"<img{align} "))
    for r, line in enumerate(lines):
        out = ""
        for start, span, text in line:
            spot = (start * w, r * h, (start + span) * w, (r + 1) * h)
            alive = any(moves and meets(area, spot) for _, area, moves in parts["dark"])
            group = f"{span}{'m' if alive else ''}"
            groups.setdefault(group, (span, []))[1].append((n, spot))
            dark, light = (f"{ASSETS}{name}-{stamp}-{group}-{t}.svg#w{n}" for t in ("dark", "light"))
            out += (f'<picture>{touch}<source media="(prefers-color-scheme: dark)" srcset="{dark}">'
                    f'<img src="{light}"{align} width="{math.ceil(span * across / PAGE * 1e6) / 1e4}%" alt=""{hover(text)}></picture>')
            n += 1
        html.append(out)
    for theme, pieces in parts.items():
        for group, (span, spots) in groups.items():  # Safari wants a file to have the shape of its windows, so one file per shape
            body = "".join(trimmed(el, [spot for _, spot in spots]) for el, area, _ in pieces if any(meets(area, spot) for _, spot in spots))
            body = re.sub(r"<title>[^<]*</title>", "", body.replace(' xmlns="http://www.w3.org/2000/svg"', ""))
            views = "".join(f'<view id="w{i}" viewBox="{x:.4f} {y:.4f} {span*w:.6f} {tall:.6f}" preserveAspectRatio="xMidYMid slice"/>' for i, (x, y, *_) in spots)
            files[f"{name}-{stamp}-{group}-{theme}.svg"] = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {span*w:.6f} {tall:.6f}" preserveAspectRatio="xMidYMid slice" font-family="{esc(FONT)}">{body}{views}</svg>\n'
    return files, f'<div>\n<sub>\n<p align="center">\n' + "<br>\n".join(html) + f"\n</p>\n</sub>\n</div>"


def month_labels(cells, year_months):
    """A row of small labels under a graph. Hover one for that month's details."""
    out = [f"<kbd{hover(about_month(cells, y, m))}>{MONTHS[m - 1]}</kbd>" for y, m in year_months]
    return '<p align="center">\n  ' + "\n  ".join(out) + "\n</p>"


def project_labels(recent):
    rows = sorted(recent["commits"], key=lambda r: (-r[1], r[0]))[:10]
    out = []
    for name, count in rows:
        url, label = recent.get("info", {}).get(name, {}).get("url", ""), f"{esc(short(name, 26))} <b>{count}</b>"
        text = hover(about_project(recent, name, count, False))
        out.append(f'<a href="{esc(url)}"{text}><kbd>{label}</kbd></a>' if url else f"<kbd{text}>{label}</kbd>")
    if recent["private"]:
        out.append(f'<kbd{hover(about_project(recent, "", recent["private"], True))}>Private work <b>{recent["private"]}</b></kbd>')
    return '<p align="center">\n  ' + "\n  ".join(out) + "\n</p>" if out else ""


def project_table(recent):
    """Every recent project with its numbers."""
    rows = []
    for name, count in sorted(recent["commits"], key=lambda r: (-r[1], r[0])):
        info, days, began = recent.get("info", {}).get(name, {}), commit_days(recent, name), started_on(recent, name)
        title = f'<a href="{esc(info["url"])}">{esc(name)}</a>' if info.get("url") else esc(name)
        rows.append([title, str(count), nice(began) if began else "Earlier", nice(days[-1]) if days else "", esc(info.get("language", ""))])
    if recent["private"]:
        last = recent.get("private_last")
        rows.append(["Private work", many(recent["private"], "contribution"), "", nice(dt.date.fromisoformat(last)) if last else "", ""])
    return table(["Project", "Commits", "Started", "Last commit", "Language"], rows)


def day_table(days, today):
    """What happened on each recent day, newest first."""
    rows = []
    for i in range(WINDOW + 1):
        d = today - dt.timedelta(days=i)
        n = days.get(d, 0)
        if n:
            rows.append([f"{WEEKDAYS[d.weekday()][:3]}, {nice(d)}", str(n), "<br>".join(esc(l) for l in about_day(d, n).split("\n")[1:])])
    return table(["Day", "Total", "What I did"], rows)


def table(head, rows):
    line = lambda tag, cells: "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>"
    return "<table>\n" + line("th", head) + "\n" + "\n".join(line("td", r) for r in rows) + "\n</table>" if rows else ""


def fold(title, note, body):
    return f"\n<details>\n<summary><b>{title}</b>, {note}</summary>\n<br>\n{body}\n</details>\n" if body else ""


def fill(readme, name, html):
    """Replace what sits between <!-- NAME:START --> and <!-- NAME:END -->."""
    a, b = f"<!-- {name}:START -->", f"<!-- {name}:END -->"
    if a not in readme or b not in readme:
        stop(f"README.md is missing the {a} or {b} line, so that part can't be updated.")
    return readme[:readme.index(a) + len(a)] + "\n" + html + "\n" + readme[readme.index(b):]


def remember(raw, key, value):
    """Change one setting in profile.json and leave the rest of the file as it was typed."""
    new, found = re.subn(rf'("{key}"\s*:\s*")[^"]*(")', lambda m: m[1] + value + m[2], raw, count=1)
    return new if found else raw.replace("{", '{\n  "%s": "%s",' % (key, value), 1)


def build_page():
    file, page = ROOT / "profile.json", ROOT / "README.md"
    raw = file.read_text(encoding="utf-8")
    try:
        config = json.loads(raw)
    except json.JSONDecodeError as e:
        stop(f"There is a typo near line {e.lineno}: {e.msg}. A missing or extra comma or quote mark is the usual cause.")

    store = zipfile.ZipFile(ROOT / "engine" / "headers.zip")
    choices = {"header": sorted(n[7:-9] for n in store.namelist() if n.endswith("-dark.svg")), "stack": list(stack.STACKS), "activity": list(VIEWS), "contributions": list(WORK)}
    for key, options in choices.items():  # picked in the Run workflow menu: remember it
        picked = os.environ.get(key.upper(), "").strip()
        if picked in options:
            raw = remember(raw, key, picked)
            config[key] = picked
        config.setdefault(key, {"header": "brain"}.get(key, options[0]))
        if config[key] not in options:
            stop(f'"{config[key]}" is not a choice for "{key}". Choose one of: ' + ", ".join(options))
    if '"stack"' not in raw:
        raw = remember(raw, "stack", config["stack"])
    if "tech" not in config and '  "projects": [' in raw:  # write the list of tools down once, so it can be edited
        rows = ",\n".join(f'    {{"name": {json.dumps(g["name"])}, "items": {json.dumps(g["items"])}}}' for g in stack.TECH)
        raw = raw.replace('  "projects": [', f'  "tech": [\n{rows}\n  ],\n  "projects": [', 1)
    file.write_text(raw, encoding="utf-8")

    header = "header-" + config["header"]
    for old in OUT.glob("header-*.svg"):
        if not re.fullmatch(re.escape(header) + r"-(dark|light)\.svg", old.name):
            old.unlink()
    for name in THEMES:
        (OUT / f"{header}-{name}.svg").write_bytes(store.read(f"{header}-{name}.svg"))

    cards, used = [], set()
    for n, p in enumerate(config.get("projects", []), 1):
        for key in ("title", "url", "text"):
            if not p.get(key):
                stop(f'Project number {n} needs a "{key}".')
        slug = "project-" + (re.sub(r"[^a-z0-9]+", "-", p["title"].lower()).strip("-") or str(n))
        while slug in used:
            slug += "-2"
        used.add(slug)
        for name, t in THEMES.items():
            (OUT / f"{slug}-{name}.svg").write_text(project_card(t, p["title"], p["text"], p.get("tags", [])), encoding="utf-8")
        cards.append(f'  <a href="{esc(p["url"])}">{picture(slug, 417, p["title"] + ": " + p["text"])}</a>')
    for old in OUT.glob("project-*.svg"):  # cards of projects that were removed
        if re.sub(r"-(dark|light)\.svg$", "", old.name) not in used:
            old.unlink()
    if len(cards) % 2:  # keeps a last, single card in the left column
        cards.append('  <img src="./assets/spacer.svg" width="417" alt="">')
        (OUT / "spacer.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="417" height="1"/>\n', encoding="utf-8")

    readme = page.read_text(encoding="utf-8")
    readme = fill(readme, "HEADER", '<p align="center">\n  ' + picture(header, 838, "Amanuel Solomon, AI & Software Engineer") + "\n</p>")
    readme = fill(readme, "PROJECTS", '<p align="center">\n' + "\n".join(cards) + "\n</p>")
    page.write_text(readme, encoding="utf-8")
    print(f"Header: {config['header']}. Activity: {config['activity']}. Contributions: {config['contributions']}. Projects: {len(used)}.")
    return config


# ------------------------------------------------------------- activity

def month_tips(cells, year_months):
    return [about_month(cells, y, m) for y, m in year_months]


def by_month(cells, year_months):
    return [(MONTHS[m - 1], sum(n for d, n in cells if (d.year, d.month) == (y, m))) for y, m in year_months]


def weekday_tips(cells):
    """What each weekday looked like."""
    out = []
    for i, name in enumerate(WEEKDAYS):
        rows = [c for c in cells if c[0].weekday() == i]
        busy = [c for c in rows if c[1]]
        total = sum(n for _, n in rows)
        best = max(busy, key=lambda c: c[1], default=None)
        out.append(f"{name}s\n" + (f"{many(total, 'contribution')} on {len(busy)} of {len(rows)} {name}s\nBest one: {nice(best[0])}, {best[0].year}, with {best[1]}" if best else "No contributions"))
    return out


def by_weekday(cells):
    week = [0] * 7
    for d, n in cells:
        week[d.weekday()] += n
    return list(zip("Mon Tue Wed Thu Fri Sat Sun".split(), week))


SPENT = [0]  # how much of README.md the windows take up so far


def place(name, width, alt, text, months, windows, wanted, most=WINDOWS_MOVING):
    """A drawing as windows, or as one picture when windows can't be used."""
    svgs = {theme: (OUT / f"{name}-{theme}.svg").read_text(encoding="utf-8") for theme in THEMES}
    made = windowed(name, width, alt, svgs, months, text, most) if windows and SPENT[0] < README_LIMIT else None
    if not made or SPENT[0] + len(made[1]) > README_LIMIT:
        return '<p align="center">\n  ' + picture(name, width, alt, text) + "\n</p>"
    SPENT[0] += len(made[1])
    for file, svg in made[0].items():
        (OUT / file).write_text(svg, encoding="utf-8")
        wanted.add(file)
    return made[1]


def build_stack(config, windows):
    """The tech stack section, in the style picked in profile.json."""
    tech, page, wanted = config.get("tech") or stack.TECH, ROOT / "README.md", set()
    for n, g in enumerate(tech, 1):
        if not isinstance(g, dict) or not g.get("name") or not isinstance(g.get("items"), list) or not g["items"]:
            stop(f'Tech group number {n} needs a "name" and a list of "items".')
    if config["stack"] == "circuit" and (len(tech) > 4 or any(len(g["items"]) > 6 for g in tech)):
        print("::warning title=Tech stack::The circuit style has room for 4 groups of 6 tools. Pick another style to show them all.")
    for theme, t in THEMES.items():
        cards = stack.STACKS[config["stack"]](t, stack.prepare(t, tech, config.get("projects", [])))
        for file, (svg, *_) in cards.items():
            (OUT / f"{file}-{theme}.svg").write_text(svg, encoding="utf-8")
            wanted.add(f"{file}-{theme}.svg")
    if len(cards) == 1:
        (file, (_, width, alt, _)), = cards.items()
        style = config["stack"]  # the cards of the carousel pass everywhere, so it stays whole; belts and reels only need a few big windows
        html = place(file, width, alt, stack.summary(tech), {}, windows and style != "carousel", wanted, 0 if style in ("belts", "slots") else 64)
    else:
        html = '<p align="center">\n  ' + "\n  ".join(picture(file, width, alt, text) for file, (_, width, alt, text) in cards.items()) + "\n</p>"
    readme = page.read_text(encoding="utf-8")
    if "<!-- STACK:START -->" not in readme:  # pages from before the styles
        readme = re.sub(r'(## Tech stack\n+)<p align="center">.*?</p>', r"\1<!-- STACK:START -->\n<!-- STACK:END -->", readme, count=1, flags=re.S)
    page.write_text(fill(readme, "STACK", html), encoding="utf-8")
    for old in OUT.glob("stack-*.svg"):
        if old.name not in wanted:
            old.unlink()
    print(f"Tech stack: {config['stack']}, {sum(len(g['items']) for g in tech)} tools.")


def build_activity(data, view, work, windows=True):
    days, today = {dt.date.fromisoformat(d): n for d, n in data["days"].items()}, dt.date.fromisoformat(data["today"])
    DETAILS.clear()
    DETAILS.update(data.get("details", {}))
    span_of = lambda a, b: [(a + dt.timedelta(days=i), days.get(a + dt.timedelta(days=i), 0)) for i in range((b - a).days + 1)]
    last, draw = span_of(first_sunday(today), today), VIEWS[view]
    recent_months, (y, m) = [], (today.year, today.month)
    for _ in range(12):
        recent_months.insert(0, (y, m))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    years = [y for y in range(today.year, min(days).year - 1, -1) if y == today.year or any(n for d, n in days.items() if d.year == y)]

    wanted, months_back = set(), span_of(dt.date(*recent_months[0], 1), today)
    for name, t in THEMES.items():
        files = {
            "activity": draw(t, last, "contributions in the last year"),
            "streaks": streak_card(t, data["days"], today),
            "months": columns(t, "By month", by_month(months_back, recent_months), t["bar"], "last 12 months", month_tips(months_back, recent_months)),
            "weekdays": columns(t, "By weekday", by_weekday(last), t["bar2"], "last 12 months", weekday_tips(last)),
            "languages": languages(t, data["langs"]),
        }
        for y in years:
            cells = span_of(dt.date(y, 1, 1), min(today, dt.date(y, 12, 31)))
            files[f"year-{y}"] = draw(t, cells, f"contributions in {y}")
            files[f"year-{y}-months"] = columns(t, "By month", by_month(cells, [(y, m) for m in range(1, 13)]), t["bar"], str(y), month_tips(cells, [(y, m) for m in range(1, 13)]))
            files[f"year-{y}-weekdays"] = columns(t, "By weekday", by_weekday(cells), t["bar2"], str(y), weekday_tips(cells))
        if "recent" in data:
            cards = WORK[work](t, data["recent"], today)
            files.update({file: card[0] for file, card in cards.items()})
        for file, svg in files.items():
            (OUT / f"{file}-{name}.svg").write_text(svg, encoding="utf-8")
            wanted.add(f"{file}-{name}.svg")
    best, cur = streaks(data["days"], today)
    top = lambda items: max(items, key=lambda r: r[1])[0]
    graph = lambda name, width, alt, text: place(name, width, alt, text, month_texts, windows, wanted)
    month_texts = {}
    for y in years:
        for m in range(1, 13):
            month_texts[(MONTHS[m - 1], str(y))] = about_month([c for c in span_of(dt.date(y, 1, 1), min(today, dt.date(y, 12, 31))) if c[0].month == m], y, m)
    html = (graph("activity", 838, "3D view of my contributions over the last year", about_days("My last year", last)) + '\n<p align="center">\n  ' + "\n  ".join([
        picture("streaks", 417, "Total contributions, current streak and longest streak", f"Current streak: {many(cur[0], 'day')}\nLongest streak: {many(best[0], 'day')}, {span(best)}" if best[0] else ""),
        picture("languages", 417, "Languages by public repository", "\n".join(f"{l}: {n}" for l, n in sorted(data["langs"].items(), key=lambda r: (-r[1], r[0])))),
        picture("months", 417, "Contributions by month", f"Busiest month: {top(by_month(months_back, recent_months))}"),
        picture("weekdays", 417, "Contributions by weekday", f"Busiest weekday: {top([(w, n) for w, (_, n) in zip(WEEKDAYS, by_weekday(last))])}")]) + "\n</p>\n"
        + month_labels(months_back, recent_months))
    contributions = ""
    if "recent" in data:  # before the years, so it gets its windows first
        recent = data["recent"]
        commits = sum(n for _, n in recent["commits"])
        note = f"{many(commits, 'commit')} to {many(len(recent['commits']), 'public project')}"
        text = about_recent(recent)
        contributions = (graph(*[(f, w, alt, text) for f, (_, w, alt) in cards.items()][0]) if len(cards) == 1
                         else '<p align="center">\n  ' + "\n  ".join(picture(f, w, alt, text) for f, (_, w, alt) in cards.items()) + "\n</p>")
        contributions += "\n" + project_labels(recent) + "\n" + fold("Every project", f"{note} in the last {WINDOW} days", project_table(recent)) + fold("Day by day", "what I did and when", day_table(days, today)).rstrip()
    html += "\n\n<b>Pick a year</b>\n"
    for y in years:
        cells = span_of(dt.date(y, 1, 1), min(today, dt.date(y, 12, 31)))
        total = sum(n for _, n in cells)
        html += (f'\n<details>\n<summary><b>{y}</b>, {total:,} contributions{" so far" if y == today.year else ""}</summary>\n<br>\n'
                 + graph(f"year-{y}", 838, f"3D view of my contributions in {y}", about_days(str(y), cells)) + '\n<p align="center">\n  '
                 + "\n  ".join([picture(f"year-{y}-months", 417, f"Contributions by month in {y}"), picture(f"year-{y}-weekdays", 417, f"Contributions by weekday in {y}")])
                 + "\n</p>\n" + month_labels(cells, [(y, m) for m in range(1, cells[-1][0].month + 1)]) + "\n</details>\n")
    page = ROOT / "README.md"
    readme = fill(page.read_text(encoding="utf-8"), "ACTIVITY", html.rstrip())
    if "recent" in data:
        readme = fill(readme, "CONTRIBUTIONS", contributions)
    for old in OUT.glob("*.svg"):  # drawings of earlier days and styles
        part = re.match(r"(activity|year|recent)-", old.name)
        if part and old.name not in wanted and (part[1] != "recent" or "recent" in data):
            old.unlink()
    (OUT / "live.json").write_text(json.dumps({  # tells docs/index.html what there is to show
        "today": data["today"], "years": [[y, sum(n for d, n in days.items() if d.year == y)] for y in years], "last": sum(n for _, n in last),
        "header": json.loads((ROOT / "profile.json").read_text(encoding="utf-8")).get("header", "brain"), "recent": list(cards) if "recent" in data else [],
        "projects": project_table(data["recent"]) if "recent" in data else "", "days": day_table(days, today)}, indent=1), encoding="utf-8")
    page.write_text(readme, encoding="utf-8")
    print(f"Activity graphs updated, with a page for {', '.join(map(str, years))}.")


# ----------------------------------------------------------------- main

stack.load(globals())

if __name__ == "__main__":
    settings, local, windows = build_page(), "--data" in sys.argv, False
    try:
        windows = "--whole" not in sys.argv if local else settings.get("hover", "on") != "off" and windows_allowed()
    except (OSError, KeyError, ValueError) as e:
        print(f"::warning title=Hover::Could not ask GitHub about windows ({e}), so the graphs stay whole pictures.")
    build_stack(settings, windows)
    try:
        data = json.loads(Path(sys.argv[sys.argv.index("--data") + 1]).read_text()) if local else fetch(os.environ.get("LOGIN", "Aman-Solo"))
        build_activity(data, settings["activity"], settings["contributions"], windows)
    except (OSError, RuntimeError, KeyError, TypeError, ValueError) as e:
        print(f"::warning title=Activity graphs::Kept the old graphs because GitHub's data could not be read ({e}).")
