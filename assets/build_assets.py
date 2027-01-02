#!/usr/bin/env python3
"""Build the profile README's static header, one SVG per GitHub theme.

Run from the repo root:  python assets/build_assets.py
"""
import html
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "Tushar Choudhary"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def n(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def header(ink: str, line: str, accent: str) -> str:
    """Quiet, static README header on a transparent ground; one variant per GitHub theme."""
    W, H, cx, cy = 900, 150, 800, 75
    rings = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{line}" stroke-width="1.5"/>'
                    for r in (24, 46, 68))
    nodes = "".join(f'<circle cx="{n(cx + r * math.cos(math.radians(a)))}" cy="{n(cy + r * math.sin(math.radians(a)))}" '
                    f'r="5" fill="{ink}"/>' for r, a in ((24, 150), (46, 35), (68, 250)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(NAME)}">'
            f'<text x="0" y="96" font-family="{FONT}" font-size="68" font-weight="600" letter-spacing="-2" '
            f'fill="{ink}">{esc(NAME)}</text>{rings}{nodes}<circle cx="{cx}" cy="{cy}" r="7" fill="{accent}"/></svg>\n')


def write(rel: str, content: str) -> None:
    path = os.path.join(HERE, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    print(f"wrote assets/{rel} ({len(content) / 1024:.1f} KB)")


def main() -> None:
    write("header-light.svg", header("#1F2328", "#D1D9E0", "#1A7F37"))
    write("header-dark.svg", header("#F0F6FC", "#3D444D", "#3FB950"))


if __name__ == "__main__":
    main()
