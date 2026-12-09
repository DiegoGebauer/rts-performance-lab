"""Identidad visual (CSS y fragmentos HTML). Sin fuentes ni imágenes externas: solo pilas de fuentes del sistema.
Paleta: pizarra azulada, oro envejecido, azul = jugador propio, rojo = rival, verde = favorable."""
from html import escape

BG, PANEL, LINE, GOLD, TEXT, MUTE = "#0e1116", "#161b22", "#2a313c", "#c9a24b", "#e8e6df", "#9aa3ae"
OWN, RIVAL, WIN = "#4c8dff", "#e0524d", "#3fae7a"

CSS = f"""
<style>
.stApp {{ background:{BG}; color:{TEXT}; font-family:"Segoe UI",system-ui,sans-serif; }}
.block-container {{ padding-top:1.4rem; padding-left:2.2rem; padding-right:2.2rem; max-width:1800px; }}
[data-testid="stSidebar"] {{ background:#0b0e13; border-right:1px solid {LINE}; }}
h1,h2,h3,h4 {{ font-family:"Palatino Linotype","Book Antiqua",Georgia,serif; font-weight:600; letter-spacing:.005em; color:{TEXT}; }}
h2 {{ border-bottom:1px solid {LINE}; padding-bottom:.35rem; }}
.rtl-brand {{ font-family:"Palatino Linotype","Book Antiqua",Georgia,serif; font-size:1.35rem; color:{GOLD}; line-height:1.1; }}
.rtl-sub {{ color:{MUTE}; font-size:.8rem; margin-bottom:.8rem; }}
.hero {{ display:grid; grid-template-columns:1fr auto 1fr; align-items:center; gap:1.4rem; padding:1.4rem 1.2rem 1.1rem;
        border:1px solid {LINE}; border-top:3px solid {GOLD}; border-radius:4px; background:linear-gradient(180deg,#141a22,{BG}); }}
.hero .side {{ font-family:"Palatino Linotype","Book Antiqua",Georgia,serif; font-size:2.6rem; line-height:1; font-weight:600; }}
.hero .side small {{ display:block; font-family:"Segoe UI",sans-serif; font-size:.85rem; font-weight:400; color:{MUTE}; margin-top:.45rem; }}
.hero .own {{ color:{OWN}; text-align:right; }} .hero .riv {{ color:{RIVAL}; text-align:left; }}
.seal {{ text-align:center; min-width:9rem; }}
.seal .vs {{ font-family:"Palatino Linotype",Georgia,serif; font-style:italic; color:{GOLD}; font-size:1.1rem; }}
.seal .res {{ display:inline-block; margin-top:.35rem; padding:.2rem .8rem; border:1px solid currentColor; border-radius:99px; font-size:.85rem; }}
.hero-meta {{ color:{MUTE}; font-size:.9rem; margin:.7rem 0 1.2rem; }}
.stat {{ background:{PANEL}; border:1px solid {LINE}; border-left:3px solid var(--c,{LINE}); border-radius:3px; padding:.55rem .8rem; height:100%; }}
.stat .k {{ color:{MUTE}; font-size:.78rem; }} .stat .v {{ font-size:1.35rem; font-variant-numeric:tabular-nums; font-weight:600; }}
.stat .s {{ color:{MUTE}; font-size:.78rem; }}
.good {{ color:{WIN}; }} .bad {{ color:{RIVAL}; }} .mute {{ color:{MUTE}; }}
.tag {{ display:inline-block; padding:0 .45rem; border-radius:3px; font:400 .72rem/1.5 "Segoe UI",sans-serif;
        border:1px solid {MUTE}; color:{MUTE}; margin-right:.3rem; }}
.tag.rec {{ border-style:dotted; }} .tag.est {{ border-style:dashed; }}
.finding {{ padding:.35rem 0 .35rem .8rem; border-left:2px solid {GOLD}; margin:.25rem 0; }}
.warn {{ border:1px solid #6b4f12; background:#1d1608; color:#e8cf8a; padding:.5rem .8rem; border-radius:3px; font-size:.88rem; }}
.soon {{ color:{MUTE}; font-size:.88rem; border-top:1px dashed {LINE}; padding-top:.6rem; margin-top:1rem; }}
.ico {{ vertical-align:-4px; margin-right:.45rem; object-fit:contain; border-radius:2px; opacity:.92; }}
.emblem {{ vertical-align:middle; margin:0 .7rem; object-fit:contain; filter:drop-shadow(0 1px 3px #000a); }}
.mono {{ display:inline-flex; align-items:center; justify-content:center; vertical-align:middle; margin:0 .7rem; border:1px solid {GOLD}; border-radius:50%;
        font-family:"Palatino Linotype",Georgia,serif; font-size:1.1rem; background:#10151c; }}
h3.ic, h4.ic {{ display:flex; align-items:center; flex-wrap:wrap; }}
.ic .tag {{ margin-left:.5rem; }}
.unavailable {{ color:{MUTE}; border-left:2px solid {LINE}; padding:.35rem .8rem; }}
.roster {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:.6rem; margin-bottom:1rem; }}
.player {{ display:flex; align-items:center; background:{PANEL}; border:1px solid {LINE}; border-top:3px solid var(--c); border-radius:3px; padding:.6rem .4rem; }}
.player .civ {{ font-family:"Palatino Linotype","Book Antiqua",Georgia,serif; font-size:1.3rem; line-height:1.1; }}
.player small {{ display:block; font-family:"Segoe UI",sans-serif; font-size:.82rem; color:var(--c); }}
.hero-meta .ico {{ margin-right:.3rem; }}
@media (max-width:760px) {{ .hero {{ grid-template-columns:1fr; text-align:center; }} .hero .own,.hero .riv {{ text-align:center; }} }}
:focus-visible {{ outline:2px solid {GOLD}; outline-offset:2px; }}
</style>
"""

TAGS = {"observed": ("obs", "observado"), "reconstructed": ("rec", "reconstruido"), "estimated": ("est", "estimado")}


def tag(kind):
    c, t = TAGS[kind]; return f'<span class="tag {c}">{t}</span>'


def hero(R, a, b, result, mapa, dur, mode, emb_a="", emb_b="", map_icon="", res_icon=""):
    ra, rb = R[a], R[b]
    col, txt = {"win": (WIN, "Victoria (inferida)"), "loss": (RIVAL, "Derrota (inferida)")}.get(result, (MUTE, "Resultado desconocido"))
    return (f'<div class="hero"><div class="side own">{escape(ra["civ"])}{emb_a}<small>{escape(ra["label"])}</small></div>'
            f'<div class="seal"><div class="vs">frente a</div><div class="res" style="color:{col}">{res_icon}{txt}</div></div>'
            f'<div class="side riv">{emb_b}{escape(rb["civ"])}<small>{escape(rb["label"])}</small></div></div>'
            f'<div class="hero-meta">{map_icon}{escape(mapa)} · {escape(dur)} · {escape(mode)}</div>')


def roster(R, emblems):
    """Participantes sin bandos: una tarjeta por jugador, en orden de número."""
    cards = "".join(f'<div class="player" style="--c:{v["color"]}">{emblems[n]}<div class="civ">{escape(v["civ"])}<small>{escape(v["label"])}</small></div></div>'
                    for n, v in R.items())
    return f'<div class="roster">{cards}</div>'


def stat(label, value, sub="", color=None, tags="", icon=""):
    st = f' style="--c:{color}"' if color else ""
    return f'<div class="stat"{st}><div class="k">{icon}{escape(label)} {tags}</div><div class="v">{value}</div><div class="s">{sub}</div></div>'


def warn(text):
    return f'<div class="warn">{escape(text)}</div>'
