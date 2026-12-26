"""Builds docs/brand/architecture.{svg,png,html}: the architecture diagram, drawn to the diagram-design
(github.com/cathrynlavery/diagram-design) architecture rules in the Yabloko Labs colours.
Run: python scripts/make_architecture.py <short commit>. Needs cairosvg and the Inter font."""
import sys
from pathlib import Path
OUT = str(Path(__file__).resolve().parent.parent / "docs" / "brand") + "/"
PAPER="#0c1a26"; PANEL="#122c36"; PLANE="#10242f"; LINE="#2a4552"
INK="#f0f5fa"; MUTE="#a0b2be"; SOFT="#8aa0ae"; G="#3ddc84"; B="#22a8cf"
SANS="Inter, 'DejaVu Sans', sans-serif"; MONO="'JetBrains Mono', 'DejaVu Sans Mono', monospace"
sha = sys.argv[1] if len(sys.argv) > 1 else ""
o = []
a = o.append
a(f'<svg viewBox="0 0 1280 720" width="1280" height="720" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="t d">')
a('<title id="t">How Pramaan Vaani checks a Form 16</title>')
a('<desc id="d">Form 16 and AIS pages are read by Sarvam Document AI, checked by fixed rules with Sarvam Prism flagging unclear values, written up by Sarvam 105B with a Token Factory second opinion, translated by Mayura and spoken by Bulbul, and shown on the demo page, where people can ask back by voice.</desc>')
a(f'''<defs>
<pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="rgba(240,245,250,0.07)"/></pattern>
<marker id="ar" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><polygon points="0 0, 10 4, 0 8" fill="{MUTE}"/></marker>
<marker id="ag" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><polygon points="0 0, 10 4, 0 8" fill="{G}"/></marker>
<marker id="ab" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><polygon points="0 0, 10 4, 0 8" fill="{B}"/></marker>
</defs>''')
a(f'<rect width="1280" height="720" fill="{PAPER}"/><rect width="1280" height="720" fill="url(#dots)"/>')
# header
a(f'<text x="48" y="64" fill="{SOFT}" font-size="13" font-family="{MONO}" letter-spacing="0.18em">ARCHITECTURE{(" · " + sha.upper()) if sha else ""}</text>')
a(f'<text x="48" y="104" fill="{INK}" font-size="32" font-weight="700" font-family="{SANS}">How Pramaan Vaani checks a Form 16</text>')
a(f'<text x="48" y="134" fill="{MUTE}" font-size="16" font-family="{SANS}">Fixed rules decide what is wrong. Sarvam AI reads the pages, writes the note and says it out loud.</text>')

W = 150; COLS = [48 + i * 206 for i in range(6)]; R1 = 236; H = 100; R2 = 436; H2 = 92
cy1 = R1 + H // 2
# zone around the check (col 3, both rows)
zx, zy, zw, zh = COLS[2] - 16, R1 - 36, W + 32, (R2 + H2) - R1 + 52
a(f'<rect x="{zx}" y="{zy}" width="{zw}" height="{zh}" rx="10" fill="rgba(61,220,132,0.03)" stroke="rgba(61,220,132,0.28)" stroke-width="1" stroke-dasharray="5,4"/>')
a(f'<rect x="{zx+zw/2-60}" y="{zy-8}" width="120" height="16" rx="3" fill="{PAPER}"/>')
a(f'<text x="{zx+zw/2}" y="{zy+4}" fill="{G}" font-size="11" font-family="{MONO}" text-anchor="middle" letter-spacing="0.16em">THE CHECK</text>')

def label(x, y, text, color=MUTE):
    w = len(text) * 6.6 + 10
    a(f'<rect x="{x-w/2}" y="{y-11}" width="{w}" height="16" rx="3" fill="{PAPER}"/>')
    a(f'<text x="{x}" y="{y+1}" fill="{color}" font-size="10" font-family="{MONO}" text-anchor="middle" letter-spacing="0.04em">{text}</text>')

# arrows (behind nodes)
labels = ["PAGES", "FIELDS", "RESULT", "NOTE", "AUDIO"]
for i in range(5):
    x1, x2 = COLS[i] + W, COLS[i + 1]
    focal = i in (1, 2)
    col, mk, sw = (G, "ag", 1.8) if focal else (MUTE, "ar", 1.4)
    a(f'<line x1="{x1}" y1="{cy1}" x2="{x2-2}" y2="{cy1}" stroke="{col}" stroke-width="{sw}" marker-end="url(#{mk})"/>')
    label((x1 + x2) / 2, cy1 - 14, labels[i], G if focal else MUTE)
# verticals: checks <-> Prism, 105B <-> Token Factory, Ask back -> page
for c, down, up in ((2, "UNSURE?", "VERDICT"), (3, "REVIEW", "AGREES?")):
    x = COLS[c] + W / 2
    a(f'<line x1="{x-18}" y1="{R1+H}" x2="{x-18}" y2="{R2-2}" stroke="{MUTE}" stroke-width="1.4" marker-end="url(#ar)"/>')
    a(f'<line x1="{x+18}" y1="{R2}" x2="{x+18}" y2="{R1+H+2}" stroke="{MUTE}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#ar)"/>')
    label(x - 18, R1 + H + 44, down)
    label(x + 18, R1 + H + 76, up)
x = COLS[5] + W / 2
a(f'<line x1="{x}" y1="{R2}" x2="{x}" y2="{R1+H+2}" stroke="{B}" stroke-width="1.4" marker-end="url(#ab)"/>')
label(x, R1 + H + 50, "ANSWERS", B)

def node(x, y, w, h, tag, name, sub, kind="svc", num=None):
    if kind == "focal":
        fill, stroke, tagc = "rgba(61,220,132,0.10)", G, G
    elif kind == "ext":
        fill, stroke, tagc = PLANE, "rgba(160,178,190,0.55)", SOFT
    elif kind == "web":
        fill, stroke, tagc = "rgba(34,168,207,0.08)", B, B
    else:
        fill, stroke, tagc = PANEL, "rgba(240,245,250,0.30)", MUTE
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{PAPER}"/>')
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>')
    tw = len(tag) * 7 + 12
    a(f'<rect x="{x+10}" y="{y+10}" width="{tw}" height="16" rx="3" fill="none" stroke="{tagc}" stroke-opacity="0.6" stroke-width="0.9"/>')
    a(f'<text x="{x+10+tw/2}" y="{y+22}" fill="{tagc}" font-size="10" font-family="{MONO}" text-anchor="middle" letter-spacing="0.08em">{tag}</text>')
    if False:
        a(f'<text x="{x+w-10}" y="{y+h-10}" fill="rgba(240,245,250,0.07)" font-size="34" font-weight="700" font-family="{MONO}" text-anchor="end">{num}</text>')
    a(f'<text x="{x+w/2}" y="{y+h/2+10}" fill="{INK}" font-size="16" font-weight="600" font-family="{SANS}" text-anchor="middle">{name}</text>')
    a(f'<text x="{x+w/2}" y="{y+h/2+30}" fill="{MUTE}" font-size="11.5" font-family="{MONO}" text-anchor="middle">{sub}</text>')

node(COLS[0], R1, W, H, "INPUT", "Form 16 + AIS", "scanned pages", "ext")
node(COLS[1], R1, W, H, "SARVAM", "Document AI", "reads every field", num="01")
node(COLS[2], R1, W, H, "NO AI", "Rule checks", "Form 16 vs AIS", "focal", "02")
node(COLS[3], R1, W, H, "SARVAM", "Sarvam 105B", "writes the note", num="03")
node(COLS[4], R1, W, H, "SARVAM", "Mayura + Bulbul", "10 languages, aloud", num="04")
node(COLS[5], R1, W, H, "WEB", "Demo page", "GitHub Pages", "web")
node(COLS[2], R2, W, H2, "SARVAM", "Prism", "needs a person?")
node(COLS[3], R2, W, H2, "SARVAM", "Token Factory", "second opinion")
node(COLS[5], R2, W, H2, "SARVAM", "Ask back", "Saaras · Dictate", )
a(f'<text x="{COLS[5]+W/2}" y="{R2+H2+20}" fill="{SOFT}" font-size="11" font-family="{MONO}" text-anchor="middle">+ Voice Agents</text>')

# legend
ly = 616
a(f'<line x1="48" y1="{ly-24}" x2="1232" y2="{ly-24}" stroke="{LINE}" stroke-width="1"/>')
a(f'<text x="48" y="{ly+6}" fill="{SOFT}" font-size="11" font-family="{MONO}" letter-spacing="0.18em">LEGEND</text>')
items = [("focal", "Decides what is wrong"), ("svc", "Sarvam AI"), ("ext", "Your documents"), ("web", "What you see")]
lx = 150
for kind, text in items:
    f, s = {"focal": ("rgba(61,220,132,0.10)", G), "svc": (PANEL, "rgba(240,245,250,0.30)"), "ext": (PLANE, "rgba(160,178,190,0.55)"), "web": ("rgba(34,168,207,0.08)", B)}[kind]
    a(f'<rect x="{lx}" y="{ly-6}" width="18" height="13" rx="3" fill="{f}" stroke="{s}" stroke-width="1.2"/>')
    a(f'<text x="{lx+26}" y="{ly+5}" fill="{MUTE}" font-size="13" font-family="{SANS}">{text}</text>')
    lx += 26 + len(text) * 7.2 + 34
a(f'<line x1="{lx}" y1="{ly}" x2="{lx+30}" y2="{ly}" stroke="{G}" stroke-width="1.8" marker-end="url(#ag)"/>')
a(f'<text x="{lx+38}" y="{ly+5}" fill="{MUTE}" font-size="13" font-family="{SANS}">Main path</text>')
lx += 38 + 78
a(f'<line x1="{lx}" y1="{ly}" x2="{lx+30}" y2="{ly}" stroke="{MUTE}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#ar)"/>')
a(f'<text x="{lx+38}" y="{ly+5}" fill="{MUTE}" font-size="13" font-family="{SANS}">Answer back</text>')
a(f'<text x="1232" y="{ly+5}" fill="{SOFT}" font-size="12" font-family="{MONO}" text-anchor="end">yablokolabs</text>')
a('</svg>')
svg = "\n".join(o)
open(OUT + "architecture.svg", "w").write(svg)
html = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Pramaan Vaani · Architecture</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
<style>body{{margin:0;background:{PAPER};display:flex;justify-content:center;padding:2rem}}svg{{width:100%;max-width:1280px;min-width:900px;height:auto}}</style>
</head><body>
{svg}
</body></html>'''
open(OUT + "architecture.html", "w").write(html)
import cairosvg
cairosvg.svg2png(url=OUT + "architecture.svg", write_to=OUT + "architecture.png", output_width=2560, output_height=1440)
print("ok")
