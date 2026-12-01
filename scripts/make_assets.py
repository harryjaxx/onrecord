"""Draw the README header (dark + light) and the plugin icon. Stdlib only.

Run: python scripts/make_assets.py
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Helvetica,Arial,sans-serif"

THEMES = {
    "dark": {"bg": "#08090A", "line": "#FFFFFF", "line_op": .10, "grid_op": .06, "glow_a": .60, "glow_b": .38,
                 "violet": "#7C5CFF", "cyan": "#22D3EE", "name_from": "#FFFFFF", "name_to": "#B4B9FF",
                 "muted": "#8A8F98", "chip": "#FFFFFF", "chip_op": .05, "chip_line_op": .14,
                 "chip_text": "#D6D9DF", "done": "#A5F3FC", "dot": "#B4B9FF"},
    "light": {"bg": "#FBFBFC", "line": "#0B0B10", "line_op": .10, "grid_op": .05, "glow_a": .22, "glow_b": .16,
                  "violet": "#6D4AFF", "cyan": "#0891B2", "name_from": "#0B0B10", "name_to": "#5B47E0",
                  "muted": "#5B616E", "chip": "#0B0B10", "chip_op": .035, "chip_line_op": .12,
                  "chip_text": "#2A2D35", "done": "#0E7490", "dot": "#5B47E0"},
}
PIPELINE = ["Transcript", "AI extract", "Verified quote"]


def header(t: dict) -> str:
    w, h, x0, pw, gap = 1200, 420, 64, 190, 110
    xs = [x0 + i * (pw + gap) for i in range(3)]
    flows = ""
    for i in range(2):
        a, b = xs[i] + pw, xs[i + 1]
        flows += (
            f'<line x1="{a}" y1="335" x2="{b}" y2="335" stroke="url(#p)" stroke-width="2"/>'
            f'<circle r="5" cy="335" fill="{t["dot"] if i == 0 else t["cyan"]}">'
            f'<animate attributeName="cx" values="{a};{b}" dur="1.6s" begin="{i * .8}s" '
            'repeatCount="indefinite"/><animate attributeName="opacity" values="0;1;1;0" '
            f'dur="1.6s" begin="{i * .8}s" repeatCount="indefinite"/></circle>'
        )
    pills = ""
    for i, (x, label) in enumerate(zip(xs, PIPELINE)):
        last = i == 2
        fill, fop = (t["cyan"], .12) if last else (t["chip"], t["chip_op"])
        stroke, sop = (t["cyan"], .6) if last else (t["line"], .16)
        color = t["done"] if last else t["chip_text"]
        pills += (
            f'<rect x="{x}" y="313" width="{pw}" height="44" rx="22" fill="{fill}" '
            f'fill-opacity="{fop}" stroke="{stroke}" stroke-opacity="{sop}"/>'
            f'<text class="s" x="{x + pw / 2}" y="341.5" font-size="18" font-weight="500" '
            f'text-anchor="middle" fill="{color}">{label}{" ✔" if last else ""}</text>'
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="onrecord: customer quotes, on the record. Every quote checked against its source.">
<style>.s{{font-family:{SANS}}}</style>
<defs>
<clipPath id="c"><rect width="{w}" height="{h}" rx="20"/></clipPath>
<radialGradient id="a" cx="12%" cy="0%" r="75%"><stop offset="0" stop-color="{t['violet']}" stop-opacity="{t['glow_a']}"/><stop offset="1" stop-color="{t['violet']}" stop-opacity="0"/></radialGradient>
<radialGradient id="b" cx="96%" cy="110%" r="65%"><stop offset="0" stop-color="{t['cyan']}" stop-opacity="{t['glow_b']}"/><stop offset="1" stop-color="{t['cyan']}" stop-opacity="0"/></radialGradient>
<linearGradient id="t" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{t['name_from']}"/><stop offset="1" stop-color="{t['name_to']}"/></linearGradient>
<linearGradient id="p" gradientUnits="userSpaceOnUse" x1="{x0}" y1="0" x2="{xs[2] + pw}" y2="0"><stop offset="0" stop-color="{t['violet']}"/><stop offset="1" stop-color="{t['cyan']}"/></linearGradient>
<pattern id="g" width="44" height="44" patternUnits="userSpaceOnUse"><path d="M44 0H0V44" fill="none" stroke="{t['line']}" stroke-opacity="{t['grid_op']}"/></pattern>
</defs>
<g clip-path="url(#c)">
<rect width="{w}" height="{h}" fill="{t['bg']}"/><rect width="{w}" height="{h}" fill="url(#g)"/>
<rect width="{w}" height="{h}" fill="url(#a)"><animate attributeName="opacity" values="1;.55;1" dur="8s" repeatCount="indefinite"/></rect>
<rect width="{w}" height="{h}" fill="url(#b)"/>
</g>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="19.5" fill="none" stroke="{t['line']}" stroke-opacity="{t['line_op']}"/>
<rect x="64" y="58" width="388" height="38" rx="19" fill="{t['chip']}" fill-opacity="{t['chip_op']}" stroke="{t['line']}" stroke-opacity="{t['chip_line_op']}"/>
<circle cx="86" cy="77" r="4.5" fill="{t['cyan']}"><animate attributeName="opacity" values="1;.3;1" dur="2s" repeatCount="indefinite"/></circle>
<text class="s" x="101" y="82.5" font-size="15" font-weight="600" letter-spacing="1.6" fill="{t['chip_text']}">CUSTOMER QUOTES · ON THE RECORD</text>
<text class="s" x="58" y="196" font-size="96" font-weight="700" letter-spacing="-2.5" fill="url(#t)">onrecord</text>
<text class="s" x="64" y="250" font-size="26" fill="{t['muted']}">Voice-of-customer insights, every quote checked against its source.</text>
{flows}{pills}
</svg>
'''


ICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128" role="img" aria-label="onrecord">
<defs><linearGradient id="v" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7C5CFF"/><stop offset="1" stop-color="#22D3EE"/></linearGradient></defs>
<rect width="128" height="128" rx="28" fill="#08090A"/>
<path d="M24 38a14 14 0 0 1 14-14h46a14 14 0 0 1 14 14v30a14 14 0 0 1-14 14H58l-18 16V82h-2a14 14 0 0 1-14-14z" fill="#FFFFFF" fill-opacity=".07" stroke="url(#v)" stroke-width="4" stroke-linejoin="round"/>
<path d="M44 53l10 10 22-22" fill="none" stroke="url(#v)" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="100" cy="28" r="9" fill="#FF4D6D"/>
</svg>
"""


def main() -> None:
    for name, theme in THEMES.items():
        (ROOT / "docs" / "assets" / f"header-{name}.svg").write_text(header(theme), "utf-8")
    (ROOT / ".claude-plugin" / "icon.svg").write_text(ICON, "utf-8")
    print("wrote headers and icon")


if __name__ == "__main__":
    main()
