"""RTS Performance Lab - Alpha 0.2 (Streamlit). Navegación, detección y análisis; las vistas viven en ui/pages.py.
Inicio: iniciar_alpha.bat  (o: python -m streamlit run src/rtslab/ui/app.py)"""
import streamlit as st
from rtslab import service
from rtslab.config import load
from rtslab.storage import results as S
from rtslab.ui import pages as P, theme as T
from rtslab.validation.manual import mmss

st.set_page_config(page_title="RTS Performance Lab", page_icon="⚔️", layout="wide")
st.markdown(T.CSS, unsafe_allow_html=True)
try:
    cfg = load()
except ValueError as e:
    st.error(str(e)); st.stop()
DATA = cfg["data_dir"]
SECTIONS = ["Resumen", "Economía", "Militar", "Build order", "Timeline", "Actividad", "Historial", "Validación técnica"]

with st.sidebar:
    st.markdown('<div class="rtl-brand">RTS Performance Lab</div><div class="rtl-sub">Alpha 0.2 · análisis local posterior a la partida</div>', unsafe_allow_html=True)
    last = service.latest_replay(cfg["replay_dir"]) if cfg["replay_dir"] else None
    st.caption("Última partida finalizada")
    st.write(last.name if last else "No detectada. Revisa `replay_dir` en config.local.toml.")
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
    if st.button("Importar partidas ya ingeridas (data/raw)"):
        with st.spinner("Importando…"):
            out = service.import_raw(DATA, cfg["my_profile_ids"])
        st.info(f"{sum(s == 'nuevo' for _, s in out)} nuevas, {sum(s == 'duplicado' for _, s in out)} ya existentes.")
    H = S.history(DATA); ids = [h["match_id"] for h in H]
    if ids:
        st.divider()
        fmt = lambda i: next(f"{(h['played_at'] or '?')[:16].replace('T', ' ')} · {mmss(h.get('duration_ms'))}" + ("" if h["status"] == "ok" else " · no usable") for h in H if h["match_id"] == i)
        cur = st.session_state.get("sel")
        st.session_state["sel"] = st.selectbox(f"Partida ({len(H)})", ids, index=ids.index(cur) if cur in ids else 0, format_func=fmt, key="hist")
        st.radio("Sección", SECTIONS, key="nav")
    st.divider()
    if (cfg["assets_dir"] / "ATTRIBUTION.txt").exists():
        st.caption("Iconos locales de Age of Empires II © Microsoft y estudios; uso personal no comercial; sin afiliación ni respaldo de Microsoft.")
    st.markdown(f'{T.tag("observed")}{T.tag("reconstructed")}{T.tag("estimated")}', unsafe_allow_html=True)
    st.caption("Observado: está en el archivo. Reconstruido: derivado de lo observado. Estimado: depende de supuestos.")

if not ids:
    st.title("RTS Performance Lab")
    st.info("Aún no hay partidas analizadas. Pulsa **Analizar última partida** (solo analiza esa; no procesa el histórico).")
    st.stop()

section = st.session_state.get("nav", SECTIONS[0])
if section == "Historial":
    st.header("Historial")
    pick = P.render_historial(DATA)
    if pick:  # callback: el estado de los widgets de la barra lateral solo puede cambiarse antes de crearlos
        st.button("Abrir esta partida en el resumen", on_click=lambda: st.session_state.update(sel=pick, hist=pick, nav="Resumen"))
    st.stop()

res = S.load(DATA, st.session_state["sel"])
if res is None:
    st.error("No se pudo leer el resultado guardado de esta partida."); st.stop()
if res["status"] != "ok":
    st.error("Esta partida no es utilizable: no se calculan métricas. Detalle: " + ("; ".join(res["meta"]["errors"]) or "sin detalle"))
    st.stop()
st.header(section)
obs = P.load_obs(DATA, res["match_id"])
if section == "Resumen": P.render_resumen(res)
elif section == "Economía": P.render_economia(res, obs)
elif section == "Militar": P.render_militar(res)
elif section == "Build order": P.render_build(res)
elif section == "Timeline": P.render_timeline(res)
elif section == "Actividad": P.render_actividad(res, DATA, cfg)
else: P.render_tecnica(res, obs)
