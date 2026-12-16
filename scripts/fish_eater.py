#!/usr/bin/env python3
"""
fish_eater.py — draws your GitHub contribution grid as an animated SVG in which
a small fish swims around and eats every *blank* day, trailing bubbles and
water droplets. Filled days (your contributions) are left untouched.

Usage
  python scripts/fish_eater.py --user ayushiraj02 --out dist      # live data (needs GITHUB_TOKEN)
  python scripts/fish_eater.py --demo --out dist                  # random demo data, no token

Outputs
  dist/fish-light.svg  and  dist/fish-dark.svg

Standard library only — no pip installs needed.
"""
import argparse
import datetime as dt
import json
import math
import os
import random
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
# One hue (teal) in different shades
THEMES = {
    "light": {
        "levels": ["#ebf2f1", "#b7e4dc", "#5fbfb0", "#1f8f80", "#0f5c54"],
        "text": "#4a6964",
        "bubble": "#1f8f80",
        "drop": "#5fbfb0",
        "ripple": "#5fbfb0",
        "body1": "#2aa898", "body2": "#0f5c54", "fin": "#0f766e",
        "stripe": "#b7e4dc", "pupil": "#042f2e", "eye_ring": "#0f5c54",
    },
    "dark": {
        "levels": ["#15201f", "#134e4a", "#0f766e", "#14b8a6", "#5eead4"],
        "text": "#7f9e99",
        "bubble": "#5eead4",
        "drop": "#2dd4bf",
        "ripple": "#14b8a6",
        "body1": "#99f6e4", "body2": "#14b8a6", "fin": "#2dd4bf",
        "stripe": "#0f766e", "pupil": "#042f2e", "eye_ring": "#0f766e",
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
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionLevel } }
      }
    }
  }
}"""


# ------------------------------------------------------------------ data ----
def fetch_calendar(user: str, token: str):
    """Return list of weeks; each week is a list of (date, weekday, level)."""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(f"GitHub API error: {payload['errors']}")
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [
        [(d["date"], d["weekday"], LEVEL_MAP.get(d["contributionLevel"], 0)) for d in w["contributionDays"]]
        for w in weeks
    ]


def demo_calendar(seed: int = 7):
    rnd = random.Random(seed)
    today = dt.date.today()
    start = today - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    weeks, day = [], start
    while day <= today:
        week = []
        for _ in range(7):
            if day > today:
                break
            busy = 0.55 if day.weekday() < 5 else 0.25
            lvl = rnd.choice([1, 1, 2, 2, 3, 4]) if rnd.random() < busy else 0
            week.append((day.isoformat(), (day.weekday() + 1) % 7, lvl))
            day += dt.timedelta(days=1)
        weeks.append(week)
    return weeks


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
  <g class="tail"><path d="M-8 0 L-16 -6.5 Q-13.5 0 -16 6.5 Z" fill="{fin}"/></g>
  <path d="M-4 -6 Q0.5 -12 6 -5.5 Z" fill="{fin}"/>
  <ellipse cx="0" cy="0" rx="10.5" ry="7.2" fill="url(#fishBody)"/>
  <path d="M-3 -6.2 Q-5.2 0 -3 6.2" stroke="{stripe}" stroke-width="1.3" fill="none"/>
  <path d="M-1 2.5 Q-4 6 -6.5 4.5 Q-4 3.2 -1 2.5 Z" fill="{fin}"/>
  <circle cx="5.2" cy="-2" r="2.6" fill="#ffffff" stroke="{eye_ring}" stroke-width=".5"/>
  <circle cx="5.9" cy="-1.8" r="1.45" fill="{pupil}"/>
  <circle cx="6.4" cy="-2.4" r=".5" fill="#ffffff"/>
  <g class="mouth"><path d="M9.2 1 Q10.6 1.9 9.4 2.8" stroke="{pupil}" stroke-width=".9" fill="none" stroke-linecap="round"/></g>
</g>
<g class="splash">
  <circle class="b b1" cx="11" cy="-7" r="1.6"/>
  <circle class="b b2" cx="8" cy="-10" r="1.1"/>
  <circle class="b b3" cx="13" cy="-11" r=".8"/>
  <path class="d d1" d="M0 -3.2 Q2 0 0 1.4 Q-2 0 0 -3.2 Z"/>
  <path class="d d2" d="M0 -3.2 Q2 0 0 1.4 Q-2 0 0 -3.2 Z"/>
</g>"""


def build_svg(weeks, theme_name: str) -> str:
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
    labels, last_month = [], None
    for c, week in enumerate(weeks):
        if not week:
            continue
        d = dt.date.fromisoformat(week[0][0])
        if d.month != last_month and c < n_cols - 2:
            if last_month is not None or d.day <= 7:
                labels.append(
                    f'<text x="{PAD_L + c * STEP}" y="{PAD_T - 9}">{d.strftime("%b")}</text>'
                )
            last_month = d.month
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
.b{{fill:{th['bubble']};fill-opacity:.2;stroke:{th['bubble']};stroke-width:.8;animation:rise 1.6s ease-out infinite}}
.b2{{animation-delay:-.55s}} .b3{{animation-delay:-1.1s}}
@keyframes rise{{0%{{transform:translate(0,4px);opacity:0}}20%{{opacity:1}}100%{{transform:translate(3px,-12px);opacity:0}}}}
.d{{fill:{th['drop']};opacity:.85}}
.d1{{animation:drip1 1.3s ease-in-out infinite}}
.d2{{animation:drip2 1.3s ease-in-out infinite;animation-delay:-.65s}}
@keyframes drip1{{0%{{transform:translate(-6px,-10px) scale(.6);opacity:0}}40%{{opacity:.9}}100%{{transform:translate(-13px,-15px) scale(1);opacity:0}}}}
@keyframes drip2{{0%{{transform:translate(4px,11px) rotate(180deg) scale(.6);opacity:0}}40%{{opacity:.9}}100%{{transform:translate(-3px,16px) rotate(180deg) scale(1);opacity:0}}}}
@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}
"""
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<title>Fish eating blank contribution days</title>
<defs>
  <linearGradient id="fishBody" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{th['body1']}"/>
    <stop offset="1" stop-color="{th['body2']}"/>
  </linearGradient>
</defs>
<style>{''.join(css)}</style>
{''.join(labels)}
{''.join(rects)}
{''.join(ripples)}
<g class="fish"><g transform="scale(1.3)">{FISH.format(**th)}</g></g>
</svg>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.getenv("GITHUB_USER", ""))
    ap.add_argument("--out", default="dist")
    ap.add_argument("--demo", action="store_true", help="use random data instead of the GitHub API")
    args = ap.parse_args()

    if args.demo:
        weeks = demo_calendar()
    else:
        token = os.getenv("GITHUB_TOKEN")
        if not (token and args.user):
            raise SystemExit("Set GITHUB_TOKEN and --user (or use --demo).")
        weeks = fetch_calendar(args.user, token)

    os.makedirs(args.out, exist_ok=True)
    for name in THEMES:
        path = os.path.join(args.out, f"fish-{name}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(build_svg(weeks, name))
        print(f"wrote {path}  ({os.path.getsize(path) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
