#!/usr/bin/env python3
"""Build the profile README's design assets: animated hero, app/project cards, divider and footer.

Everything is pure SVG + CSS/SMIL so it animates inside GitHub's <img> rendering.
Run from the repo root:  python assets/build_assets.py
"""
from __future__ import annotations

import html
import math
import os
from typing import List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))

BG, CARD, BORDER = "#0D1117", "#161B22", "#30363D"
TEXT, MUTED, SOFT = "#E6EDF3", "#8B949E", "#C9D1D9"
GREEN, CYAN, PURPLE, GOLD, PINK, BLUE, ORANGE = (
    "#3FB950", "#39C5CF", "#A371F7", "#F2CC60", "#F778BA", "#58A6FF", "#F0883E")
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'Cascadia Code',Consolas,monospace"

# ---------------------------------------------------------------- content
HERO_NAME = "Tushar Choudhary"
HERO_ROLES = [
    "backend systems that scale.",
    "native Windows & Android apps.",
    "private, on-device AI.",
    "secure peer-to-peer networks.",
]
HERO_STATS = [("6", "apps on the Microsoft Store"), ("1", "published patent"),
              ("16", "upstream PRs merged in 2026"), ("1,430", "contributions in 2026")]

# slug, name, category, color, icon, description, tags
APPS = [
    ("void-player", "Void Player", "Music", PURPLE, "play",
     "High-fidelity local music player with lossless FLAC/WAV, gapless playback and a tiny memory footprint.",
     ["Microsoft Store", "F-Droid", "Open source"]),
    ("omnidesk", "OmniDesk", "Productivity", CYAN, "island",
     "A dynamic-island HUD for Windows 11 with media controls and live CPU, RAM and battery telemetry.",
     ["Microsoft Store", "Windows 11"]),
    ("chrono-desk", "Chrono-Desk", "Productivity", GOLD, "clock",
     "Private, on-device activity recorder that rebuilds past work sessions from natural-language queries.",
     ["Microsoft Store", "On-device AI"]),
    ("netlens", "NetLens", "Developer tools", GREEN, "radar",
     "Real-time Windows network monitor with a connection inspector, latency analyzer and alert engine.",
     ["Microsoft Store", "Networking"]),
    ("file-pilot", "File Pilot", "Utilities", ORANGE, "folder",
     "Visual disk analyzer with safe junk cleanup and automated file triage.",
     ["Microsoft Store", "Windows"]),
    ("hexaword", "HexaWord", "Game", PINK, "hex",
     "A daily honeycomb word puzzle: find the words and discover the pangrams.",
     ["Microsoft Store", "Daily puzzle"]),
]

PROJECTS = [
    ("shadowlink", "ShadowLink", BLUE, "nodes",
     "Serverless decentralized VPN with multi-hop onion routing and a Kademlia DHT.",
     ["Go", "P2P", "DHT", "Onion routing"]),
    ("clearterms", "ClearTerms", PURPLE, "doc",
     "AI privacy-policy analyzer: multi-model agents flag risky and hidden clauses.",
     ["Python", "FastAPI", "Next.js", "Pydantic AI"]),
    ("konvert", "Konvert", CYAN, "swap",
     "Privacy-first file converter with on-device processing and VirusTotal scanning.",
     ["Flutter", "FastAPI", "Docker"]),
    ("ai-nids", "AI-Based NIDS", GREEN, "shield",
     "Hybrid CNN, autoencoder and rule-based intrusion detection; 95%+ accuracy on UNSW-NB15.",
     ["Python", "scikit-learn", "Streamlit"]),
    ("fault-tolerant-storage", "Fault-Tolerant Storage", GOLD, "stack",
     "Distributed file storage with triple replication that keeps serving through node failures.",
     ["Python", "Docker", "Replication"]),
    ("tcp-chatroom", "TCP/IP Chatroom", PINK, "chat",
     "Multi-threaded chat server with SSL/TLS encryption and synchronized broadcast.",
     ["Python", "Sockets", "TLS"]),
]


# ---------------------------------------------------------------- helpers
def esc(s: str) -> str:
    return html.escape(s, quote=True)


def n(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def wrap(text: str, limit: int) -> List[str]:
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > limit:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + ([cur] if cur else [])


BASE_CSS = f"""
text{{font-family:{FONT}}}
.fu{{animation:fu 1s cubic-bezier(.16,1,.3,1) both}}
.fi{{animation:fi .9s ease both}}
.ping{{transform-box:fill-box;transform-origin:center;animation:ping 2.2s cubic-bezier(0,0,.2,1) infinite}}
.orb{{animation:drift 20s ease-in-out infinite alternate}}
.orb2{{animation:drift2 24s ease-in-out infinite alternate}}
.float{{animation:float 6s ease-in-out infinite}}
@keyframes fu{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
@keyframes fi{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes ping{{0%{{transform:scale(1);opacity:.9}}80%,100%{{transform:scale(3);opacity:0}}}}
@keyframes drift{{to{{transform:translate(90px,40px)}}}}
@keyframes drift2{{to{{transform:translate(-110px,-30px)}}}}
@keyframes float{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-3px)}}}}
@media (prefers-reduced-motion:reduce){{*{{animation-duration:.01s!important;animation-delay:0s!important;animation-iteration-count:1!important}}}}
"""


def svg(w: int, h: int, title: str, body: str, css: str = "", defs: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{esc(title)}"><title>{esc(title)}</title><style>{BASE_CSS}{css}</style>'
            f'<defs>{defs}</defs>{body}</svg>\n')


def border_gradient(gid: str, color: str, dur: float) -> str:
    """A border gradient that slowly rotates, so the card edge catches the light."""
    return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{color}" stop-opacity=".75"/>'
            f'<stop offset=".35" stop-color="#ffffff" stop-opacity=".08"/>'
            f'<stop offset=".7" stop-color="#ffffff" stop-opacity=".04"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity=".45"/>'
            f'<animateTransform attributeName="gradientTransform" type="rotate" values="0 .5 .5;360 .5 .5" '
            f'dur="{dur}s" repeatCount="indefinite"/></linearGradient>')


def shine(gid: str, w: int, delay: float) -> str:
    return (f'<linearGradient id="{gid}" x1="-160" y1="0" x2="-40" y2="0" gradientUnits="userSpaceOnUse" '
            f'gradientTransform="rotate(12)">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".07"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="0"/>'
            f'<animateTransform attributeName="gradientTransform" type="translate" values="0 0;0 0;{w + 260} 0" '
            f'keyTimes="0;.7;1" dur="7s" begin="{delay}s" repeatCount="indefinite"/></linearGradient>')


def icon(kind: str, cx: float, cy: float, c: str) -> str:
    s = f'fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"'
    if kind == "play":
        bars = "".join(f'<rect x="{n(cx + 2 + i * 4.5)}" y="{n(cy - h / 2)}" width="2.6" height="{h}" rx="1.3" fill="{c}">'
                       f'<animate attributeName="height" values="{h};{h * .4:.1f};{h}" dur="{.9 + i * .23:.2f}s" repeatCount="indefinite"/>'
                       f'<animate attributeName="y" values="{n(cy - h / 2)};{n(cy - h * .2)};{n(cy - h / 2)}" dur="{.9 + i * .23:.2f}s" repeatCount="indefinite"/></rect>'
                       for i, h in enumerate((14, 20, 10)))
        return f'<path d="M{n(cx - 10)},{n(cy - 8)} L{n(cx - 1)},{cy} L{n(cx - 10)},{n(cy + 8)}Z" fill="{c}"/>{bars}'
    if kind == "island":
        return (f'<rect x="{n(cx - 13)}" y="{n(cy - 5)}" width="26" height="10" rx="5" fill="{c}"/>'
                f'<circle cx="{n(cx + 7)}" cy="{cy}" r="2" fill="{BG}"/><path d="M{n(cx - 14)},{n(cy + 11)} H{n(cx + 14)}" {s} stroke-opacity=".5"/>')
    if kind == "clock":
        return (f'<circle cx="{cx}" cy="{cy}" r="11" {s}/>'
                f'<path d="M{cx},{cy} V{n(cy - 7)}" {s}><animateTransform attributeName="transform" type="rotate" '
                f'from="0 {cx} {cy}" to="360 {cx} {cy}" dur="8s" repeatCount="indefinite"/></path>'
                f'<path d="M{cx},{cy} H{n(cx + 5)}" {s}/>')
    if kind == "radar":
        return (f'<circle cx="{cx}" cy="{cy}" r="11" {s} stroke-opacity=".5"/><circle cx="{cx}" cy="{cy}" r="5" {s} stroke-opacity=".5"/>'
                f'<path d="M{cx},{cy} L{n(cx + 11)},{cy}" {s}><animateTransform attributeName="transform" type="rotate" '
                f'from="0 {cx} {cy}" to="360 {cx} {cy}" dur="3s" repeatCount="indefinite"/></path><circle cx="{n(cx - 5)}" cy="{n(cy - 6)}" r="2" fill="{c}"/>')
    if kind == "folder":
        return (f'<path d="M{n(cx - 12)},{n(cy - 7)} h8 l3,3 h13 v13 h-24Z" {s}/>'
                f'<path d="M{n(cx - 6)},{n(cy + 3)} h12" {s}/>')
    if kind == "hex":
        pts = " ".join(f"{n(cx + 12 * math.cos(math.pi / 3 * i + math.pi / 6))},{n(cy + 12 * math.sin(math.pi / 3 * i + math.pi / 6))}" for i in range(6))
        return f'<polygon points="{pts}" {s}/><text x="{cx}" y="{n(cy + 4.5)}" font-size="13" font-weight="800" fill="{c}" text-anchor="middle">W</text>'
    if kind == "nodes":
        p = [(cx - 10, cy - 7), (cx + 10, cy - 9), (cx, cy + 1), (cx - 8, cy + 10), (cx + 11, cy + 9)]
        lines = "".join(f'<path d="M{n(p[a][0])},{n(p[a][1])} L{n(p[b][0])},{n(p[b][1])}" fill="none" stroke="{c}" stroke-width="1.6" stroke-linecap="round" stroke-opacity=".55"/>'
                        for a, b in ((0, 2), (1, 2), (2, 3), (2, 4), (0, 1), (3, 4)))
        return lines + "".join(f'<circle cx="{n(x)}" cy="{n(y)}" r="3" fill="{c}"/>' for x, y in p)
    if kind == "doc":
        return (f'<path d="M{n(cx - 9)},{n(cy - 12)} h12 l6,6 v18 h-18Z" {s}/>'
                f'<path d="M{n(cx - 4)},{n(cy + 2)} l3,3 l6,-7" {s}/>')
    if kind == "swap":
        return (f'<path d="M{n(cx - 11)},{n(cy - 5)} H{n(cx + 9)} M{n(cx + 4)},{n(cy - 10)} L{n(cx + 9)},{n(cy - 5)} L{n(cx + 4)},{cy}" {s}/>'
                f'<path d="M{n(cx + 11)},{n(cy + 6)} H{n(cx - 9)} M{n(cx - 4)},{n(cy + 1)} L{n(cx - 9)},{n(cy + 6)} L{n(cx - 4)},{n(cy + 11)}" {s}/>')
    if kind == "shield":
        return (f'<path d="M{cx},{n(cy - 12)} l10,4 v7 c0,7 -5,11 -10,13 c-5,-2 -10,-6 -10,-13 v-7Z" {s}/>'
                f'<path d="M{n(cx - 4)},{cy} l3,3 l5,-6" {s}/>')
    if kind == "stack":
        return "".join(f'<ellipse cx="{cx}" cy="{n(cy - 8 + i * 8)}" rx="11" ry="4" {s}/>' for i in range(3))
    if kind == "chat":
        return (f'<path d="M{n(cx - 12)},{n(cy - 9)} h17 a3,3 0 0 1 3,3 v8 a3,3 0 0 1 -3,3 h-9 l-5,4 v-4 h-3 a3,3 0 0 1 -3,-3 v-8 a3,3 0 0 1 3,-3Z" {s}/>'
                f'<circle cx="{n(cx - 6)}" cy="{n(cy - 2)}" r="1.4" fill="{c}"/><circle cx="{n(cx - 1)}" cy="{n(cy - 2)}" r="1.4" fill="{c}"/><circle cx="{n(cx + 4)}" cy="{n(cy - 2)}" r="1.4" fill="{c}"/>')
    return ""


def chips(tags: List[str], x: float, y: float, color: str, max_x: float) -> str:
    out, cx = [], x
    for t in tags:
        w = len(t) * 6.7 + 20
        if cx + w > max_x:
            break
        out.append(f'<rect x="{n(cx)}" y="{n(y)}" width="{n(w)}" height="24" rx="12" fill="{color}" fill-opacity=".1" '
                   f'stroke="{color}" stroke-opacity=".35"/>'
                   f'<text x="{n(cx + w / 2)}" y="{n(y + 16)}" font-size="11.5" font-weight="600" fill="{SOFT}" '
                   f'text-anchor="middle">{esc(t)}</text>')
        cx += w + 8
    return "".join(out)


def card(w: int, h: int, idx: int, name: str, kicker: str, color: str, icon_kind: str, desc: str,
         tags: List[str], wrap_at: int) -> str:
    delay = idx * 0.12
    defs = (border_gradient("edge", color, 14 + idx * 2) + shine("shine", w, idx * 1.1) +
            f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{CARD}"/>'
            f'<stop offset="1" stop-color="{BG}"/></linearGradient>'
            f'<radialGradient id="glow" cx="0" cy="0" r="1"><stop offset="0" stop-color="{color}" stop-opacity=".28"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="cl"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18"/></clipPath>')
    desc_lines = "".join(f'<text x="26" y="{112 + i * 22}" font-size="15.5" fill="{SOFT}" fill-opacity=".72">{esc(t)}</text>'
                         for i, t in enumerate(wrap(desc, wrap_at)[:3]))
    body = (f'<g class="fu" style="animation-delay:{delay:.2f}s">'
            f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18" fill="url(#bg)"/>'
            f'<g clip-path="url(#cl)"><circle class="orb" cx="40" cy="30" r="150" fill="url(#glow)"/>'
            f'<rect width="{w}" height="{h}" fill="url(#shine)"/></g>'
            f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18" fill="none" stroke="url(#edge)" stroke-width="1.4"/>'
            f'<g class="float"><rect x="24" y="24" width="52" height="52" rx="15" fill="{color}" fill-opacity=".12" '
            f'stroke="{color}" stroke-opacity=".4"/>{icon(icon_kind, 50, 50, color)}</g>'
            f'<text x="92" y="48" font-size="21" font-weight="800" fill="{TEXT}">{esc(name)}</text>'
            f'<text x="92" y="70" font-size="11" font-weight="700" letter-spacing="1.8" fill="{color}">{esc(kicker.upper())}</text>'
            f'<g transform="translate({w - 44},28)"><circle cx="12" cy="12" r="13" fill="#ffffff" fill-opacity=".05" stroke="{BORDER}"/>'
            f'<path d="M8,16 L16,8 M10,8 H16 V14" fill="none" stroke="{SOFT}" stroke-width="1.8" stroke-linecap="round"/></g>'
            f'{desc_lines}{chips(tags, 26, h - 46, color, w - 20)}</g>')
    return svg(w, h, f"{name}: {desc}", body, defs=defs)


def hero() -> str:
    W, H = 900, 330
    roles_css = "".join(f".r{i}{{animation:roll 12s ease-in-out {i * 3}s infinite both}}" for i in range(len(HERO_ROLES)))
    css = ("@keyframes roll{0%{opacity:0;transform:translateY(16px)}3%,22%{opacity:1;transform:none}"
           "25%,100%{opacity:0;transform:translateY(-16px)}}" + roles_css +
           ".name{animation:fu 1.2s cubic-bezier(.16,1,.3,1) .1s both}")
    defs = f"""
    <linearGradient id="nameG" x1="0" y1="0" x2="700" y2="0" gradientUnits="userSpaceOnUse" spreadMethod="reflect">
      <stop offset="0" stop-color="#ffffff"/><stop offset=".45" stop-color="#E6EDF3"/><stop offset=".75" stop-color="{CYAN}"/>
      <stop offset="1" stop-color="{PURPLE}"/>
      <animateTransform attributeName="gradientTransform" type="translate" values="0 0;-500 0;0 0" dur="12s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="roleG" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{GREEN}"/><stop offset=".5" stop-color="{CYAN}"/><stop offset="1" stop-color="{PURPLE}"/>
    </linearGradient>
    <linearGradient id="line" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{GREEN}" stop-opacity="0"/><stop offset=".5" stop-color="{CYAN}"/><stop offset="1" stop-color="{PURPLE}" stop-opacity="0"/>
    </linearGradient>
    <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="#ffffff" fill-opacity=".09"/></pattern>
    <radialGradient id="fade" cx=".7" cy=".3" r=".8"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
    <mask id="m"><rect width="{W}" height="{H}" fill="url(#fade)"/></mask>
    <filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="60"/></filter>
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="24"/></clipPath>
    {border_gradient("edge", CYAN, 18)}
    """
    stats = []
    sw = 820 / len(HERO_STATS)
    for i, (num, label) in enumerate(HERO_STATS):
        x = 40 + i * sw
        sep = f'<path d="M{n(x)},252 V296" stroke="{BORDER}"/>' if i else ""
        stats.append(f'<g class="fu" style="animation-delay:{.9 + i * .12:.2f}s">{sep}'
                     f'<text x="{n(x + (22 if i else 8))}" y="276" font-size="28" font-weight="800" fill="url(#roleG)">{num}</text>'
                     f'<text x="{n(x + (22 if i else 8))}" y="296" font-size="12.5" fill="{MUTED}">{esc(label)}</text></g>')
    roles = "".join(f'<text class="r{i}" x="134" y="196" font-size="26" font-weight="700" fill="url(#roleG)">{esc(r)}</text>'
                    for i, r in enumerate(HERO_ROLES))
    body = f"""
    <g clip-path="url(#frame)">
      <rect width="{W}" height="{H}" fill="{BG}"/>
      <g filter="url(#blur)" opacity=".55">
        <circle class="orb" cx="700" cy="60" r="150" fill="{PURPLE}" fill-opacity=".55"/>
        <circle class="orb2" cx="860" cy="260" r="130" fill="{CYAN}" fill-opacity=".4"/>
        <circle class="orb2" cx="120" cy="320" r="140" fill="{GREEN}" fill-opacity=".28"/>
      </g>
      <rect width="{W}" height="{H}" fill="url(#dots)" mask="url(#m)"/>
    </g>
    <rect x=".7" y=".7" width="{W - 1.4}" height="{H - 1.4}" rx="24" fill="none" stroke="url(#edge)" stroke-width="1.4"/>

    <g class="fu">
      <rect x="40" y="38" width="176" height="28" rx="14" fill="#ffffff" fill-opacity=".05" stroke="{BORDER}"/>
      <text x="128" y="56.5" font-size="11.5" font-weight="700" letter-spacing="2.2" fill="{SOFT}" text-anchor="middle">SOFTWARE ENGINEER</text>
    </g>
    <g class="fu" style="animation-delay:.25s">
      <rect x="692" y="38" width="168" height="28" rx="14" fill="{GREEN}" fill-opacity=".1" stroke="{GREEN}" stroke-opacity=".45"/>
      <circle cx="710" cy="52" r="4" fill="{GREEN}"/><circle class="ping" cx="710" cy="52" r="4" fill="none" stroke="{GREEN}" stroke-width="2"/>
      <text x="722" y="56.5" font-size="11.5" font-weight="700" letter-spacing="1.4" fill="{GREEN}">OPEN TO WORK</text>
    </g>

    <text class="name" x="38" y="140" font-size="64" font-weight="850" letter-spacing="-1.5" fill="url(#nameG)">{esc(HERO_NAME)}</text>
    <g class="fi" style="animation-delay:.5s">
      <text x="40" y="196" font-size="26" font-weight="400" fill="{SOFT}">I build</text>
      {roles}
    </g>
    <path class="fi" style="animation-delay:.8s" d="M40,228 H860" stroke="url(#line)" stroke-width="1"/>
    {''.join(stats)}
    """
    alt = (f"{HERO_NAME}, Software Engineer, open to work. I build backend systems, native Windows and Android apps, "
           f"on-device AI and secure peer-to-peer networks. " + "; ".join(f"{a} {b}" for a, b in HERO_STATS) + ".")
    return svg(W, H, alt, body, css=css, defs=defs)


def header(ink: str, line: str, accent: str) -> str:
    """Quiet, static README header on a transparent ground; one variant per GitHub theme."""
    W, H, cx, cy = 900, 150, 800, 75
    rings = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{line}" stroke-width="1.5"/>'
                    for r in (24, 46, 68))
    nodes = "".join(f'<circle cx="{n(cx + r * math.cos(math.radians(a)))}" cy="{n(cy + r * math.sin(math.radians(a)))}" '
                    f'r="5" fill="{ink}"/>' for r, a in ((24, 150), (46, 35), (68, 250)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(HERO_NAME)}">'
            f'<text x="0" y="96" font-family="{FONT}" font-size="68" font-weight="600" letter-spacing="-2" '
            f'fill="{ink}">{esc(HERO_NAME)}</text>{rings}{nodes}<circle cx="{cx}" cy="{cy}" r="7" fill="{accent}"/></svg>\n')


def divider() -> str:
    W, H = 900, 12
    defs = f"""<linearGradient id="g" x1="0" y1="0" x2="{W}" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{BORDER}" stop-opacity="0"/><stop offset=".5" stop-color="{BORDER}"/>
      <stop offset="1" stop-color="{BORDER}" stop-opacity="0"/></linearGradient>
    <linearGradient id="hl" x1="-220" y1="0" x2="0" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{GREEN}" stop-opacity="0"/><stop offset=".5" stop-color="{CYAN}"/>
      <stop offset="1" stop-color="{PURPLE}" stop-opacity="0"/>
      <animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="{W + 220} 0" dur="5s" repeatCount="indefinite"/>
    </linearGradient>"""
    body = (f'<rect y="5.5" width="{W}" height="1" fill="url(#g)"/><rect y="5" width="{W}" height="2" fill="url(#hl)"/>')
    return svg(W, H, "", body, defs=defs)


def footer() -> str:
    W, H = 900, 190
    defs = f"""
    <linearGradient id="t" x1="0" y1="0" x2="600" y2="0" gradientUnits="userSpaceOnUse" spreadMethod="reflect">
      <stop offset="0" stop-color="{GREEN}"/><stop offset=".5" stop-color="{CYAN}"/><stop offset="1" stop-color="{PURPLE}"/>
      <animateTransform attributeName="gradientTransform" type="translate" values="0 0;600 0;0 0" dur="10s" repeatCount="indefinite"/>
    </linearGradient>
    <filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="50"/></filter>
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="24"/></clipPath>
    {border_gradient("edge", PURPLE, 16)}"""
    body = f"""
    <g clip-path="url(#frame)"><rect width="{W}" height="{H}" fill="{BG}"/>
      <g filter="url(#blur)" opacity=".5"><circle class="orb" cx="250" cy="170" r="120" fill="{GREEN}" fill-opacity=".35"/>
      <circle class="orb2" cx="680" cy="20" r="130" fill="{PURPLE}" fill-opacity=".5"/></g></g>
    <rect x=".7" y=".7" width="{W - 1.4}" height="{H - 1.4}" rx="24" fill="none" stroke="url(#edge)" stroke-width="1.4"/>
    <text class="fu" x="450" y="80" font-size="34" font-weight="800" letter-spacing="-.5" fill="url(#t)" text-anchor="middle">Let's build something that ships.</text>
    <text class="fu" style="animation-delay:.2s" x="450" y="114" font-size="16" fill="{SOFT}" text-anchor="middle">Open to full-time engineering roles and contract work.</text>
    <g class="fu" style="animation-delay:.35s">
      <circle cx="318" cy="146" r="4" fill="{GREEN}"/><circle class="ping" cx="318" cy="146" r="4" fill="none" stroke="{GREEN}" stroke-width="2"/>
      <text x="332" y="150.5" font-size="13" fill="{MUTED}">Portfolio, resume and contact links below</text>
    </g>"""
    return svg(W, H, "Let's build something that ships. Open to full-time engineering roles and contract work.", body, defs=defs)


def write(rel: str, content: str) -> None:
    path = os.path.join(HERE, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    print(f"wrote assets/{rel} ({len(content) / 1024:.1f} KB)")


def main() -> None:
    write("header-light.svg", header("#1F2328", "#D1D9E0", "#1A7F37"))
    write("header-dark.svg", header("#F0F6FC", "#3D444D", GREEN))
    write("hero.svg", hero())
    write("divider.svg", divider())
    write("footer.svg", footer())
    for i, (slug, name, cat, color, ic, desc, tags) in enumerate(APPS):
        write(f"apps/{slug}.svg", card(400, 230, i, name, cat, color, ic, desc, tags, 46))
    for i, (slug, name, color, ic, desc, tags) in enumerate(PROJECTS):
        write(f"projects/{slug}.svg", card(400, 230, i, name, tags[0] + " project", color, ic, desc, tags[1:] if len(tags) > 1 else tags, 44))


if __name__ == "__main__":
    main()
