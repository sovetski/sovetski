#!/usr/bin/env python3
"""Generate the profile bento cards (light + dark SVG) from the GitHub GraphQL API.

Usage: GH_TOKEN=<token> python3 scripts/generate.py
Standard library only.

GH_TOKEN      lists repositories for the language breakdown; give it read
              access to private repositories so they are counted.
PUBLIC_TOKEN  optional, reads the contribution calendar. A token that is not
              a restricted personal token (e.g. the workflow GITHUB_TOKEN)
              sees the same totals as the public profile, including
              anonymised private contributions. Falls back to GH_TOKEN.
"""
import base64
import datetime as dt
import html
import json
import os
import pathlib
import urllib.request

# ---------------------------------------------------------------- content ---
LOGIN = os.environ.get("PROFILE_LOGIN", "sovetski")
NAME = "Ahliman Huseynov"
HEADLINE = ["Developer &", "product creator"]
TAGLINE = "Independent · based in France · coding since 2014"
# frameworks and tools, complements the language breakdown
STACK = ["Symfony", "React", "Next.js", "NestJS", "Node.js", "React Native",
         "Tailwind CSS", "WordPress", "Docker", "MySQL"]
YEARS_SHOWN = 7
LANGS_SHOWN = 5
IGNORED_LANGS = set()
# organizations whose public repositories count in the language breakdown
ORGS = ["ndnci"]

# ------------------------------------------------------------------ theme ---
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "light": dict(border="#d1d9e0", text="#1f2328", muted="#59636e", tile="#f6f8fa",
                  accent="#0ca678", soft="#96f2d7", track="#e6eaef"),
    "dark": dict(border="#3d444d", text="#f0f6fc", muted="#9198a1", tile="#151b23",
                 accent="#20c997", soft="#087f5b", track="#262c36"),
}
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
# project cards: two per row, the left one carries the gutter as transparent padding
CARD_W, CARD_H, GUTTER = 416, 72, 12
# images sit on a text line, which already adds about 5px below each of them
LINE_GAP = 5
# space between the bento, the project cards and the snake
SECTION = 24
# band the snake needs above its grid, part of the snake image itself
SNAKE_LANE = 15


# ------------------------------------------------------------------- data ---
def gql(query, variables=None, public=False):
    token = (public and os.environ.get("PUBLIC_TOKEN")) or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GH_TOKEN is required")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(req, timeout=60) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]


def fetch():
    now = dt.datetime.now(dt.timezone.utc)
    years = list(range(now.year - YEARS_SHOWN + 1, now.year + 1))
    per_year = "".join(
        f'y{y}: contributionsCollection(from:"{y}-01-01T00:00:00Z", to:"{min(now, dt.datetime(y, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc)):%Y-%m-%dT%H:%M:%SZ}")'
        "{contributionCalendar{totalContributions}}"
        for y in years
    )
    user = gql(
        "query($login:String!){user(login:$login){"
        "contributionsCollection{contributionCalendar{totalContributions "
        "weeks{contributionDays{date contributionCount}}}}" + per_year + "}}",
        {"login": LOGIN},
        public=True,
    )["user"]

    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d["contributionCount"] for w in weeks for d in w["contributionDays"]][-365:]
    streak = best = 0
    for count in days:
        streak = streak + 1 if count else 0
        best = max(best, streak)

    langs_q = ("pageInfo{hasNextPage endCursor} nodes{nameWithOwner "
               "languages(first:10, orderBy:{field:SIZE, direction:DESC}){edges{size node{name}}}}")
    sources = [("user", LOGIN, "isFork:false, ownerAffiliations:[OWNER, ORGANIZATION_MEMBER]")]
    sources += [("organization", org, "isFork:false, privacy:PUBLIC") for org in ORGS]
    sizes, seen = {}, set()
    for kind, login, filters in sources:
        cursor = None
        while True:
            repos = gql(
                "query($login:String!,$cursor:String){owner:%s(login:$login){"
                "repositories(first:100, after:$cursor, %s){%s}}}" % (kind, filters, langs_q),
                {"login": login, "cursor": cursor},
                public=kind == "organization",  # public data; org policies may reject personal tokens
            )["owner"]["repositories"]
            for repo in repos["nodes"]:
                if repo["nameWithOwner"] in seen:
                    continue
                seen.add(repo["nameWithOwner"])
                for edge in repo["languages"]["edges"]:
                    name = edge["node"]["name"]
                    if name not in IGNORED_LANGS:
                        sizes[name] = sizes.get(name, 0) + edge["size"]
            if not repos["pageInfo"]["hasNextPage"]:
                break
            cursor = repos["pageInfo"]["endCursor"]
    total = sum(sizes.values()) or 1
    langs = [(n, 100 * s / total) for n, s in sorted(sizes.items(), key=lambda kv: -kv[1])[:LANGS_SHOWN]]

    return dict(
        total=cal["totalContributions"],
        weekly=[sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks][-52:],
        active=sum(1 for c in days if c),
        span=len(days),
        streak=best,
        years=[(y, user[f"y{y}"]["contributionCalendar"]["totalContributions"]) for y in years],
        langs=langs,
    )


# ----------------------------------------------------------------- render ---
def esc(value):
    return html.escape(str(value), quote=True)


def short(n):
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def pct(p):
    return f"{p:.1f}".rstrip("0").rstrip(".") + "%" if p < 10 else f"{p:.0f}%"


def tile(x, y, w, h, t, label=None):
    out = (f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="14" '
           f'fill="{t["tile"]}" stroke="{t["border"]}"/>')
    if label:
        out += (f'<text x="{x + 20}" y="{y + 30}" font-size="11" font-weight="600" '
                f'fill="{t["muted"]}" letter-spacing="0.8">{esc(label.upper())}</text>')
    return out


def render(d, t):
    W, H, G = 846, 404, 12
    b = ""

    # identity
    w1, w2 = 422, 200
    b += tile(0, 0, w1, 190, t)
    b += (f'<circle cx="26" cy="30" r="5" fill="{t["accent"]}"/>'
          f'<text x="40" y="34.5" font-size="13" font-weight="600" fill="{t["text"]}">{esc(NAME)}</text>')
    for i, line in enumerate(HEADLINE):
        b += (f'<text x="20" y="{92 + i * 34}" font-size="29" font-weight="700" fill="{t["text"]}" '
              f'letter-spacing="-0.8">{esc(line)}</text>')
    b += f'<text x="20" y="160" font-size="13" fill="{t["muted"]}">{esc(TAGLINE)}</text>'

    # contributions, last 12 months
    x = w1 + G
    b += tile(x, 0, w2, 190, t, "Contributions")
    b += (f'<text x="{x + 20}" y="84" font-size="34" font-weight="700" fill="{t["text"]}" '
          f'letter-spacing="-1">{d["total"]:,}</text>'
          f'<text x="{x + 20}" y="104" font-size="12" fill="{t["muted"]}">in the last 12 months</text>')
    peak = max(d["weekly"]) or 1
    bw = (w2 - 40) / len(d["weekly"])
    for i, v in enumerate(d["weekly"]):
        bh = max(2, 44 * (v / peak) ** 0.6)
        b += (f'<rect x="{x + 20 + i * bw:.1f}" y="{170 - bh:.1f}" width="{bw - 1:.1f}" '
              f'height="{bh:.1f}" rx="1" fill="{t["accent"]}"/>')

    # active days
    x += w2 + G
    b += tile(x, 0, w2, 190, t, "Active days")
    b += (f'<text x="{x + 20}" y="84" font-size="34" font-weight="700" fill="{t["text"]}" letter-spacing="-1">'
          f'{d["active"]}<tspan font-size="16" font-weight="500" fill="{t["muted"]}" letter-spacing="0"> / {d["span"]}</tspan></text>'
          f'<text x="{x + 20}" y="104" font-size="12" fill="{t["muted"]}">longest streak · {d["streak"]} days</text>'
          f'<rect x="{x + 20}" y="158" width="{w2 - 40}" height="8" rx="4" fill="{t["track"]}"/>'
          f'<rect x="{x + 20}" y="158" width="{(w2 - 40) * d["active"] / max(d["span"], 1):.1f}" height="8" rx="4" fill="{t["accent"]}"/>')

    # by year
    y, wa = 190 + G, 274
    h2 = H - y
    b += tile(0, y, wa, h2, t, "By year")
    peak = max(v for _, v in d["years"]) or 1
    bw = (wa - 40) / len(d["years"])
    best = max(range(len(d["years"])), key=lambda i: d["years"][i][1])
    for i, (year, v) in enumerate(d["years"]):
        bh = max(3, 96 * v / peak)
        bx = 20 + i * bw
        b += (f'<rect x="{bx + 4:.1f}" y="{y + 158 - bh:.1f}" width="{bw - 8:.1f}" height="{bh:.1f}" rx="3" '
              f'fill="{t["accent"] if i == best else t["soft"]}"/>'
              f'<text x="{bx + bw / 2:.1f}" y="{y + 178}" font-size="10.5" text-anchor="middle" '
              f'fill="{t["muted"]}">’{year % 100:02d}</text>')
        if i == best:
            b += (f'<text x="{bx + bw / 2:.1f}" y="{y + 54}" font-size="11" font-weight="600" '
                  f'text-anchor="middle" fill="{t["text"]}">{short(v)}</text>')

    # languages
    x = wa + G
    b += tile(x, y, wa, h2, t, "Languages")
    for i, (name, p) in enumerate(d["langs"]):
        ly = y + 58 + i * 27
        b += (f'<text x="{x + 20}" y="{ly}" font-size="12.5" fill="{t["text"]}">{esc(name)}</text>'
              f'<text x="{x + wa - 20}" y="{ly}" font-size="12" text-anchor="end" fill="{t["muted"]}">{pct(p)}</text>'
              f'<rect x="{x + 20}" y="{ly + 6}" width="{wa - 40}" height="4" rx="2" fill="{t["track"]}"/>'
              f'<rect x="{x + 20}" y="{ly + 6}" width="{max(4, (wa - 40) * p / 100):.1f}" height="4" rx="2" fill="{t["accent"]}"/>')

    # stack
    x += wa + G
    wc = W - x
    b += tile(x, y, wc, h2, t, "Stack")
    px, py, ph = x + 20, y + 48, 26
    for name in STACK:
        pw = round(len(name) * 6.9 + 22)  # estimated text width plus padding
        if px + pw > x + wc - 20:
            px, py = x + 20, py + ph + 8
        b += (f'<rect x="{px + .5}" y="{py + .5}" width="{pw - 1}" height="{ph - 1}" rx="{ph / 2 - .5}" '
              f'fill="none" stroke="{t["border"]}"/>'
              f'<text x="{px + pw / 2}" y="{py + 17}" font-size="12" font-weight="500" text-anchor="middle" '
              f'fill="{t["text"]}">{esc(name)}</text>')
        px += pw + 8

    title = f"{NAME} — {' '.join(HEADLINE)}. {d['total']:,} contributions in the last 12 months."
    H += SECTION - LINE_GAP  # transparent spacing before the project cards
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
            f'font-family="{FONT}" role="img"><title>{esc(title)}</title>{b}</svg>\n')


def project_card(project, t, pad_right, pad_bottom):
    w, h = CARD_W, CARD_H
    b = (f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t["tile"]}" stroke="{t["border"]}"/>')
    icon = project.get("icon")
    if icon:
        data = base64.b64encode((OUT / "icons" / icon).read_bytes()).decode()
        b += ('<clipPath id="i"><rect x="16" y="16" width="40" height="40" rx="10"/></clipPath>'
              f'<image x="16" y="16" width="40" height="40" clip-path="url(#i)" href="data:image/png;base64,{data}"/>')
    else:
        b += (f'<rect x="16" y="16" width="40" height="40" rx="10" fill="{t["accent"]}"/>'
              f'<text x="36" y="43" font-size="20" font-weight="700" text-anchor="middle" fill="{t["tile"]}">'
              f'{esc(project["name"][0])}</text>')
    b += (f'<text x="70" y="32" font-size="14" font-weight="600" fill="{t["text"]}">{esc(project["name"])}</text>'
          f'<text x="70" y="51" font-size="12" fill="{t["muted"]}">{esc(project["description"])}</text>')
    cx, cy = w - 32, h / 2
    b += (f'<circle cx="{cx}" cy="{cy}" r="14" fill="none" stroke="{t["border"]}"/>'
          f'<path d="M{cx - 4} {cy + 4} L{cx + 4} {cy - 4} M{cx - 2.5} {cy - 4} H{cx + 4} V{cy + 2.5}" fill="none" '
          f'stroke="{t["muted"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
    tw, th = w + (GUTTER if pad_right else 0), h + pad_bottom
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{tw}" height="{th}" viewBox="0 0 {tw} {th}" '
            f'font-family="{FONT}" role="img"><title>{esc(project["name"])} — {esc(project["description"])}</title>{b}</svg>\n')


def render_projects():
    projects = json.loads((ROOT / "scripts" / "projects.json").read_text(encoding="utf-8"))
    out = OUT / "projects"
    out.mkdir(parents=True, exist_ok=True)
    keep, rows = set(), []
    for i, project in enumerate(projects):
        left = i % 2 == 0
        last_row = i // 2 == (len(projects) - 1) // 2
        pad = (SECTION - SNAKE_LANE if last_row else GUTTER) - LINE_GAP
        for theme, tokens in THEMES.items():
            name = f'{project["slug"]}-{theme}.svg'
            (out / name).write_text(project_card(project, tokens, left, pad), encoding="utf-8")
            keep.add(name)
        base = f'assets/projects/{project["slug"]}'
        width = CARD_W + (GUTTER if left else 0)
        cell = (f'<a href="{esc(project["url"])}"><picture>'
                f'<source media="(prefers-color-scheme: dark)" srcset="{base}-dark.svg" />'
                f'<source media="(prefers-color-scheme: light)" srcset="{base}-light.svg" />'
                f'<img width="{width}" src="{base}-light.svg" alt="{esc(project["name"])} — {esc(project["description"])}" />'
                f'</picture></a>')
        if left:
            rows.append(cell)
        else:
            rows[-1] += cell
    for stale in out.glob("*.svg"):
        if stale.name not in keep:
            stale.unlink()

    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    start, end = "<!-- projects:start -->", "<!-- projects:end -->"
    if start in text and end in text:
        head, rest = text.split(start, 1)
        tail = rest.split(end, 1)[1]
        readme.write_text(f"{head}{start}\n" + "<br />\n".join(rows) + f"\n{end}{tail}", encoding="utf-8")


def main():
    render_projects()
    data = fetch()
    OUT.mkdir(exist_ok=True)
    for theme, tokens in THEMES.items():
        (OUT / f"bento-{theme}.svg").write_text(render(data, tokens), encoding="utf-8")
    print(json.dumps({k: v for k, v in data.items() if k != "weekly"}))


if __name__ == "__main__":
    main()
