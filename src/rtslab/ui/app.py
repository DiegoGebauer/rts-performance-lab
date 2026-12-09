"""RTS Performance Lab. Selección de partida, navegación y análisis local."""
from typing import Any

import streamlit as st
from rtslab import service
from rtslab.config import load
from rtslab.storage import results as S
from rtslab.ui import assets as A, data as D, pages as P, theme as T

SECTIONS = ["Resumen", "Militar", "Build order", "Economía", "Timeline", "Actividad", "Historial", "Validación técnica"]
ATTRIBUTION = ("Iconos locales de Age of Empires II © Microsoft y estudios. Uso personal no comercial. "
               "Sin afiliación ni respaldo de Microsoft.")


def has_icons(root):
    for category in A.CATEGORIES:
        folder = root / category
        if folder.is_dir() and any(p.suffix.lower() in A.EXTS and p.is_file() for p in folder.iterdir()):
            return True
    return False


def render_footer(show_attribution):
    if show_attribution:
        st.markdown(f'<div class="section-footer">{ATTRIBUTION}</div>', unsafe_allow_html=True)


def limit_players(key, default):
    selected = st.session_state[key]
    st.session_state[f"{key}_limited"] = len(selected) > 3
    if not selected or len(selected) > 3:
        st.session_state[key] = selected[:3] or [default]


def selected_players(res, roles):
    duel = D.duo(res)
    if duel:
        return list(duel)
    if not roles:
        return []
    me = res["meta"].get("me")
    first = me if me in roles else next(iter(roles))
    key = f"players_{res['match_id']}"
    selected = st.pills("Participantes", list(roles), selection_mode="multi", default=[first],
                        format_func=lambda n: roles[n]["label"], key=key, persist_state="session",
                        on_change=limit_players, args=(key, first))
    if st.session_state.get(f"{key}_limited"):
        st.caption("Se muestran los 3 primeros participantes elegidos.")
    if not isinstance(selected, list) or not selected:
        return [first]
    return selected[:3]


def read_history(data_dir):
    """Carga metadatos para la etiqueta y reutiliza el resultado de la partida elegida."""
    matches: dict[str, dict[str, Any] | None] = {}
    labels = {}
    for item in S.history(data_dir):
        mid = item["match_id"]
        res = None
        if item["status"] != "resultado_ilegible":
            try:
                res = S.load(data_dir, mid)
            except (OSError, ValueError):
                item = dict(item, status="resultado_ilegible")
        matches[mid] = res
        labels[mid] = D.match_label(res or item)
    return matches, D.distinct_labels(labels)


def main():
    st.set_page_config(page_title="RTS Performance Lab", page_icon="⚔️", layout="wide")
    st.html(T.CSS)
    try:
        cfg = load()
    except ValueError as e:
        st.error(str(e))
        return
    data_dir = cfg["data_dir"]
    assets_dir = cfg["assets_dir"]
    show_attribution = (assets_dir / "ATTRIBUTION.txt").is_file() or has_icons(assets_dir)
    last = service.latest_replay(cfg["replay_dir"]) if cfg["replay_dir"] else None

    with st.container(key="topbar"):
        with st.container(key="top-brand"):
            st.markdown('<div class="rtl-brand">RTS Performance Lab</div>', unsafe_allow_html=True)
        match_selector = st.container(key="top-match")
        with st.container(key="top-analyze"):
            analyze = st.button("Analizar última partida", disabled=last is None, type="primary")
        with st.container(key="top-data"), st.popover("Datos"):
            st.caption("Alpha 0.2 · análisis local posterior a la partida")
            st.caption("Última partida finalizada")
            st.text(last.name if last else "No detectada. Revisa replay_dir en config.local.toml.")
            if st.button("Importar partidas ya ingeridas (data/raw)"):
                with st.spinner("Importando…"):
                    out = service.import_raw(data_dir, cfg["my_profile_ids"])
                st.info(f"{sum(s == 'nuevo' for _, s in out)} nuevas, {sum(s == 'duplicado' for _, s in out)} ya existentes.")
            if show_attribution:
                st.caption(ATTRIBUTION)
            st.html("".join(T.tag(kind) for kind in T.TAGS))
            st.caption("Observado: está en el archivo. Reconstruido: derivado de lo observado. Estimado: depende de supuestos.")

    if analyze and last is not None:
        try:
            with st.spinner("Analizando…"):
                state, result = service.analyze(last, data_dir, cfg["my_profile_ids"])
        except OSError as e:
            st.error(f"No se pudo leer la partida ({type(e).__name__}). Reintenta en unos segundos.")
        else:
            st.session_state["hist"] = result["match_id"]
            st.success("Partida nueva analizada." if state == "nuevo" else "Ya estaba analizada (mismo SHA-256): no se duplica.")
            if result["status"] != "ok":
                st.warning("No se pudo analizar por completo: " + "; ".join(result["meta"]["errors"])[:300])

    matches, labels = read_history(data_dir)
    with match_selector:
        selected = st.selectbox("Partida", list(matches), format_func=lambda mid: labels[mid],
                                placeholder="Sin partidas analizadas", key="hist",
                                label_visibility="collapsed", disabled=not matches)
    if not matches:
        st.info("Aún no hay partidas analizadas. Pulsa **Analizar última partida** (solo analiza esa; no procesa el histórico).")
        render_footer(show_attribution)
        return

    match_header = st.container(key="match-header")
    section = st.segmented_control("Sección", SECTIONS, default=SECTIONS[0], key="nav", required=True,
                                   persist_state="session", label_visibility="collapsed", wrap=True)
    if section == "Historial":
        st.header("Historial")
        pick = P.render_historial(data_dir)
        if pick:
            st.button("Abrir esta partida en el resumen",
                      on_click=lambda: st.session_state.update(hist=pick, nav="Resumen"))
    else:
        res = matches.get(selected)
        if res is None:
            st.error("No se pudo leer el resultado guardado de esta partida.")
        elif res["status"] != "ok":
            st.error("Esta partida no es utilizable: no se calculan métricas. Detalle: " + ("; ".join(res["meta"]["errors"]) or "sin detalle"))
        else:
            with match_header:
                roles = D.roles(res)
                P.render_match_header(res, roles)
                players = selected_players(res, roles)
            obs = P.load_obs(data_dir, res["match_id"])
            if section != "Resumen":
                st.header(section)
            if section == "Resumen":
                P.render_resumen(res, players)
            elif section == "Economía":
                P.render_economia(res, obs, players)
            elif section == "Militar":
                P.render_militar(res, players)
            elif section == "Build order":
                P.render_build(res, players)
            elif section == "Timeline":
                P.render_timeline(res, players)
            elif section == "Actividad":
                P.render_actividad(res, data_dir, cfg, players)
            else:
                P.render_tecnica(res, obs)
    render_footer(show_attribution)


if __name__ == "__main__":
    main()
