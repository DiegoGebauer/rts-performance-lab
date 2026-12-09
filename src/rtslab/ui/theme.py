"""Paleta, tipografía del sistema y disposición adaptativa de la interfaz."""
from html import escape
from .data import OWN, RIVAL

BG, PANEL, LINE = "#101317", "#1c222b", "#2c343f"
TEXT, MUTE, GOLD = "#e6edf2", "#9fb0bd", "#f0a35e"
SANS = "Bahnschrift, 'Segoe UI', sans-serif"
SERIF = "'Palatino Linotype', 'Book Antiqua', Georgia, serif"

CSS = f"""
<style>
.stApp {{ background:{BG}; color:{TEXT}; font-family:{SANS}; font-variant-numeric:tabular-nums; }}
[data-testid="stHeader"] {{ display: none; }}
.stMainBlockContainer.block-container {{
    width:100%; max-inline-size:none; padding:1rem clamp(14px, 1.1vw, 36px);
}}
/* Streamlit 1.68 envuelve cada bloque con stLayoutWrapper. La clave está en su hijo vertical. */
:is(.st-key-resumen-grid,.st-key-economia-grid,.st-key-historial-grid,.st-key-build-grid) {{
    display:block; column-count:var(--block-columns, 1); column-gap:14px;
}}
:is(.st-key-resumen-grid,.st-key-economia-grid,.st-key-historial-grid,.st-key-build-grid) > [data-testid="stLayoutWrapper"] {{
    width:100%; min-width:0; break-inside:avoid;
}}
:is(.st-key-resumen-grid,.st-key-economia-grid,.st-key-historial-grid,.st-key-build-grid) > [data-testid="stLayoutWrapper"] > .stVerticalBlock {{
    min-width:0; margin-bottom:14px; padding:10px 12px; border:1px solid {LINE}; border-radius:4px; background:{PANEL};
}}
.st-key-resumen-grid > :has(> :is(.st-key-resumen-edades,.st-key-resumen-participantes)),
.st-key-build-grid > :only-child {{
    column-span:all;
}}
@media (min-width:1750px) {{
    .stMainBlockContainer {{ --block-columns:2; }}
    .st-key-historial-grid {{ column-count:2; }}
}}
@media (1750px <= width < 2400px), (width >= 3200px) {{
    .st-key-resumen-grid > :has(> .st-key-resumen-casas) {{ column-span:all; }}
}}
@media (min-width:2400px) {{ .stMainBlockContainer {{ --block-columns:3; }} }}
@media (min-width:3200px) {{
    .stMainBlockContainer {{ --block-columns:4; }}
    .st-key-economia-grid > [data-testid="stLayoutWrapper"] + [data-testid="stLayoutWrapper"] {{
        break-before:column;
    }}
}}
.st-key-topbar {{
    display:grid; grid-template-columns:auto minmax(0,1fr) auto auto;
    align-items:center; gap:8px 14px;
}}
.st-key-topbar > [data-testid="stLayoutWrapper"] {{ width:100%; min-width:0; }}
.st-key-topbar > :has(> .st-key-top-brand),
.st-key-topbar > :has(> .st-key-top-analyze),
.st-key-topbar > :has(> .st-key-top-data) {{ width:auto; }}
.st-key-top-analyze button, .st-key-top-data button {{ white-space:nowrap; }}
.st-key-nav {{ border-bottom:1px solid {LINE}; padding-bottom:6px; }}
.st-key-nav button {{ padding-inline:12px; }}
.st-key-nav button[aria-pressed="true"] {{ border-color:{GOLD}; color:{GOLD}; }}
.rtl-brand {{ font-family:{SERIF}; font-size:1.4rem; color:{GOLD}; line-height:1.1; }}
.hero {{
    display:grid; grid-template-columns:minmax(0,1fr) auto minmax(0,1fr); align-items:center;
    gap:10px 18px; padding:6px 14px; border:1px solid {LINE}; border-top:2px solid {GOLD}; background:{PANEL};
}}
.hero .side {{ display:flex; align-items:center; gap:10px; font:600 1.55rem/1.1 {SERIF}; }}
.hero .side > span:last-child {{ overflow-wrap:anywhere; }}
.hero .side small {{ display:block; font:400 .85rem {SANS}; color:{MUTE}; }}
.hero .own {{ border-left:3px solid {OWN}; }}
.hero .riv {{ border-right:3px solid {RIVAL}; justify-content:flex-end; text-align:right; }}
.seal {{ text-align:center; }}
.hero-meta {{ color:{MUTE}; font-size:.9rem; }}
.hero-meta .ico {{ margin-right:.3rem; }}
.ic {{ font-family:{SANS}; }}
h3.ic, h4.ic {{ display:flex; align-items:center; flex-wrap:wrap; gap:.25rem; }}
.ic .tag {{ margin-left:.35rem; }}
p, .warn, .unavailable {{ max-inline-size:90ch; }}
.stat {{ background:{PANEL}; border:1px solid {LINE}; border-left:3px solid var(--c,{LINE}); padding:.55rem .8rem; }}
.stat .k, .stat .s {{ color:{MUTE}; font-size:.8rem; }} .stat .v {{ font-size:1.35rem; font-weight:600; }}
.tag {{ display:inline-block; padding:0 .45rem; border-radius:3px; font:400 .75rem/1.5 {SANS};
        border:1px solid {MUTE}; color:{MUTE}; margin-right:.3rem; }}
.tag.rec {{ border-style:dotted; }} .tag.est {{ border-style:dashed; }}
.warn {{ border-left:2px solid {GOLD}; background:{PANEL}; color:{TEXT}; padding:.4rem .7rem; font-size:.88rem; }}
.soon {{ color:{MUTE}; font-size:.88rem; border-top:1px dashed {LINE}; padding-top:.6rem; }}
.ico {{ vertical-align:middle; margin-right:.35rem; object-fit:contain; }}
.emblem {{ vertical-align:middle; margin:0 .45rem; object-fit:contain; flex:none; }}
.mono {{ display:inline-flex; align-items:center; justify-content:center; vertical-align:middle; margin:0 .45rem;
         border:1px solid {LINE}; border-radius:50%; font:1.1rem {SERIF}; background:{BG}; flex:none; }}
.unavailable {{ color:{MUTE}; border-left:2px solid {LINE}; padding:.35rem .8rem; }}
.roster {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr)); gap:.55rem; }}
.player {{ display:flex; align-items:center; background:{PANEL}; border:1px solid {LINE}; border-top:2px solid var(--c); padding:.4rem; }}
.player.selected {{ border-color:var(--c); }}
.player .civ {{ font:1.15rem/1.1 {SERIF}; overflow-wrap:anywhere; }}
.player small {{ display:block; font:.82rem {SANS}; color:{MUTE}; }}
.stApp table.match-table {{
    width:100%; table-layout:fixed; border-collapse:collapse; font-size:.92rem; margin:0;
}}
.stApp .match-table :is(th,td) {{
    padding:.4rem .5rem; border:0; border-bottom:1px solid {LINE}; text-align:left; overflow-wrap:anywhere;
}}
.match-table thead {{ background:{PANEL}; }}
.match-table tbody th {{ font-weight:400; }}
.match-table th[scope="row"] .tag {{ margin-left:.25rem; }}
.face-table th:first-child {{ width:44%; }}
.build-table .icon-cell {{ width:40px; }}
.build-table .time-cell {{ width:76px; white-space:nowrap; }}
.build-table .type-cell {{ width:26%; }}
.build-table .icon-cell .ico {{ margin:0; }}
.st-key-resumen-idle, .st-key-economia-idle {{ gap:12px; }}
:is(.st-key-resumen-idle,.st-key-economia-idle) [data-testid="stVegaLiteChart"] {{ margin-top:8px; }}
.section-footer {{ color:{MUTE}; font-size:.8rem; border-top:1px solid {LINE}; padding-top:.45rem; }}
:focus-visible, label:has(input:focus-visible) {{ outline:2px solid {GOLD}; outline-offset:2px; }}
@media (min-width:2400px) {{
    .st-key-build-grid:has(> :nth-child(2):last-child) {{ column-count:2; }}
}}
@media (min-width:3200px) {{
    .st-key-build-grid:has(> :nth-child(3):last-child) {{ column-count:3; }}
}}
@media (max-width:875px) {{
    .st-key-topbar {{ grid-template-columns:minmax(0,1fr) auto auto; }}
    .st-key-topbar > :has(> .st-key-top-match) {{ grid-column:1/-1; grid-row:2; }}
}}
@media (max-width:530px) {{
    .st-key-topbar {{ grid-template-columns:minmax(0,1fr) auto; }}
    .st-key-topbar > :has(> .st-key-top-brand) {{ grid-column:1/-1; }}
    .st-key-topbar > :has(> .st-key-top-match) {{ grid-row:auto; }}
    .hero {{ grid-template-columns:repeat(2,minmax(0,1fr)); }}
    .hero .seal {{ grid-row:2; grid-column:1/-1; }}
    .hero .side {{ gap:2px; }}
}}
</style>
"""


TAGS = {"observed": ("obs", "observado"), "reconstructed": ("rec", "reconstruido"), "estimated": ("est", "estimado")}


def tag(kind):
    c, t = TAGS[kind]; return f'<span class="tag {c}">{t}</span>'


def hero(R, a, b, result, mapa, dur, emb_a, emb_b, map_icon="", res_icon=""):
    ra, rb = R[a], R[b]
    result_text = {"win": "Victoria (inferida)", "loss": "Derrota (inferida)"}.get(result, "Resultado desconocido")
    meta = " · ".join((escape(mapa), escape(dur), "1v1 ranked"))
    return (f'<div class="hero"><div class="side own">{emb_a}<span>{escape(ra["civ"])}<small>{escape(ra["label"])}</small></span></div>'
            f'<div class="seal"><strong>{res_icon}{result_text}</strong><div class="hero-meta">{map_icon}{meta}</div></div>'
            f'<div class="side riv"><span>{escape(rb["civ"])}<small>{escape(rb["label"])}</small></span>{emb_b}</div></div>')


def roster(R, emblems, selected):
    cards = []
    for n, v in R.items():
        cls = "player selected" if n in selected else "player"
        role = "Tú" if v["is_me"] else f"J{n}"
        cards.append(f'<div class="{cls}" style="--c:{v["color"]}">{emblems[n]}'
                     f'<div class="civ">{escape(v["civ"])}<small>{role}</small></div></div>')
    return '<div class="roster">' + "".join(cards) + '</div>'


def stat(label, value, sub="", color=None, tags="", icon=""):
    st = f' style="--c:{color}"' if color else ""
    return f'<div class="stat"{st}><div class="k">{icon}{escape(label)} {tags}</div><div class="v">{value}</div><div class="s">{sub}</div></div>'


def warn(text):
    return f'<div class="warn">{escape(text)}</div>'
