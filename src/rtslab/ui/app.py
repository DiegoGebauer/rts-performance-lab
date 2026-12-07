"""RTS Performance Lab - Alpha 0.1 (Streamlit). Solo presenta: el análisis vive en rtslab.service/metrics.
Inicio: iniciar_alpha.bat  (o: python -m streamlit run src/rtslab/ui/app.py)"""
import json
import pandas as pd
import streamlit as st
from rtslab import service
from rtslab.config import load
from rtslab.storage import results as S
from rtslab.validation.manual import AGES, compare, mmss

st.set_page_config(page_title="RTS Performance Lab", page_icon="⚔️", layout="wide")
try:
    cfg = load()
except ValueError as e:
    st.error(str(e)); st.stop()
DATA = cfg["data_dir"]
EV = {"observed": "🟢 observado", "reconstructed": "🟡 reconstruido", "estimated": "🟠 estimado"}
ev = lambda s: next((v for k, v in EV.items() if str(s).startswith(k)), str(s))
st.markdown("<style>.block-container{padding-top:2rem} h1{letter-spacing:.04em}</style>", unsafe_allow_html=True)

# ---------------- barra lateral: detección, análisis, historial ----------------
with st.sidebar:
    st.title("⚔️ RTS Performance Lab")
    st.caption("Alpha 0.1 · análisis local posterior a la partida")
    last = service.latest_replay(cfg["replay_dir"]) if cfg["replay_dir"] else None
    st.write("**Última partida finalizada:**", last.name if last else "no detectada (revisa `replay_dir` en config.local.toml)")
    if st.button("Analizar última partida", disabled=last is None, type="primary"):
        try:
            with st.spinner("Analizando…"):
                state, res = service.analyze(last, DATA, cfg["my_profile_ids"])
        except OSError as e:  # archivo bloqueado o borrado por el juego: reintentar más tarde
            st.error(f"No se pudo leer la partida ({type(e).__name__}). Reintenta en unos segundos.")
        else:
            st.session_state["sel"] = res["match_id"]
            st.success("Partida nueva analizada." if state == "nuevo" else "Ya estaba analizada (mismo SHA-256): no se duplica.")
            if res["status"] != "ok":
                st.warning("No se pudo analizar por completo: " + "; ".join(res["meta"]["errors"])[:300])
    if st.button("Importar las partidas ya ingeridas (data/raw)"):
        with st.spinner("Importando…"):
            out = service.import_raw(DATA, cfg["my_profile_ids"])
        st.info(f"{sum(s == 'nuevo' for _, s in out)} nuevas, {sum(s == 'duplicado' for _, s in out)} ya existentes.")
    H = S.history(DATA)
    st.divider(); st.subheader(f"Historial ({len(H)})")
    ids = [h["match_id"] for h in H]
    if ids:
        fmt = lambda i: next(f"{(h['played_at'] or '?')[:16].replace('T', ' ')} · {mmss(h.get('duration_ms'))} · {h['status']}" for h in H if h["match_id"] == i)
        cur = st.session_state.get("sel")
        sel = st.selectbox("Partida", ids, index=ids.index(cur) if cur in ids else 0, format_func=fmt, key="hist")
        st.session_state["sel"] = sel
    st.divider()
    st.caption("🟢 observado: está en el archivo · 🟡 reconstruido: derivado de lo observado · 🟠 estimado: depende de supuestos.")

if not ids:
    st.info("Aún no hay partidas analizadas. Pulsa **Analizar última partida** (no se procesa el histórico completo).")
    st.stop()

res = S.load(DATA, st.session_state["sel"]); m = res["meta"]
st.header("Resumen de la partida")
if res["status"] != "ok":
    st.error("Esta partida no es utilizable: no se calculan métricas. Detalle: " + ("; ".join(m["errors"]) or "sin detalle"))
    st.stop()
if not m["end_confirmed"]:
    st.warning("El final de la partida no está confirmado por el postgame: los tiempos finales pueden ser parciales.")

me = m["me"]; civ = {p["number"]: p["civ"] for p in res["players"]}
name = lambda n: f"{'Tú' if n == me else 'Rival' if me is not None else 'Jugador ' + str(n)} ({civ.get(n, '?')})"
c = st.columns(4)
c[0].metric("Duración", mmss(m["duration_ms"]), help="Observado (suma de SYNC); confirmado con el postgame." if m["end_confirmed"] else "Observado; sin confirmar.")
c[1].metric("Mapa", m["map_name"] or "—", help=f"Estado de lectura: {m['map_status']}")
c[2].metric("Modo", m["mode"] + (" · ranked" if m["ranked_1v1"] else ""), help=f"Inferido: {m['mode_source']}")
if m["winner"] is None:
    c[3].metric("Resultado", "desconocido", help=m["result_source"])
else:
    c[3].metric("Resultado (inferido)", {"win": "Victoria", "loss": "Derrota"}.get(m["my_result"], f"Gana {name(m['winner'])}"), help=f"{m['result_source']} · fiabilidad {m['result_reliability']}. No es una medición.")
st.write(" · ".join(f"**{name(p['number'])}**" for p in res["players"]))
st.caption(f"Archivo: {res['file']} · SHA-256 {res['sha256'][:16]}… · parser {m['parser']} / {m['header_parser']} · analizado {res['analyzed_at']} · app {res['app_version']}")

T = res["tables"]; df = lambda k: pd.DataFrame(T.get(k, []))
tabs = st.tabs(["Edades", "Producción", "Build order", "Idle TC", "Timeline", "APM / comandos", "Validación manual"])

with tabs[0]:
    a = df("age_ups")
    st.caption("Orden y llegada: 🟢 observados. Inicio efectivo: 🟡 reconstruido (supone duración nominal).")
    if a.empty:
        st.info("No se registró ningún avance de edad.")
    else:
        v = pd.DataFrame(dict(Jugador=a.player.map(name), Edad=a.age, Orden=a.order_ms.map(mmss), Inicio_efectivo=a.effective_start_ms.map(mmss),
                              Llegada=a.arrival_ms.map(mmss), Espera_cola_s=a.queue_wait_s.round(1)))
        st.dataframe(v, hide_index=True, width="stretch")

with tabs[1]:
    p = df("production_orders")
    st.warning("Son **órdenes emitidas**, no unidades producidas: las órdenes rechazadas (sin recursos o sin población) o canceladas no se ven en el archivo.")
    if not p.empty:
        g = p.groupby(["player", "unit"], dropna=False).agg(Órdenes=("seq", "count"), Unidades_pedidas=("amount", "sum")).reset_index()
        g["Jugador"] = g.player.map(name); g["Unidad"] = g.unit.fillna("(desconocida)")
        st.dataframe(g[["Jugador", "Unidad", "Órdenes", "Unidades_pedidas"]].sort_values(["Jugador", "Unidades_pedidas"], ascending=[True, False]), hide_index=True, width="stretch")

with tabs[2]:
    b = df("build_order")
    st.caption("Órdenes emitidas en orden cronológico (🟢 observado). Los aldeanos aparecen con contador acumulado de **pedidos**.")
    if not b.empty:
        who = st.selectbox("Jugador", sorted(b.player.unique(), key=lambda n: n != me), format_func=name, key="bo")
        bb = b[b.player == who]; kinds = st.multiselect("Tipo", ["build", "research", "train"], ["build", "research", "train"])
        st.dataframe(pd.DataFrame(dict(Tiempo=bb.t_ms.map(mmss), Tipo=bb.kind, Orden=bb.what, Evidencia=bb.evidence.map(ev)))[bb.kind.isin(kinds).values], hide_index=True, width="stretch", height=420)

with tabs[3]:
    i = df("idle_tc")
    st.error("🟠 **ESTIMADO, no medido.** Modelo de cola del TC a partir de las órdenes (sin cancelaciones, sin rechazos por recursos o población). "
             "En la única partida independiente validada el error medio fue de ~34 s por edad; no lo uses como cifra exacta.")
    if i.empty:
        st.info("No se detectó ningún TC con órdenes de aldeano.")
    else:
        who = st.selectbox("Jugador", sorted(i.player.unique(), key=lambda n: n != me), format_func=name, key="idle")
        reached = {"Dark Age"} | {r["age"] for r in T["age_ups"] if r["player"] == who}
        rows = []
        for age in AGES:
            if age not in reached:
                rows.append({"Edad": age, "Idle TC estimado (s)": None, "Sensibilidad (s)": None, "Hueco interno (s)": None, "Hasta el final (s)": None}); continue
            x = i[(i.player == who) & (i.age == age)]; p10 = x[x.batch_exponent == 1.0].iloc[0]; p08 = x[x.batch_exponent == 0.8].iloc[0]
            rows.append({"Edad": age, "Idle TC estimado (s)": p10.idle_s, "Sensibilidad (s)": p08.idle_s, "Hueco interno (s)": p10.idle_inner_s, "Hasta el final (s)": p10.idle_tail_s})
        t = pd.DataFrame(rows)
        st.dataframe(t, hide_index=True, width="stretch")
        st.bar_chart(t.set_index("Edad")[["Idle TC estimado (s)"]], color="#e0a526")
        st.caption(f"Edades no alcanzadas se muestran vacías (—), no como 0. TC detectados: {int(i[i.player == who].n_tcs.iloc[0])}. "
                   "‘Sensibilidad’ = mismo modelo con descuento de lote n^0.8. ‘Hasta el final’ = tiempo sin cola tras la última orden hasta que acaba la partida (incluye el final de la partida).")

with tabs[4]:
    b = df("build_order"); a = df("age_ups"); ex = pd.DataFrame(res.get("timeline_extra", []))
    ev_rows = []
    for _, r in a.iterrows():
        ev_rows += [dict(t_ms=r.order_ms, player=r.player, Evento=f"Orden de avance a {r.age}", Tipo="edad", Evidencia="🟢 observado"),
                    dict(t_ms=r.arrival_ms, player=r.player, Evento=f"Llegada a {r.age}", Tipo="edad", Evidencia="🟢 observado")]
    if not b.empty:
        skip = ("House", "Farm", "Palisade", "Wall", "Gate")
        for _, r in b[b.kind.isin(["build", "research"])].iterrows():
            if r.kind == "research" and r.what in AGES: continue
            if r.kind == "build" and any(s in str(r.what) for s in skip): continue
            ev_rows.append(dict(t_ms=r.t_ms, player=r.player, Evento=("Construcción: " if r.kind == "build" else "Investigación: ") + str(r.what), Tipo=r.kind, Evidencia="🟢 orden emitida"))
    for _, r in ex.iterrows():
        ev_rows.append(dict(t_ms=r.t_ms, player=r.player, Evento=r.action, Tipo="otro", Evidencia="🟢 observado"))
    tl = pd.DataFrame(ev_rows).dropna(subset=["t_ms"]).sort_values("t_ms")
    st.caption("Construcciones e investigaciones son órdenes emitidas, no completadas. Se omiten casas, granjas y muros.")
    ty = st.multiselect("Tipos", sorted(tl.Tipo.unique()), sorted(tl.Tipo.unique()), key="tl")
    tl = tl[tl.Tipo.isin(ty)]
    st.dataframe(pd.DataFrame(dict(Tiempo=tl.t_ms.map(mmss), Jugador=tl.player.map(name), Evento=tl.Evento, Evidencia=tl.Evidencia)), hide_index=True, width="stretch", height=460)

with tabs[5]:
    ac = pd.DataFrame(res["action_counts"])
    st.caption("Conteo 🟢 observado de comandos registrados en el archivo. **No es el APM efectivo de CaptureAge**: la definición de comando 'efectivo' aún no está fijada, así que solo mostramos comandos totales por minuto.")
    if not ac.empty:
        tot = ac.groupby("player").n.sum().reset_index()
        tot["Jugador"] = tot.player.map(name); tot["Comandos"] = tot.n; tot["Comandos/min (🟡)"] = (tot.n / (m["duration_ms"] / 60000)).round(1)
        st.dataframe(tot[["Jugador", "Comandos", "Comandos/min (🟡)"]], hide_index=True)
        with st.expander("Comandos por tipo"):
            ac["Jugador"] = ac.player.map(name); st.dataframe(ac.pivot_table(index="action", columns="Jugador", values="n", fill_value=0), width="stretch")

with tabs[6]:
    obsf = DATA / "validation" / "manual_observations.json"
    obs = (json.loads(obsf.read_text(encoding="utf8")).get("matches", {}) if obsf.exists() else {}).get(res["match_id"])
    if not obs:
        st.info("No hay observaciones manuales para esta partida. Se guardan en `data/validation/manual_observations.json` (la app no las modifica).")
    else:
        rows = compare(res, obs)
        st.caption(f"Observado por ti (juego) frente a lo calculado. Nota: {obs.get('note', '—')}")
        st.dataframe(pd.DataFrame(rows, columns=["Métrica", "Observado", "Calculado", "Diferencia"]).fillna("—").astype(str), hide_index=True, width="stretch")
        if me is None: st.warning("No se sabe cuál jugador eres (`my_profile_ids`): las comparaciones por jugador se omiten.")
