#!/usr/bin/env python3
"""
fish_eater.py — draws your GitHub contribution grid as an animated SVG in which
a small golden fish swims around and eats every *blank* day, with bubbles and
water droplets around it. Days with contributions are left untouched.

It draws the last 12 months (like the GitHub profile graph) plus each earlier
calendar year, in GitHub's own green colours, for light and dark mode.
If --readme is given, the section between <!-- FISH:START --> and
<!-- FISH:END --> is rewritten: the main chart is shown, and each earlier
year sits in a collapsed section the visitor can click open.

Token
  The default Actions GITHUB_TOKEN is a bot token: GitHub only shows it your
  PUBLIC contributions, so private-repo days come out blank. Set GH_PAT (a
  personal access token of your own, scope read:user) and it is used instead,
  so the chart matches your profile graph.

Usage
  python scripts/fish_eater.py --user ayushiraj02 --out dist --readme README.md   # live (needs GH_PAT or GITHUB_TOKEN)
  python scripts/fish_eater.py --demo --out dist                                  # random demo data

Standard library only — no pip installs needed.
"""
import argparse
import datetime as dt
import json
import math
import os
import random
import re
import urllib.request

# ---------------------------------------------------------------- layout ----
CELL = 11          # cell size (px)
GAP = 3            # gap between cells
STEP = CELL + GAP
PAD_L = 34         # room for weekday labels
PAD_T = 26         # room for month labels
PAD_R = 14
PAD_B = 6

# ---------------------------------------------------------------- themes ----
# GitHub's own contribution greens; water accents in blue
THEMES = {
    "light": {
        "levels": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
        "text": "#57606a",
        "title": "#1f2328",
        "border": "#d0d7de",
        "bubble": "#54aeff",
        "drop": "#0969da",
        "ripple": "#54aeff",
    },
    "dark": {
        "levels": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
        "text": "#8b949e",
        "title": "#e6edf3",
        "border": "#30363d",
        "bubble": "#79c0ff",
        "drop": "#a5d6ff",
        "ripple": "#388bfd",
    },
}

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionLevel } }
      }
    }
  }
}"""

CREATED_QUERY = """
query($login: String!) { user(login: $login) { createdAt } }"""


# ------------------------------------------------------------------ data ----
def graphql(query: str, variables: dict, token: str):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(f"GitHub API error: {payload['errors']}")
    return payload["data"]


def fetch_year(user: str, token: str, year: int):
    """Return (weeks, total) for one calendar year; weeks hold (date, weekday, level)."""
    today = dt.datetime.now(dt.timezone.utc)
    end = min(dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc), today)
    data = graphql(
        QUERY,
        {"login": user, "from": f"{year}-01-01T00:00:00Z", "to": end.strftime("%Y-%m-%dT%H:%M:%SZ")},
        token,
    )
    cal = data["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [
        [(d["date"], d["weekday"], LEVEL_MAP.get(d["contributionLevel"], 0)) for d in w["contributionDays"]]
        for w in cal["weeks"]
    ]
    return [w for w in weeks if w], cal["totalContributions"]


LAST_YEAR_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionLevel } }
      }
    }
  }
}"""


def fetch_last_year(user: str, token: str):
    """The same rolling 12-month calendar GitHub shows on the profile page."""
    coll = graphql(LAST_YEAR_QUERY, {"login": user}, token)["user"]["contributionsCollection"]
    hidden = coll.get("restrictedContributionsCount") or 0
    if hidden:
        print(f"WARNING: {hidden} private contribution(s) are hidden from this token. "
              "Set the GH_PAT secret to a personal access token so the chart matches your profile.")
    cal = coll["contributionCalendar"]
    weeks = [
        [(d["date"], d["weekday"], LEVEL_MAP.get(d["contributionLevel"], 0)) for d in w["contributionDays"]]
        for w in cal["weeks"]
    ]
    return [w for w in weeks if w], cal["totalContributions"]


def demo_last_year():
    rnd = random.Random(1)
    today = dt.date.today()
    day = today - dt.timedelta(days=364)
    day -= dt.timedelta(days=(day.weekday() + 1) % 7)
    weeks, week, total = [], [], 0
    while day <= today:
        wd = (day.weekday() + 1) % 7
        if wd == 0 and week:
            weeks.append(week)
            week = []
        lvl = rnd.choice([1, 1, 2, 3, 4]) if rnd.random() < 0.3 else 0
        total += lvl * 2
        week.append((day.isoformat(), wd, lvl))
        day += dt.timedelta(days=1)
    if week:
        weeks.append(week)
    return weeks, total


def demo_year(year: int):
    rnd = random.Random(year)
    today = dt.date.today()
    day, last = dt.date(year, 1, 1), min(dt.date(year, 12, 31), today)
    weeks, week, total = [], [], 0
    while day <= last:
        wd = (day.weekday() + 1) % 7          # Sunday = 0
        if wd == 0 and week:
            weeks.append(week)
            week = []
        busy = 0.5 if wd in (1, 2, 3, 4, 5) else 0.2
        lvl = rnd.choice([1, 1, 2, 2, 3, 4]) if rnd.random() < busy else 0
        total += lvl * 2
        week.append((day.isoformat(), wd, lvl))
        day += dt.timedelta(days=1)
    if week:
        weeks.append(week)
    return weeks, total


# ------------------------------------------------------------------ path ----
def plan_route(empty):
    """Greedy nearest-neighbour tour through the empty cells, starting at the left edge."""
    remaining = set(empty)
    pos = (-1.5, 3.0)
    route = []
    while remaining:
        nxt = min(
            remaining,
            key=lambda c: (abs(c[0] - pos[0]) + abs(c[1] - pos[1]), c[0], c[1]),
        )
        route.append(nxt)
        remaining.remove(nxt)
        pos = nxt
    return route


def px(col, row):
    return PAD_L + col * STEP + CELL / 2, PAD_T + row * STEP + CELL / 2


def pct(t, total):
    return f"{min(max(t / total * 100, 0), 100):.3f}%"


# ------------------------------------------------------------------ fish ----
FISH = """
<g class="fish-orient">
  <g class="tail"><path d="M-8 0 L-16 -6.5 Q-13.5 0 -16 6.5 Z" fill="#ff7a59"/></g>
  <path d="M-4 -6 Q0.5 -12 6 -5.5 Z" fill="#ff8f6b"/>
  <ellipse cx="0" cy="0" rx="10.5" ry="7.2" fill="url(#fishBody)"/>
  <path d="M-3 -6.2 Q-5.2 0 -3 6.2" stroke="#ffd7a8" stroke-width="1.4" fill="none" opacity=".9"/>
  <ellipse cx="1" cy="3" rx="6" ry="2.4" fill="#fff" opacity=".35"/>
  <path d="M-1 2.5 Q-4 6 -6.5 4.5 Q-4 3.2 -1 2.5 Z" fill="#ff8f6b"/>
  <circle cx="5.2" cy="-2" r="2.6" fill="#fff"/>
  <circle cx="5.9" cy="-1.8" r="1.45" fill="#1f2328"/>
  <circle cx="6.4" cy="-2.4" r=".5" fill="#fff"/>
  <circle cx="3.2" cy="2.1" r="1.4" fill="#ff8fa3" opacity=".75"/>
  <g class="mouth"><path d="M9.2 1 Q10.6 1.9 9.4 2.8" stroke="#8a3b12" stroke-width=".9" fill="none" stroke-linecap="round"/></g>
</g>
<g class="splash">
  <circle class="b b1" cx="11" cy="-7" r="1.6"/>
  <circle class="b b2" cx="8" cy="-10" r="1.1"/>
  <circle class="b b3" cx="13" cy="-11" r=".8"/>
  <circle class="b b4" cx="-2" cy="-9" r="1.2"/>
  <path class="d d1" d="M0 -3.2 Q2 0 0 1.4 Q-2 0 0 -3.2 Z"/>
  <path class="d d2" d="M0 -3.2 Q2 0 0 1.4 Q-2 0 0 -3.2 Z"/>
</g>"""


def build_svg(weeks, theme_name: str, title: str = "") -> str:
    th = THEMES[theme_name]
    n_cols = len(weeks)
    width = PAD_L + n_cols * STEP - GAP + PAD_R
    height = PAD_T + 7 * STEP - GAP + PAD_B

    cells, empty = [], []
    for c, week in enumerate(weeks):
        for date, wd, lvl in week:
            cells.append((c, wd, lvl, date))
            if lvl == 0:
                empty.append((c, wd))

    # ---- timing: fish speed ~ 11 cells / second, whole loop capped ~45 s
    route = plan_route(empty)
    start = (-2.5, 3)
    exit_pt = (n_cols + 2.5, 3)
    points = [start] + route + [exit_pt]
    dists = [math.dist(points[i], points[i + 1]) for i in range(len(points) - 1)]
    speed = max(11.0, sum(dists) / 40.0)
    seg_t = [max(d / speed, 0.06) for d in dists]
    times = [0.0]
    for s in seg_t:
        times.append(times[-1] + s)
    hold = 2.2                     # pause after the fish leaves, then the grid refills
    total = times[-1] + hold
    refill_at = total - 1.2

    css = []

    # ---- fish position keyframes
    pos_kf = []
    for t, p in zip(times, points):
        x, y = px(*p)
        pos_kf.append(f"{pct(t, total)}{{transform:translate({x:.1f}px,{y:.1f}px)}}")
    pos_kf.append(f"100%{{transform:translate({px(*exit_pt)[0]:.1f}px,{px(*exit_pt)[1]:.1f}px)}}")
    css.append("@keyframes swim{" + "".join(pos_kf) + "}")

    # ---- fish orientation keyframes (flip left/right, gentle tilt up/down)
    def heading(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        sx = -1 if dx < -1e-9 else 1
        ang = math.degrees(math.atan2(dy, abs(dx) if abs(dx) > 1e-9 else 0.0001))
        ang = max(-40, min(40, ang))
        return sx, ang * sx

    ori_kf, prev = [], None
    for i in range(len(points) - 1):
        sx, ang = heading(points[i], points[i + 1])
        a, b = times[i], times[i + 1]
        turn = a + min(0.12, 0.35 * (b - a))
        if prev is None:
            ori_kf.append(f"0%{{transform:scale({sx},1) rotate({ang:.1f}deg)}}")
        ori_kf.append(f"{pct(turn, total)}{{transform:scale({sx},1) rotate({ang:.1f}deg)}}")
        ori_kf.append(f"{pct(b, total)}{{transform:scale({sx},1) rotate({ang:.1f}deg)}}")
        prev = (sx, ang)
    ori_kf.append(f"100%{{transform:scale(1,1) rotate(0deg)}}")
    css.append("@keyframes orient{" + "".join(ori_kf) + "}")

    eaten_at = {cell: times[i + 1] for i, cell in enumerate(route)}

    # ---- per-cell "gulp" + ripple keyframes
    rects, ripples = [], []
    for c, wd, lvl, date in cells:
        x = PAD_L + c * STEP
        y = PAD_T + wd * STEP
        fill = th["levels"][lvl]
        if lvl == 0:
            t = eaten_at[(c, wd)]
            k = f"e{c}_{wd}"
            css.append(
                f"@keyframes {k}{{0%,{pct(t, total)}{{transform:scale(1);opacity:1}}"
                f"{pct(t + 0.08, total)}{{transform:scale(1.25);opacity:.9}}"
                f"{pct(t + 0.22, total)},{pct(refill_at, total)}{{transform:scale(0);opacity:0}}"
                f"100%{{transform:scale(1);opacity:1}}}}"
                f".{k}{{animation:{k} {total:.2f}s linear infinite}}"
            )
            r = f"r{c}_{wd}"
            css.append(
                f"@keyframes {r}{{0%,{pct(t, total)}{{transform:scale(.2);opacity:0}}"
                f"{pct(t + 0.02, total)}{{transform:scale(.3);opacity:.9}}"
                f"{pct(t + 0.6, total)},100%{{transform:scale(1.6);opacity:0}}}}"
                f".{r}{{animation:{r} {total:.2f}s ease-out infinite}}"
            )
            rects.append(
                f'<rect class="cell {k}" x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2.5" fill="{fill}"><title>{date}</title></rect>'
            )
            cx, cy = x + CELL / 2, y + CELL / 2
            ripples.append(f'<circle class="ripple {r}" cx="{cx}" cy="{cy}" r="6"/>')
        else:
            rects.append(
                f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2.5" fill="{fill}"><title>{date}</title></rect>'
            )

    # ---- month + weekday labels
    labels, changes, last_month = [], [], None
    for c, week in enumerate(weeks):
        if not week:
            continue
        d = dt.date.fromisoformat(week[0][0])
        if d.month != last_month:
            changes.append((c, d))
            last_month = d.month
    for i, (c, d) in enumerate(changes):
        nxt = changes[i + 1][0] if i + 1 < len(changes) else n_cols
        if nxt - c < 2 and i == 0:      # first month barely visible: skip, like GitHub
            continue
        if c > n_cols - 2:              # too close to the right edge for a label
            continue
        labels.append(f'<text x="{PAD_L + c * STEP}" y="{PAD_T - 9}">{d.strftime("%b")}</text>')
    for wd, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        labels.append(f'<text x="2" y="{PAD_T + wd * STEP + CELL - 2}">{name}</text>')

    css.append(
        f"""
.cell{{transform-box:fill-box;transform-origin:center}}
.ripple{{fill:none;stroke:{th['ripple']};stroke-width:1.2;transform-box:fill-box;transform-origin:center;opacity:0}}
text{{fill:{th['text']};font:10px -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}}
.fish{{animation:swim {total:.2f}s linear infinite}}
.fish-orient{{animation:orient {total:.2f}s linear infinite}}
.tail{{transform-origin:-8px 0;animation:wag .38s ease-in-out infinite alternate}}
.mouth{{transform-origin:9.5px 1.9px;animation:chomp .3s ease-in-out infinite alternate}}
@keyframes wag{{from{{transform:rotate(-16deg)}}to{{transform:rotate(16deg)}}}}
@keyframes chomp{{from{{transform:scale(1,1)}}to{{transform:scale(1.25,.45)}}}}
.b{{fill:{th['bubble']};fill-opacity:.35;stroke:{th['bubble']};stroke-width:.8;animation:rise 1.6s ease-out infinite}}
.b2{{animation-delay:-.4s}} .b3{{animation-delay:-.8s}} .b4{{animation-delay:-1.2s}}
@keyframes rise{{0%{{transform:translate(0,4px);opacity:0}}20%{{opacity:1}}100%{{transform:translate(3px,-12px);opacity:0}}}}
.d{{fill:{th['drop']};opacity:.85}}
.d1{{animation:drip1 1.3s ease-in-out infinite}}
.d2{{animation:drip2 1.3s ease-in-out infinite;animation-delay:-.65s}}
@keyframes drip1{{0%{{transform:translate(-6px,-10px) scale(.6);opacity:0}}40%{{opacity:.9}}100%{{transform:translate(-13px,-15px) scale(1);opacity:0}}}}
@keyframes drip2{{0%{{transform:translate(4px,11px) rotate(180deg) scale(.6);opacity:0}}40%{{opacity:.9}}100%{{transform:translate(-3px,16px) rotate(180deg) scale(1);opacity:0}}}}
@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}
"""
    )

    # ---- GitHub-style frame: title above, bordered box, Less/More legend
    TITLE_H, INSET_X, INSET_Y, FOOT_H = 30, 8, 6, 28
    box_w = width + 2 * INSET_X
    box_h = INSET_Y + height + FOOT_H
    svg_w, svg_h = box_w + 1, TITLE_H + box_h + 1
    lx = box_w - 8 - (5 * STEP) - 30
    ly = TITLE_H + INSET_Y + height + 9
    legend = [f'<text class="small" x="{lx - 30}" y="{ly + 9}">Less</text>']
    for i, colour in enumerate(th["levels"]):
        legend.append(f'<rect x="{lx + i * STEP}" y="{ly}" width="{CELL}" height="{CELL}" rx="2.5" fill="{colour}"/>')
    legend.append(f'<text class="small" x="{lx + 5 * STEP + 4}" y="{ly + 9}">More</text>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" viewBox="0 0 {svg_w} {svg_h}">
<title>{title or "Contribution graph"}</title>
<defs>
  <linearGradient id="fishBody" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#ffc857"/>
    <stop offset="1" stop-color="#ff6f61"/>
  </linearGradient>
  <clipPath id="box"><rect x="{-INSET_X + 1}" y="{-INSET_Y + 1}" width="{box_w - 2}" height="{box_h - 2}" rx="6"/></clipPath>
</defs>
<style>{''.join(css)}
.title{{fill:{th['title']};font:400 15px -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}}
.small{{font-size:11px}}</style>
<text class="title" x="1" y="19">{title}</text>
<rect x="0.5" y="{TITLE_H + 0.5}" width="{box_w}" height="{box_h}" rx="6" fill="none" stroke="{th['border']}"/>
<g transform="translate({INSET_X},{TITLE_H + INSET_Y})">
{''.join(labels)}
{''.join(rects)}
{''.join(ripples)}
<g clip-path="url(#box)"><g class="fish"><g transform="scale(1.3)">{FISH}</g></g></g>
</g>
{''.join(legend)}
</svg>
"""


def picture(rel, stem, alt):
    return (
        "<picture>\n"
        f'  <source media="(prefers-color-scheme: dark)" srcset="./{rel}/{stem}-dark.svg"/>\n'
        f'  <img src="./{rel}/{stem}-light.svg" alt="{alt}" width="100%"/>\n'
        "</picture>\n"
    )


def update_readme(path: str, past_years, out_dir: str):
    """Main chart (last year) + one collapsed section per earlier year, between FISH markers."""
    start, end = "<!-- FISH:START -->", "<!-- FISH:END -->"
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if start not in text or end not in text:
        print(f"{path}: FISH markers not found, README left unchanged")
        return
    rel = out_dir.strip("./")
    parts = [picture(rel, "fish", "Contribution graph with a fish eating the empty days")]
    for year, total in past_years:
        parts.append(
            f"<details>\n<summary>{year} · {total:,} contributions</summary>\n<br/>\n\n"
            + picture(rel, f"fish-{year}", f"{year} contribution graph")
            + "</details>\n"
        )
    block = "\n".join(parts)
    new = text[: text.index(start) + len(start)] + "\n" + block + text[text.index(end):]
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    print(f"updated {path}: last year + {len(past_years)} earlier year(s)")


def write_pair(out_dir, stem, weeks, title):
    for name in THEMES:
        path = os.path.join(out_dir, f"{stem}-{name}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(build_svg(weeks, name, title))
        print(f"wrote {path}  ({os.path.getsize(path) / 1024:.0f} KB)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.getenv("GITHUB_USER", ""))
    ap.add_argument("--out", default="dist")
    ap.add_argument("--readme", help="README to update between FISH markers")
    ap.add_argument("--max-years", type=int, default=0,
                    help="how many earlier calendar years to add as collapsed charts (0 = only the last 12 months)")
    ap.add_argument("--demo", action="store_true", help="use random data instead of the GitHub API")
    args = ap.parse_args()

    this_year = dt.date.today().year
    if args.demo:
        last = demo_last_year()
        past = list(range(this_year - 1, this_year - 1 - args.max_years, -1))
        get = demo_year
    else:
        # A personal token sees private contributions; the Actions bot token does not.
        token = os.getenv("GH_PAT") or os.getenv("GITHUB_TOKEN")
        if not (token and args.user):
            raise SystemExit("Set GH_PAT (or GITHUB_TOKEN) and --user (or use --demo).")
        print("using", "GH_PAT (personal token)" if os.getenv("GH_PAT") else "GITHUB_TOKEN (public contributions only)")
        last = fetch_last_year(args.user, token)
        created = graphql(CREATED_QUERY, {"login": args.user}, token)["user"]["createdAt"]
        past = list(range(this_year - 1, int(created[:4]) - 1, -1))[: args.max_years]
        get = lambda y: fetch_year(args.user, token, y)

    os.makedirs(args.out, exist_ok=True)

    # remove year charts that are no longer shown (e.g. old fish-2025-*.svg)
    keep = {f"fish-{y}-{name}.svg" for y in past for name in THEMES}
    for fname in os.listdir(args.out):
        if re.fullmatch(r"fish-\d{4}-(light|dark)\.svg", fname) and fname not in keep:
            os.remove(os.path.join(args.out, fname))
            print(f"removed {os.path.join(args.out, fname)}")

    # 1) main chart: the last 12 months, like the GitHub profile
    weeks, total = last
    write_pair(args.out, "fish", weeks, f"{total:,} contributions in the last year")

    # 2) earlier calendar years
    entries = []
    for year in past:
        weeks, total = get(year)
        write_pair(args.out, f"fish-{year}", weeks, f"{total:,} contributions in {year}")
        entries.append((year, total))

    if args.readme:
        update_readme(args.readme, entries, args.out)


if __name__ == "__main__":
    main()
