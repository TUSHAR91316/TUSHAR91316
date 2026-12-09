#!/usr/bin/env python3
"""Generate an animated "Year Wrapped" SVG card from live GitHub data.

Pure SVG + CSS/SMIL animation, so it plays inside a GitHub README <img>.
Run locally with:  GITHUB_TOKEN=$(gh auth token) python year_wrapped.py
"""
from __future__ import annotations

import collections
import datetime as dt
import html
import math
import os
import sys
from typing import Dict, List, Tuple

import requests

# ==========================================
# Configuration
# ==========================================
USER = os.getenv("GITHUB_USERNAME", "TUSHAR91316")
TOKEN = os.getenv("GITHUB_TOKEN")
YEAR = int(os.getenv("WRAPPED_YEAR", "2026"))
DISPLAY_NAME = "Tushar Choudhary"
OUT_PATH = os.getenv("WRAPPED_OUT", f"wrapped-{YEAR}.svg")

# Hand-written highlights. "{oss_count}" and "{oss_repos}" are filled from live data.
# icon: star | merge | apps
MILESTONES: List[Tuple[str, str, str]] = [
    ("star", "Patent published", "FarmCast: ML crop-yield forecasting, Indian patent (June 2026)"),
    ("merge", "{oss_count} upstream merges", "Shipped into {oss_repos}"),
    ("apps", "6 apps live", "Native Windows apps on the Microsoft Store as Byte-Labs"),
]

LANG_COLORS: Dict[str, str] = {
    "Python": "#FFD43B", "Kotlin": "#A97BFF", "TypeScript": "#3178C6", "Go": "#00ADD8",
    "Rust": "#DEA584", "Dart": "#00B4AB", "JavaScript": "#F1E05A", "C++": "#F34B7D",
    "C": "#555555", "Java": "#B07219", "C#": "#178600", "HTML": "#E34C26", "CSS": "#663399",
    "Shell": "#89E051", "PowerShell": "#012456", "Swift": "#F05138", "Other": "#6E7681",
}

# Palette (GitHub dark)
BG, CARD, BORDER = "#0D1117", "#161B22", "#30363D"
TEXT, MUTED, SOFT = "#E6EDF3", "#8B949E", "#C9D1D9"
GREEN, CYAN, PURPLE, GOLD, PINK = "#3FB950", "#39C5CF", "#A371F7", "#F2CC60", "#F778BA"
HEAT = ["#161B22", "#0E4429", "#006D32", "#26A641", "#39D353"]
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"

W = 900

# ==========================================
# Data
# ==========================================
SESSION = requests.Session()
SESSION.headers.update({"Accept": "application/vnd.github+json"})
if TOKEN:
    SESSION.headers["Authorization"] = f"Bearer {TOKEN}"


def gql(query: str, variables: dict) -> dict:
    r = SESSION.post("https://api.github.com/graphql", json={"query": query, "variables": variables}, timeout=30)
    r.raise_for_status()
    body = r.json()
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]


def rest(url: str, **params) -> list | dict:
    r = SESSION.get(f"https://api.github.com{url}", params=params, timeout=30)
    r.raise_for_status()
    return r.json()


CONTRIB_QUERY = """
query($login:String!,$from:DateTime!,$to:DateTime!){
  user(login:$login){
    contributionsCollection(from:$from,to:$to){
      totalPullRequestContributions totalIssueContributions
      totalPullRequestReviewContributions totalRepositoryContributions
      commitContributionsByRepository(maxRepositories:8){
        repository{ name isPrivate } contributions{ totalCount }
      }
      contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount weekday } } }
    }
  }
}"""


def collect() -> dict:
    today = dt.datetime.now(dt.timezone.utc).date()
    year_end = dt.date(YEAR, 12, 31)
    as_of = min(today, year_end)
    final = today > year_end

    c = gql(CONTRIB_QUERY, {
        "login": USER,
        "from": f"{YEAR}-01-01T00:00:00Z",
        "to": f"{YEAR}-12-31T23:59:59Z",
    })["user"]["contributionsCollection"]

    weeks = []
    for w in c["contributionCalendar"]["weeks"]:
        days = [(dt.date.fromisoformat(d["date"]), d["contributionCount"], d["weekday"]) for d in w["contributionDays"]]
        days = [d for d in days if d[0].year == YEAR]
        if days:
            weeks.append(days)
    flat = [d for w in weeks for d in w if d[0] <= as_of]

    longest = run = 0
    for _, n, _ in flat:
        run = run + 1 if n else 0
        longest = max(longest, run)
    best = max(flat, key=lambda d: d[1])
    monthly = [0] * 12
    for d, n, _ in flat:
        monthly[d.month - 1] += n

    # Merged PRs into other people's projects this year
    q = f"author:{USER} is:pr is:merged -user:{USER} merged:{YEAR}-01-01..{YEAR}-12-31"
    search = rest("/search/issues", q=q, per_page=100)
    oss_repo_counts = collections.Counter(i["repository_url"].split("/")[-1] for i in search["items"])

    # Own public repos: created this year + languages of repos touched this year
    repos, page = [], 1
    while True:
        batch = rest(f"/users/{USER}/repos", per_page=100, page=page, type="owner")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]
    created = [r for r in own if r["created_at"].startswith(str(YEAR))]
    langs: collections.Counter = collections.Counter()
    for r in own:
        if r["pushed_at"] and r["pushed_at"][:4] == str(YEAR):
            langs.update(rest(f"/repos/{USER}/{r['name']}/languages"))

    top_repos = [
        (x["repository"]["name"], x["contributions"]["totalCount"])
        for x in c["commitContributionsByRepository"]
        if not x["repository"]["isPrivate"]
    ][:5]

    return {
        "as_of": as_of, "final": final, "weeks": weeks,
        "total": c["contributionCalendar"]["totalContributions"],
        "active": sum(1 for d in flat if d[1]), "elapsed": len(flat),
        "longest": longest, "best": best, "monthly": monthly,
        "prs": c["totalPullRequestContributions"], "reviews": c["totalPullRequestReviewContributions"],
        "issues": c["totalIssueContributions"],
        "oss_count": search["total_count"], "oss_repos": [n for n, _ in oss_repo_counts.most_common()],
        "new_repos": len(created), "langs": langs, "top_repos": top_repos,
    }


# ==========================================
# SVG helpers
# ==========================================
class Doc:
    def __init__(self) -> None:
        self.keyframes: Dict[str, str] = {}
        self._id = 0

    def uid(self, prefix: str) -> str:
        self._id += 1
        return f"{prefix}{self._id}"

    def kf(self, name: str, body: str) -> str:
        self.keyframes[name] = f"@keyframes {name}{{{body}}}"
        return name


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def f(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def odometer(doc: Doc, value: int, x: float, y: float, size: float, delay: float,
             fill: str = TEXT, weight: int = 800) -> Tuple[str, float]:
    """Slot-machine digits that spin a full turn and land on the value."""
    s = f"{value:,}"
    dw, cw = size * 0.6, size * 0.28
    widths = [dw if ch.isdigit() else cw for ch in s]
    total = sum(widths)
    lh = size * 1.2
    cid = doc.uid("clip")
    out = [f'<clipPath id="{cid}"><rect x="{f(x - 4)}" y="{f(y - size * 0.86)}" '
           f'width="{f(total + 8)}" height="{f(size * 1.08)}"/></clipPath>',
           f'<g clip-path="url(#{cid})" font-size="{f(size)}" font-weight="{weight}" fill="{fill}" '
           f'text-anchor="middle" class="tab fi" style="animation-delay:{delay:.2f}s">']
    cx, di = x, 0
    for ch, w in zip(s, widths):
        mid = f(cx + w / 2)
        if ch.isdigit():
            target = 10 + int(ch)
            shift = target * lh
            name = doc.kf(f"spin{int(round(shift * 10))}", f"from{{transform:translateY(0)}}to{{transform:translateY(-{f(shift)}px)}}")
            stack = "".join(f'<text x="{mid}" y="{f(y + k * lh)}">{k % 10}</text>' for k in range(target + 1))
            dur = 1.5 + 0.22 * di
            out.append(f'<g style="animation:{name} {dur:.2f}s cubic-bezier(.12,.9,.18,1) {delay:.2f}s both">{stack}</g>')
            di += 1
        else:
            out.append(f'<text x="{mid}" y="{f(y)}" class="fi" style="animation-delay:{delay + 0.6:.2f}s">{esc(ch)}</text>')
        cx += w
    out.append("</g>")
    return "".join(out), total


def section_title(text: str, x: float, y: float, delay: float, anchor: str = "start") -> str:
    line_x = x if anchor == "start" else x - 36
    return (f'<g class="fu" style="animation-delay:{delay:.2f}s">'
            f'<text x="{f(x)}" y="{f(y)}" font-size="12" font-weight="700" letter-spacing="3" fill="{MUTED}" '
            f'text-anchor="{anchor}">{esc(text)}</text>'
            f'<rect x="{f(line_x)}" y="{f(y + 9)}" width="36" height="2" rx="1" fill="url(#accent)"/></g>')


def card(x: float, y: float, w: float, h: float, delay: float, rx: float = 16) -> str:
    return (f'<rect class="fu" style="animation-delay:{delay:.2f}s" x="{f(x)}" y="{f(y)}" width="{f(w)}" '
            f'height="{f(h)}" rx="{rx}" fill="{CARD}" fill-opacity=".72" stroke="url(#edge)"/>')


def wrap(text: str, limit: int) -> List[str]:
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > limit:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    return lines


def icon(kind: str, cx: float, cy: float, color: str) -> str:
    if kind == "star":
        pts = []
        for i in range(10):
            r = 11 if i % 2 == 0 else 4.6
            a = -math.pi / 2 + i * math.pi / 5
            pts.append(f"{f(cx + r * math.cos(a))},{f(cy + r * math.sin(a))}")
        return f'<polygon points="{" ".join(pts)}" fill="{color}"/>'
    if kind == "merge":
        return (f'<g fill="none" stroke="{color}" stroke-width="2.2" stroke-linecap="round">'
                f'<circle cx="{f(cx - 5)}" cy="{f(cy - 8)}" r="3"/><circle cx="{f(cx - 5)}" cy="{f(cy + 8)}" r="3"/>'
                f'<circle cx="{f(cx + 7)}" cy="{f(cy + 2)}" r="3"/><path d="M{f(cx - 5)},{f(cy - 5)} V{f(cy + 5)}"/>'
                f'<path d="M{f(cx - 5)},{f(cy - 4)} C{f(cx - 5)},{f(cy + 2)} {f(cx + 7)},{f(cy - 4)} {f(cx + 7)},{f(cy - 1)}"/></g>')
    return "".join(f'<rect x="{f(cx - 10 + dx)}" y="{f(cy - 10 + dy)}" width="8.5" height="8.5" rx="2" fill="{color}"/>'
                   for dx in (0, 11.5) for dy in (0, 11.5))


# ==========================================
# Render
# ==========================================
def render(d: dict) -> str:
    doc = Doc()
    parts: List[str] = []
    add = parts.append
    as_of: dt.date = d["as_of"]
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    H = 1770

    # ---------- Header ----------
    add(f'<text class="fu" x="40" y="60" font-size="12.5" font-weight="700" letter-spacing="4" fill="{MUTED}">'
        f'{esc(DISPLAY_NAME.upper())}  ·  YEAR IN CODE</text>')
    status = "FINAL CUT" if d["final"] else f"LIVE · {months[as_of.month - 1].upper()} {as_of.day}"
    dot_color = GOLD if d["final"] else GREEN
    pill_w = 26 + len(status) * 7.6
    px = 860 - pill_w
    add(f'<g class="fu" style="animation-delay:.2s"><rect x="{f(px)}" y="38" width="{f(pill_w)}" height="28" rx="14" '
        f'fill="{CARD}" stroke="{BORDER}"/>'
        f'<circle cx="{f(px + 15)}" cy="52" r="4" fill="{dot_color}"/>'
        f'<circle class="ping" cx="{f(px + 15)}" cy="52" r="4" fill="none" stroke="{dot_color}" stroke-width="2"/>'
        f'<text x="{f(px + 26)}" y="56.5" font-size="11.5" font-weight="700" letter-spacing="1.2" fill="{SOFT}">{esc(status)}</text></g>')

    add(f'<g class="rise" style="animation-delay:.15s">'
        f'<text x="32" y="180" font-size="132" font-weight="900" letter-spacing="-6" fill="url(#year)">{YEAR}</text>'
        f'<text x="32" y="180" font-size="132" font-weight="900" letter-spacing="-6" fill="url(#shine)">{YEAR}</text></g>')
    add(f'<g class="fu" style="animation-delay:.55s">'
        f'<text x="352" y="128" font-size="46" font-weight="200" letter-spacing="14" fill="{TEXT}">WRAPPED</text>'
        f'<text x="354" y="162" font-size="15.5" fill="{MUTED}">A year of building, shipping and contributing in the open.</text></g>')
    add(f'<path class="draw" style="animation-delay:.8s" pathLength="1" d="M40,214 H860" stroke="url(#accent)" stroke-width="1.5" fill="none"/>')

    # ---------- Hero ----------
    hy = 240
    add(card(40, hy, 820, 132, 0.7, rx=20))
    num, nw = odometer(doc, d["total"], 72, hy + 92, 76, 0.9)
    add(num)
    add(f'<g class="fu" style="animation-delay:1.3s">'
        f'<text x="{f(72 + nw + 20)}" y="{hy + 62}" font-size="24" font-weight="700" fill="{TEXT}">contributions</text>'
        f'<text x="{f(72 + nw + 20)}" y="{hy + 90}" font-size="14.5" fill="{MUTED}">in {YEAR}, public and private</text></g>')
    pct = round(100 * d["active"] / max(d["elapsed"], 1))
    ring = doc.kf(f"ring{pct}", f"from{{stroke-dasharray:0 100}}to{{stroke-dasharray:{pct} 100}}")
    rcx, rcy = 800, hy + 66
    add(f'<g class="fu" style="animation-delay:1.1s">'
        f'<text x="{rcx - 62}" y="{hy + 60}" font-size="17" font-weight="700" fill="{TEXT}" text-anchor="end">{d["active"]} active days</text>'
        f'<text x="{rcx - 62}" y="{hy + 82}" font-size="13" fill="{MUTED}" text-anchor="end">out of {d["elapsed"]} so far</text>'
        f'<circle cx="{rcx}" cy="{rcy}" r="40" fill="none" stroke="#21262D" stroke-width="9"/>'
        f'<circle cx="{rcx}" cy="{rcy}" r="40" fill="none" stroke="url(#accent)" stroke-width="9" stroke-linecap="round" '
        f'pathLength="100" transform="rotate(-90 {rcx} {rcy})" style="animation:{ring} 2s cubic-bezier(.16,1,.3,1) 1.3s both"/>'
        f'<text x="{rcx}" y="{rcy + 7}" font-size="20" font-weight="800" fill="{TEXT}" text-anchor="middle">{pct}%</text></g>')

    # ---------- Stat cards ----------
    best_date, best_n, _ = d["best"]
    oss_projects = len(d["oss_repos"])
    stats = [
        ("STREAK", GREEN, d["longest"], "days", "longest run without a break"),
        ("BUSIEST DAY", GOLD, best_n, "", f"contributions on {months[best_date.month - 1]} {best_date.day}"),
        ("UPSTREAM", PURPLE, d["oss_count"], "PRs", f"merged into {oss_projects} open-source project{'s' * (oss_projects != 1)}"),
        ("PULL REQUESTS", CYAN, d["prs"], "", "opened this year"),
        ("CODE REVIEWS", PINK, d["reviews"], "", "pull requests reviewed"),
        ("NEW REPOS", GREEN, d["new_repos"], "", "public projects started"),
    ]
    cw, ch, gap = 260, 120, 20
    for i, (cap, color, val, unit, sub) in enumerate(stats):
        cx = 40 + (i % 3) * (cw + gap)
        cy = 400 + (i // 3) * (ch + gap)
        delay = 1.2 + i * 0.12
        add(card(cx, cy, cw, ch, delay))
        add(f'<g class="fu" style="animation-delay:{delay + .1:.2f}s">'
            f'<circle cx="{cx + 28}" cy="{cy + 28}" r="4" fill="{color}"/>'
            f'<text x="{cx + 40}" y="{cy + 32}" font-size="11" font-weight="700" letter-spacing="2" fill="{color}">{cap}</text>'
            f'<text x="{cx + 24}" y="{cy + 102}" font-size="13.5" fill="{MUTED}">{esc(sub)}</text></g>')
        num, nw = odometer(doc, val, cx + 24, cy + 76, 44, delay + 0.2)
        add(num)
        if unit:
            add(f'<text class="fi" style="animation-delay:{delay + 1:.2f}s" x="{f(cx + 24 + nw + 8)}" y="{cy + 76}" '
                f'font-size="18" font-weight="600" fill="{MUTED}">{unit}</text>')

    # ---------- Monthly rhythm ----------
    my = 720
    add(section_title("MONTHLY RHYTHM", 40, my, 2.0))
    peak_i = max(range(12), key=lambda i: d["monthly"][i])
    add(f'<text class="fu" style="animation-delay:2.1s" x="860" y="{my}" font-size="13" fill="{MUTED}" text-anchor="end">'
        f'Peak month: <tspan fill="{GOLD}" font-weight="700">{months[peak_i]} · {d["monthly"][peak_i]:,}</tspan></text>')
    base, top = my + 190, my + 50
    max_m = max(d["monthly"]) or 1
    for k in (0.5, 1.0):
        gy = base - (base - top) * k
        add(f'<path class="fi" style="animation-delay:2.1s" d="M60,{f(gy)} H840" stroke="{BORDER}" stroke-dasharray="3 6" stroke-opacity=".6"/>')
    add(f'<path class="draw" style="animation-delay:2.0s" pathLength="1" d="M60,{base} H840" stroke="{BORDER}"/>')
    slot = 780 / 12
    pts = []
    for i, v in enumerate(d["monthly"]):
        bh = max((base - top) * v / max_m, 3 if v else 0)
        bx = 60 + i * slot + (slot - 36) / 2
        delay = 2.2 + i * 0.07
        fill = "url(#barPeak)" if i == peak_i else "url(#bar)"
        if bh:
            add(f'<rect class="grow" style="animation-delay:{delay:.2f}s" x="{f(bx)}" y="{f(base - bh)}" width="36" '
                f'height="{f(bh)}" rx="6" fill="{fill}"/>')
        add(f'<text class="fi" style="animation-delay:{delay + .6:.2f}s" x="{f(bx + 18)}" y="{f(base - bh - 10)}" '
            f'font-size="11" font-weight="600" fill="{GOLD if i == peak_i else SOFT}" text-anchor="middle">{v}</text>')
        future = dt.date(YEAR, i + 1, 1) > as_of
        add(f'<text class="fi" style="animation-delay:{delay:.2f}s" x="{f(bx + 18)}" y="{base + 22}" font-size="12" fill="{MUTED}" fill-opacity="{".4" if future else "1"}" '
            f'text-anchor="middle">{months[i]}</text>')
        pts.append((bx + 18, base - bh - 26))
    px_ = pts[peak_i][0]
    peak_top = base - (base - top) * d["monthly"][peak_i] / max_m
    add(f'<g class="fi" style="animation-delay:3.2s"><circle cx="{f(px_)}" cy="{f(peak_top - 30)}" r="3.5" fill="{GOLD}"/>'
        f'<circle class="ping" cx="{f(px_)}" cy="{f(peak_top - 30)}" r="3.5" fill="none" stroke="{GOLD}" stroke-width="1.5"/></g>')

    # ---------- Heatmap ----------
    hy0 = 990
    add(section_title(f"EVERY DAY OF {YEAR}", 40, hy0, 2.6))
    add(f'<text class="fu" style="animation-delay:2.7s" x="860" y="{hy0}" font-size="13" fill="{MUTED}" text-anchor="end">'
        f'{d["total"]:,} contributions · {d["active"]} active days</text>')
    nonzero = sorted(n for w in d["weeks"] for (day, n, _) in w if n and day <= as_of)

    def level(n: int) -> int:
        if not n:
            return 0
        if not nonzero:
            return 1
        q = [nonzero[int(len(nonzero) * p)] for p in (0.25, 0.5, 0.75)]
        return 1 + sum(n > t for t in q)

    step, cell = 15, 12
    weeks = d["weeks"]
    gx = (W - (len(weeks) * step - 3)) / 2
    gy = hy0 + 46
    last_month = None
    hot = sorted((n, day) for w in weeks for (day, n, _) in w if day <= as_of)[-7:]
    hot_days = {day for _, day in hot}
    cells = []
    for wi, week in enumerate(weeks):
        for day, n, wd in week:
            x, y = gx + wi * step, gy + wd * step
            if day.month != last_month and wd <= 6 and day.day <= 7:
                last_month = day.month
                cells.append(f'<text class="fi" style="animation-delay:{2.8 + wi * 0.022:.2f}s" x="{f(x)}" y="{gy - 10}" font-size="11" fill="{MUTED}">{months[day.month - 1]}</text>')
            if day > as_of:
                cells.append(f'<rect class="fi" style="animation-delay:{2.8 + (wi + wd) * 0.022:.2f}s" x="{f(x + .5)}" y="{f(y + .5)}" width="{cell - 1}" height="{cell - 1}" rx="2.5" '
                             f'fill="none" stroke="#21262D"/>')
                continue
            delay = 2.8 + (wi + wd) * 0.022
            cells.append(f'<rect class="pop" style="animation-delay:{delay:.2f}s" x="{f(x)}" y="{f(y)}" width="{cell}" '
                         f'height="{cell}" rx="2.5" fill="{HEAT[level(n)]}"><title>{day:%b %d}: {n}</title></rect>')
            if day in hot_days:
                cells.append(f'<rect class="tw" style="animation-delay:{4.5 + (wi % 7) * 0.6:.2f}s" x="{f(x - 1.5)}" '
                             f'y="{f(y - 1.5)}" width="{cell + 3}" height="{cell + 3}" rx="3.5" fill="none" '
                             f'stroke="{GREEN}" stroke-width="1.5"/>')
    add("".join(cells))
    ly = gy + 7 * step + 20
    legend = "".join(f'<rect x="{f(760 + i * 15)}" y="{ly - 10}" width="12" height="12" rx="2.5" fill="{c}"/>'
                     for i, c in enumerate(HEAT))
    add(f'<g class="fu" style="animation-delay:3.6s"><text x="752" y="{ly}" font-size="11" fill="{MUTED}" text-anchor="end">Less</text>'
        f'{legend}<text x="{760 + 5 * 15 + 4}" y="{ly}" font-size="11" fill="{MUTED}">More</text></g>')

    # ---------- Top repos + languages ----------
    ty = 1220
    add(section_title("WHERE THE COMMITS WENT", 40, ty, 3.4))
    add(section_title("LANGUAGES OF THE YEAR", 480, ty, 3.5))
    max_c = max((n for _, n in d["top_repos"]), default=1)
    for i, (name, n) in enumerate(d["top_repos"]):
        ry = ty + 46 + i * 42
        delay = 3.6 + i * 0.1
        bw = max(380 * n / max_c, 6)
        add(f'<g class="fu" style="animation-delay:{delay:.2f}s">'
            f'<text x="40" y="{ry}" font-size="14" font-weight="600" fill="{SOFT}">{esc(name)}</text>'
            f'<text x="420" y="{ry}" font-size="13" fill="{MUTED}" text-anchor="end" class="tab">{n} commits</text>'
            f'<rect x="40" y="{ry + 10}" width="380" height="7" rx="3.5" fill="#21262D"/></g>')
        add(f'<rect class="wide" style="animation-delay:{delay + .25:.2f}s" x="40" y="{ry + 10}" width="{f(bw)}" height="7" '
            f'rx="3.5" fill="url(#accent)"/>')

    total_b = sum(d["langs"].values()) or 1
    top_l = d["langs"].most_common(6)
    rest_b = total_b - sum(b for _, b in top_l)
    slices = [(n, b / total_b * 100) for n, b in top_l]
    if rest_b / total_b > 0.005:
        slices.append(("Other", rest_b / total_b * 100))
    dcx, dcy, r = 570, ty + 132, 72
    add(f'<circle class="fi" style="animation-delay:3.5s" cx="{dcx}" cy="{dcy}" r="{r}" fill="none" stroke="#21262D" stroke-width="20"/>')
    start = 0.0
    for i, (name, p) in enumerate(slices):
        color = LANG_COLORS.get(name, "#6E7681")
        seg = max(p - 0.8, 0.2)
        kf = doc.kf(f"arc{int(seg * 10)}", f"from{{stroke-dasharray:0 100}}to{{stroke-dasharray:{seg:.1f} 100}}")
        add(f'<circle cx="{dcx}" cy="{dcy}" r="{r}" fill="none" stroke="{color}" stroke-width="20" pathLength="100" '
            f'stroke-dashoffset="{-start:.1f}" transform="rotate(-90 {dcx} {dcy})" '
            f'style="animation:{kf} .9s cubic-bezier(.16,1,.3,1) {3.7 + i * 0.18:.2f}s both"/>')
        start += p
        lyy = ty + 52 + i * 28
        add(f'<g class="fu" style="animation-delay:{3.8 + i * 0.1:.2f}s"><circle cx="694" cy="{lyy - 4}" r="5" fill="{color}"/>'
            f'<text x="708" y="{lyy}" font-size="14" fill="{SOFT}">{esc(name)}</text>'
            f'<text x="860" y="{lyy}" font-size="13" fill="{MUTED}" text-anchor="end" class="tab">{p:.1f}%</text></g>')
    top_lang = slices[0][0] if slices else "Code"
    add(f'<g class="fi" style="animation-delay:4.4s"><text x="{dcx}" y="{dcy - 2}" font-size="17" font-weight="800" '
        f'fill="{TEXT}" text-anchor="middle">{esc(top_lang)}</text>'
        f'<text x="{dcx}" y="{dcy + 18}" font-size="11" fill="{MUTED}" text-anchor="middle" letter-spacing="1.5">TOP LANGUAGE</text></g>')

    # ---------- Milestones ----------
    ms_y = 1490
    add(section_title(f"{YEAR} MILESTONES", 40, ms_y, 4.2))
    repos_txt = ", ".join(d["oss_repos"][:3]) + (" and more" if len(d["oss_repos"]) > 3 else "")
    colors = [GOLD, PURPLE, CYAN]
    for i, (kind, title, sub) in enumerate(MILESTONES[:3]):
        title = title.format(oss_count=d["oss_count"], oss_repos=repos_txt)
        sub = sub.format(oss_count=d["oss_count"], oss_repos=repos_txt)
        mx, my2 = 40 + i * 280, ms_y + 26
        delay = 4.3 + i * 0.15
        add(card(mx, my2, 260, 122, delay))
        lines = "".join(f'<text x="{mx + 70}" y="{my2 + 64 + j * 18}" font-size="12.5" fill="{MUTED}">{esc(t)}</text>'
                        for j, t in enumerate(wrap(sub, 29)[:3]))
        add(f'<g class="fu" style="animation-delay:{delay + .1:.2f}s">'
            f'<circle cx="{mx + 36}" cy="{my2 + 52}" r="21" fill="{colors[i]}" fill-opacity=".13" stroke="{colors[i]}" stroke-opacity=".35"/>'
            f'{icon(kind, mx + 36, my2 + 52, colors[i])}'
            f'<text x="{mx + 70}" y="{my2 + 40}" font-size="15.5" font-weight="700" fill="{TEXT}">{esc(title)}</text>{lines}</g>')

    # ---------- Footer ----------
    stamp = f"{months[as_of.month - 1]} {as_of.day}, {as_of.year}"
    note = "Final numbers" if d["final"] else f"Refreshed daily until Dec 31 · updated {stamp}"
    add(f'<g class="fu" style="animation-delay:4.8s">'
        f'<text x="450" y="{H - 66}" font-size="24" font-weight="800" fill="url(#year)" text-anchor="middle">'
        f'On to {YEAR + 1}.</text>'
        f'<text x="450" y="{H - 40}" font-size="11.5" fill="{MUTED}" text-anchor="middle" letter-spacing=".5">'
        f'Built from live GitHub data · {esc(note)}</text></g>')

    # ---------- Assemble ----------
    css = f"""
    text{{font-family:{FONT}}}
    .tab{{font-variant-numeric:tabular-nums}}
    .fu{{animation:fu 1s cubic-bezier(.16,1,.3,1) both}}
    .fi{{animation:fi .8s ease both}}
    .rise{{animation:rise 1.4s cubic-bezier(.16,1,.3,1) both}}
    .draw{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 1.4s cubic-bezier(.65,0,.35,1) forwards}}
    .grow{{transform-box:fill-box;transform-origin:50% 100%;animation:grow 1.1s cubic-bezier(.16,1,.3,1) both}}
    .wide{{transform-box:fill-box;transform-origin:0 50%;animation:wide 1.2s cubic-bezier(.16,1,.3,1) both}}
    .pop{{transform-box:fill-box;transform-origin:center;animation:pop .55s cubic-bezier(.34,1.56,.64,1) both}}
    .tw{{opacity:0;animation:tw 4.2s ease-in-out infinite}}
    .ping{{transform-box:fill-box;transform-origin:center;animation:ping 2.2s cubic-bezier(0,0,.2,1) infinite}}
    .orb{{animation:drift 22s ease-in-out infinite alternate}}
    .orb2{{animation:drift2 26s ease-in-out infinite alternate}}
    .orb3{{animation:drift3 30s ease-in-out infinite alternate}}
    @keyframes fu{{from{{opacity:0;transform:translateY(16px)}}to{{opacity:1;transform:none}}}}
    @keyframes fi{{from{{opacity:0}}to{{opacity:1}}}}
    @keyframes rise{{from{{opacity:0;transform:translateY(40px)}}to{{opacity:1;transform:none}}}}
    @keyframes draw{{to{{stroke-dashoffset:0}}}}
    @keyframes grow{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}
    @keyframes wide{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
    @keyframes pop{{from{{opacity:0;transform:scale(.2)}}to{{opacity:1;transform:scale(1)}}}}
    @keyframes tw{{0%,100%{{opacity:0}}50%{{opacity:.9}}}}
    @keyframes ping{{0%{{transform:scale(1);opacity:.9}}80%,100%{{transform:scale(3.2);opacity:0}}}}
    @keyframes drift{{to{{transform:translate(120px,180px)}}}}
    @keyframes drift2{{to{{transform:translate(-160px,120px)}}}}
    @keyframes drift3{{to{{transform:translate(90px,-160px)}}}}
    {"".join(doc.keyframes.values())}
    @media (prefers-reduced-motion:reduce){{*{{animation-duration:.01s!important;animation-delay:0s!important;animation-iteration-count:1!important}}}}
    """
    defs = f"""
    <linearGradient id="year" x1="0" y1="0" x2="420" y2="0" gradientUnits="userSpaceOnUse" spreadMethod="repeat">
      <stop offset="0" stop-color="{GREEN}"/><stop offset=".33" stop-color="{CYAN}"/>
      <stop offset=".66" stop-color="{PURPLE}"/><stop offset="1" stop-color="{GREEN}"/>
      <animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="420 0" dur="7s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="shine" x1="-200" y1="0" x2="-80" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/>
      <stop offset="1" stop-color="#fff" stop-opacity="0"/>
      <animateTransform attributeName="gradientTransform" type="translate" values="0 0;0 0;600 0" keyTimes="0;.6;1" dur="5s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{GREEN}"/><stop offset=".5" stop-color="{CYAN}"/><stop offset="1" stop-color="{PURPLE}"/>
    </linearGradient>
    <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".5" stop-color="#fff" stop-opacity=".04"/>
      <stop offset="1" stop-color="{PURPLE}" stop-opacity=".25"/>
    </linearGradient>
    <linearGradient id="bar" x1="0" y1="1" x2="0" y2="0">
      <stop offset="0" stop-color="#0E4429"/><stop offset="1" stop-color="{GREEN}"/>
    </linearGradient>
    <linearGradient id="barPeak" x1="0" y1="1" x2="0" y2="0">
      <stop offset="0" stop-color="#9E6A03"/><stop offset="1" stop-color="{GOLD}"/>
    </linearGradient>
    <filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="80"/></filter>
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="24"/></clipPath>
    """
    bg = (f'<g clip-path="url(#frame)"><rect width="{W}" height="{H}" fill="{BG}"/>'
          f'<g filter="url(#blur)" opacity=".38">'
          f'<circle class="orb" cx="120" cy="80" r="190" fill="{GREEN}" fill-opacity=".55"/>'
          f'<circle class="orb2" cx="780" cy="260" r="200" fill="{PURPLE}" fill-opacity=".6"/>'
          f'<circle class="orb3" cx="300" cy="1050" r="220" fill="{CYAN}" fill-opacity=".35"/>'
          f'<circle class="orb" cx="760" cy="1450" r="200" fill="{PURPLE}" fill-opacity=".35"/>'
          f'</g></g>'
          f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="24" fill="none" stroke="{BORDER}"/>')
    title = f"{DISPLAY_NAME}: {YEAR} Wrapped"
    desc = (f"{d['total']:,} contributions, {d['active']} active days, {d['longest']}-day longest streak, "
            f"{d['oss_count']} pull requests merged upstream in {YEAR}.")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-labelledby="t d"><title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>'
            f'<style>{css}</style><defs>{defs}</defs>{bg}{"".join(parts)}</svg>\n')


def main() -> int:
    if not TOKEN:
        print("GITHUB_TOKEN is required (GraphQL API).", file=sys.stderr)
        return 1
    data = collect()
    svg = render(data)
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg)
    print(f"Wrote {OUT_PATH} ({len(svg) / 1024:.0f} KB): {data['total']} contributions, "
          f"{data['active']}/{data['elapsed']} active days, streak {data['longest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
