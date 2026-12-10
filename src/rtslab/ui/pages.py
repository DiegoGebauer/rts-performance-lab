"""Páginas de la app: cada `render_*` recibe un resultado ya guardado y lo presenta. No calcula métricas del motor."""
import json
from html import escape
import pandas as pd
import streamlit as st
from . import assets as A, charts as C, data as D, theme as T
from .render_helpers import build_table, emblem, icon, keys_for, metric_table, table, title
from .. import service
from ..storage import results as S
from ..validation.manual import compare, mmss

AGE_OPTS = [D.age_label(a) for a in D.AGES]
AMOUNT_LINES = ('La línea continua usa la lectura “total”. Cuando la lectura “por edificio” difiere, '
                'se dibuja una línea discontinua. Son dos lecturas sin verificar.')
_chart = lambda ch: st.altair_chart(ch, width="stretch", theme=None)
_df = lambda d, **k: st.dataframe(d, hide_index=True, width="stretch", **k)


def _cols(n):
    return st.columns(n, gap="small")


def load_obs(data_dir, match_id):
    f = data_dir / "validation" / "manual_observations.json"
    try:
        return json.loads(f.read_text(encoding="utf8")).get("matches", {}).get(match_id) if f.exists() else None
    except (OSError, ValueError):
        return None


def render_match_header(res, R):
    m = res["meta"]
    duel = D.duo(res)
    mapa = m.get("map_name") or "Mapa desconocido"
    duration = mmss(m.get("duration_ms"))
    map_icon = icon("ui", "map", 16)
    if duel:
        a, b = duel
        result = m.get("my_result") if R[a]["is_me"] else None
        st.markdown(T.hero(R, a, b, result, mapa, duration,
                           emblem(R[a]["civ"], R[a]["color"], 46), emblem(R[b]["civ"], R[b]["color"], 46),
                           map_icon, icon("ui", {"win": "victory", "loss": "defeat"}.get(result or "", "result"), 16)),
                    unsafe_allow_html=True)
    else:
        count = f"{len(R)} {'jugador' if len(R) == 1 else 'jugadores'}"
        st.markdown(f'<div class="hero-meta">{map_icon}{escape(mapa)} · {duration} · {count}</div>', unsafe_allow_html=True)
        warning = ("Equipos sin verificar: se muestran los participantes sin asignar aliados, rivales ni resultado colectivo."
                   if len(R) > 2 else "Oposición sin verificar (solo se confirma en 1v1 ranked): no se asigna rival ni ganador.")
        st.markdown(T.warn(warning), unsafe_allow_html=True)
    if not any(v["is_me"] for v in R.values()):
        detail = "ver 'Tú/Rival' y el resultado propio" if duel else "marcarte como 'Tú'"
        st.markdown(T.warn(f"No sé cuál jugador eres: configura my_profile_ids para {detail}."), unsafe_allow_html=True)
    if not m.get("end_confirmed"):
        st.markdown(T.warn("El final no está confirmado por el postgame: duración y tiempos finales pueden ser parciales."),
                    unsafe_allow_html=True)


def render_resumen(res, players):
    R = D.roles(res)
    if not R:
        st.info("Esta partida no tiene jugadores identificables.")
        return
    duel = D.duo(res)
    with st.container(key="resumen-grid"):
        if not duel:
            with st.container(key="resumen-participantes"):
                title("Participantes", evidence="observed")
                st.markdown(T.roster(R, {n: emblem(v["civ"], v["color"], 40) for n, v in R.items()}, players),
                            unsafe_allow_html=True)
        with st.container(key="resumen-edades"):
            title("Avance de edades", evidence="observed")
            _chart(C.age_race(res, players))
        with st.container(key="resumen-frente" if duel else "resumen-cifras"):
            title("Frente a frente" if duel else "Participantes elegidos")
            rows = D.face_to_face(res) if duel else D.participant_rows(res, players)
            if rows:
                st.html(metric_table([R[n]["label"] for n in players], rows,
                                     [icon(*row.icon) if row.icon else "" for row in rows]))
                if any(row.evidence == "reconstructed" for row in rows):
                    st.caption("Las cantidades son órdenes emitidas. Si aparecen dos cifras, corresponden a las lecturas “total” y “por edificio”, ambas sin verificar.")
            else:
                st.caption("Sin cifras registradas para los participantes mostrados.")
        with st.container(key="resumen-militar"):
            render_accumulated(res, players, "military")
        with st.container(key="resumen-idle"):
            render_idle(res, players, "resumen")
        with st.container(key="resumen-aldeanos"):
            render_accumulated(res, players, "villager")
        with st.container(key="resumen-casas"):
            render_accumulated(res, players, "houses")


def render_accumulated(res, players, metric, *, military_page=False):
    if metric == "houses":
        title("Casas ordenadas", "buildings", "House", evidence="observed")
        st.caption("Órdenes de construcción de casas (colocación), no casas completadas.")
        orders = D.houses(res)
        axis = "casas ordenadas (acumulado)"
        empty = "Sin órdenes de casas registradas."
    elif metric == "villager":
        title("Órdenes de aldeanos acumuladas", "units", "Villager", evidence="reconstructed")
        st.caption("Pedidos en la cola del TC, no aldeanos producidos: las órdenes rechazadas o canceladas no se ven en el archivo.")
        orders = D.production(res, metric)
        axis = "aldeanos pedidos (acumulado)"
        empty = "Sin órdenes de aldeanos registradas."
    else:
        title("Evolución acumulada" if military_page else "Órdenes militares acumuladas", evidence="reconstructed")
        orders = D.production(res, metric)
        axis = "unidades militares pedidas (acumulado)"
        empty = "Sin órdenes militares registradas."
    if orders and players:
        amounts = D.cum_orders(orders, res, amount=None if metric == "houses" else "amount")
        _chart(C.steps(amounts, res, axis, players, only_selected=military_page))
        if metric != "houses":
            st.caption(AMOUNT_LINES)
    else:
        st.caption(empty)


def render_idle(res, players, section, obs=None):
    R = D.roles(res)
    title("Idle TC por edad", "ui", "idle_tc", evidence="estimated")
    st.markdown(T.warn("Estimación, no medición. Supone colas FIFO nominales, sin cancelaciones, rechazos por recursos o población, ni bonos de civilización. "
                       "En la única validación independiente el error medio fue de ~34 s por edad."), unsafe_allow_html=True)
    issues = D.idle_comparison_issues(res, players)
    if players and issues:
        st.caption("Se muestra un participante a la vez porque " + " y ".join(issues) + ".")
        me = res["meta"].get("me")
        if len(players) > 1:
            group = "_".join(map(str, players))
            selected = st.segmented_control("Participante", players, default=me if me in players else players[0],
                                            format_func=lambda n: R[n]["label"],
                                            key=f"idle_{section}_{res['match_id']}_{group}", required=True)
            players = [selected] if isinstance(selected, int) else []
    elif len(players) > 1:
        st.caption("El mismo número de TC no implica el mismo tiempo operativo: estas diferencias no demuestran una mejor gestión económica.")
    st.caption("N es el número de TC que recibieron órdenes de aldeano en toda la partida. El número de TC operativos de cada edad se desconoce.")
    frames = {R[n]["label"]: D.idle_by_age(res, n) for n in players}
    frames = {k: v for k, v in frames.items() if not v.empty and v.idle_s.notna().any()}
    if frames:
        _chart(C.idle_bars(frames, res))
        if len(players) == 1:
            label, frame = next(iter(frames.items()))
            st.caption(f"{label}: {D.idle_unit(frame.n_tcs.max())}")
            st.caption(f"Idle TC acumulado en edades con estimación · {label}: {frame.idle_s.sum():.0f} TC-s")
        st.caption("Las barras aparecen cuando hay una estimación para la edad. “No alcanzada” no equivale a 0 s. "
                   "Validación técnica incluye el escenario alternativo con descuento por lote.")
    else:
        st.info("Sin TC con órdenes de aldeano: no hay estimación de idle TC.")
    if obs and res["meta"].get("me") in players:
        rows = [r for r in compare(res, obs) if r[0].startswith("Idle TC")]
        if rows:
            with st.expander("Tus observaciones manuales frente a la estimación"):
                title("Comparación con la estimación", level=4, evidence="estimated")
                _df(pd.DataFrame(rows, columns=["Métrica", "Observado", "Estimado", "Diferencia"]).fillna("—").astype(str))
    st.markdown('<div class="unavailable"><strong>Housed: no disponible</strong><br>'
                'Nuestro motor actual no puede reconstruir de forma fiable datos de población ni bloqueos por falta de espacio '
                'a partir de la grabación.</div>', unsafe_allow_html=True)


def render_economia(res, obs, players):
    with st.container(key="economia-grid"):
        with st.container(key="economia-aldeanos"):
            render_accumulated(res, players, "villager")
        with st.container(key="economia-casas"):
            render_accumulated(res, players, "houses")
        with st.container(key="economia-mercado"):
            render_market(res, players)
        with st.container(key="economia-idle"):
            render_idle(res, players, "economia", obs)


def render_market(res, players):
    mk = D.market_orders(res)
    title("Mercado", "buildings", "Market", evidence="observed" if mk is not None else None)
    if mk is None:
        st.caption("Mercado desconocido porque el resultado guardado carece del registro de operaciones.")
    elif players:
        R = D.roles(res)
        _df(mk[mk.Jugador.isin([R[n]["label"] for n in players])])
        st.caption("Número de órdenes de mercado (cada una es un lote); no se conoce el saldo de recursos.")


def render_militar(res, players):
    R = D.roles(res); un = D.unit_distribution(res)
    if not un.empty:
        un = un[un.player.isin(players)]
    title("Órdenes militares por tipo de unidad", evidence="reconstructed")
    st.caption("Unidades pedidas (órdenes emitidas). El juego registra el botón base: 'Militia' incluye Man-at-Arms y líneas posteriores; 'Archer', 'Knight', 'Spearman' y 'Skirmisher' igual.")
    if un.empty:
        st.info("No hay órdenes militares registradas.")
    else:
        _chart(C.unit_bars(un, res, players))
        st.caption("Cada barra muestra la lectura “total” en sólido y la extensión de la lectura “por edificio” en tenue.")
        render_accumulated(res, players, "military", military_page=True)
    mil, other = ([row for row in rows if row["player"] in players] for rows in D.military_techs(res))
    title("Tecnologías y mejoras militares ordenadas", evidence="observed")
    if mil:
        t = pd.DataFrame(mil); t["Jugador"] = t.player.map(lambda n: R[n]["label"]); t["Tiempo"] = t.t_ms.map(mmss)
        t = t.sort_values("t_ms"); table(t[["Tiempo", "Jugador", "tech"]].rename(columns={"tech": "Tecnología"}), [("techs", x) for x in t.tech])
        st.caption("Clasificación provisional por nombre hasta tener la base de conocimiento; son órdenes, no mejoras completadas.")
    else:
        st.caption("Sin tecnologías militares reconocidas en las órdenes.")
    if other:
        with st.expander(f"Otras tecnologías ordenadas ({len(other)})"):
            title("Órdenes registradas", level=4, evidence="observed")
            t = pd.DataFrame(other); t["Jugador"] = t.player.map(lambda n: R[n]["label"]); t["Tiempo"] = t.t_ms.map(mmss)
            _df(t.sort_values("t_ms")[["Tiempo", "Jugador", "tech"]].rename(columns={"tech": "Tecnología"}))
    st.markdown('<div class="soon">Próximamente: inversión en recursos (requiere la base de costes). '
                'No disponibles con replays: kills, deaths, K/D, army value, daño ni eficiencia de intercambio.</div>', unsafe_allow_html=True)


def render_build(res, players):
    R = D.roles(res); b = D.build_rows(res)
    if b.empty:
        st.info("Sin órdenes registradas."); return
    f1, f2, f3, f4 = _cols(4)
    ages = f1.multiselect("Edad", AGE_OPTS, AGE_OPTS); kinds = f2.multiselect("Tipo", list(D.KIND_ES.values())[:4], list(D.KIND_ES.values())[:4])
    gv = f3.checkbox("Agrupar aldeanos", True); gh = f4.checkbox("Compactar casas", True)
    inv = {D.age_label(a): a for a in D.AGES}
    b = b[b.edad.isin([inv[a] for a in ages]) & b.Tipo.isin(kinds)]
    if gv: b = D.group_villagers(b)
    if gh: b = D.group_houses(b)
    with st.container(key="build-grid"):
        for n in players:
            with st.container(key=f"build-j{n}"):
                v = R[n]
                x = b.loc[b.player == n].sort_values("t_ms", kind="stable")
                label = f"{v['label']} · {v['civ']}" if D.is_duel(res) or v["is_me"] else v["label"]
                title(label, level=4, evidence="reconstructed")
                display = x.assign(Orden=[D.order_label(text, order) for text, order in zip(x.Orden, x.produccion)])
                st.html(build_table(display[["Tiempo", "Tipo", "Orden"]], keys_for(x, "tipo", "Orden")))
                if x.empty:
                    st.caption("Sin órdenes con estos filtros.")
    st.caption("Órdenes emitidas en orden cronológico y edad según las llegadas observadas. "
               "El acumulado de aldeanos usa la lectura “total”. Cuando aparecen dos cantidades, son las lecturas "
               "“total” y “por edificio”, ambas sin verificar. Desmarca las casillas para ver las filas individuales.")


def render_timeline(res, players):
    ev = D.timeline_events(res)
    if ev.empty:
        st.info("Sin eventos."); return
    ev = ev.loc[ev.player.isin(players)]
    if ev.empty:
        st.info("Sin eventos de los participantes elegidos.")
        return
    f1, f2, f3 = _cols(3)
    ages = f1.multiselect("Edad", AGE_OPTS, AGE_OPTS, key="tl_age"); kinds = f2.multiselect("Tipo", sorted(ev.Tipo.unique()), sorted(ev.Tipo.unique()), key="tl_kind")
    farms = f3.checkbox("Mostrar granjas y muros", False)
    inv = {D.age_label(a): a for a in D.AGES}
    e = ev.loc[ev.edad.isin([inv[a] for a in ages]) & ev.Tipo.isin(kinds)]
    if not farms:
        e = e.loc[~e.evento.str.contains("Farm|Wall|Palisade|Gate", regex=True)]
    if e.empty:
        st.info("Ningún evento con esos filtros."); return
    title("Eventos por participante", evidence="observed")
    _chart(C.timeline(e, res, players))
    st.caption("Las marcas pequeñas son órdenes de casas. Construcciones, tecnologías y producción son órdenes emitidas, no completadas. "
               "Si aparecen dos cantidades, corresponden a las lecturas “total” y “por edificio”, ambas sin verificar.")
    with st.expander("Tabla de eventos (tiempos originales)"):
        title("Eventos registrados", level=4, evidence="observed")
        table(e[["Tiempo", "Jugador", "Tipo", "evento"]].rename(columns={"evento": "Evento"}),
              [D.icon_key(r.tipo, r.evento, r.edad) for r in e.itertuples()], height=420)


def render_actividad(res, data_dir, cfg, players):
    a = D.activity(res)
    if a is None:
        st.info("Este resultado se guardó con la versión anterior y no incluye la actividad por minuto.")
        if st.button("Reanalizar esta partida desde su copia en data/raw"):
            try:
                service.reanalyze(res["match_id"], data_dir, cfg["my_profile_ids"]); st.rerun()
            except (OSError, KeyError) as e:
                st.error(f"No se pudo reanalizar ({type(e).__name__}).")
        return
    title("Comandos registrados por minuto", evidence="observed")
    st.caption("El gráfico muestra minutos completos y omite el minuto final si está incompleto. "
               "Un minuto en 0 significa que no se registraron comandos. El recuento incluye todos los comandos registrados y "
               "no es eAPM (no distingue los comandos efectivos).")
    if a.empty:
        st.info("Sin minutos completos para mostrar.")
    else:
        _chart(C.activity_lines(a, res, players))
    cpm = D.commands_per_min(res); R = D.roles(res)
    items = [(n, R[n]) for n in players]; per_row = min(4, len(items)) or 1
    for i in range(0, len(items), per_row):
        for c, (n, v) in zip(_cols(per_row), items[i:i + per_row]):
            c.markdown(T.stat(v["label"], f"{cpm.get(n, '—')}", "comandos/min de media", v["color"], T.tag("observed")), unsafe_allow_html=True)
    ac = pd.DataFrame(res.get("action_counts") or [])
    if not ac.empty:
        ac = ac[ac.player.isin(players)]
    if not ac.empty:
        with st.expander("Comandos por tipo"):
            title("Recuento por tipo de comando", level=4, evidence="observed")
            ac["Jugador"] = ac.player.map(lambda n: R[n]["label"])
            st.dataframe(ac.pivot_table(index="action", columns="Jugador", values="n", fill_value=0), width="stretch")


def render_historial(data_dir):
    h = D.history_frame(data_dir)
    if h.empty:
        st.info("Aún no hay partidas analizadas."); return None
    f1, f2, f3 = _cols(3)
    civ = f1.multiselect("Tu civilización", sorted(h["Tu civ"].unique())); riv = f2.multiselect("Civ rival", sorted(h["Civ rival"].unique()))
    rs = f3.multiselect("Resultado", sorted(h.Resultado.unique()))
    keep = pd.Series(True, index=h.index)
    for col, wanted in (("Tu civ", civ), ("Civ rival", riv), ("Resultado", rs)):
        if wanted: keep &= h[col].isin(wanted)
    x = h.loc[keep]
    st.caption(f"{len(x)} de {len(h)} partidas. 'Civ rival' y resultado solo en 1v1 ranked. Sin `my_profile_ids`, en 1v1 'Tu civ' es el jugador 1.")
    with st.container(key="historial-grid"):
        with st.container(key="historial-tabla"):
            hx = x[["Fecha", "Duración", "Mapa", "Jugadores", "Tu civ", "Civ rival", "Resultado"]].copy(); cfg = {}
            u1, u2 = ([A.default().data_uri("civs", c) or "" for c in hx[col]] for col in ("Tu civ", "Civ rival"))  # None se vería como texto
            if any(u1) or any(u2):  # emblemas pequeños solo si hay iconos
                hx.insert(hx.columns.get_loc("Tu civ"), "Tú", u1); hx.insert(hx.columns.get_loc("Civ rival"), "Rival", u2)
                cfg = {"Tú": st.column_config.ImageColumn("", width="small"), "Rival": st.column_config.ImageColumn("", width="small")}
            title("Partidas analizadas", evidence="reconstructed")
            st.dataframe(hx, hide_index=True, width="stretch", column_config=cfg or None)
            labels = {r["match_id"]: f"{r['Fecha']} · {r['Tu civ']} vs {r['Civ rival']}" if r["Civ rival"] != "—" else f"{r['Fecha']} · {r['Jugadores']} jugadores · {r['Tu civ']}"
                      for r in x.to_dict("records")}
            labels = D.distinct_labels(labels)
            pick = st.selectbox("Abrir partida", list(labels), format_func=lambda mid: labels[mid], key="history_open") if labels else None
        with st.container(key="historial-feudal"):
            title("Llegada a Feudal por partida", evidence="observed")
            duels = x.loc[x.duelo_confirmado & x.feudal_tu_s.notna()]
            n_points = len(duels)
            if n_points:
                _chart(C.history_points(duels))
            else:
                st.caption("Sin llegadas a Feudal registradas en los duelos seleccionados.")
            st.caption("El gráfico incluye solo duelos 1v1 confirmados, de la partida más antigua a la más reciente.")
            if n_points < 20:
                st.caption(f"Con {n_points} partidas no hay base para hablar de tendencia: se muestran los puntos, sin línea ni promedio.")
            else:
                st.caption("Interpreta con cautela: la muestra mezcla mapas y rivales.")
    return pick


def render_tecnica(res, obs):
    m = res["meta"]; R = D.roles(res)
    st.subheader("Procedencia y calidad de datos")
    prov = {"Archivo": res["file"], "SHA-256": res["sha256"], "Tamaño (B)": res["size"], "Analizado": res["analyzed_at"], "App": res["app_version"],
            "Esquema de resultado": res.get("result_schema", 1), "Parser": m["parser"], "Parser de cabecera": m["header_parser"], "Dataset de referencia": m["refdata"],
            "Versión de guardado": m.get("save_version"), "Build del juego (cabecera)": m.get("game_build"), "Leaderboard del rating": m.get("rating_leaderboard_id"),
            "Versión de juego (cabecera)": m.get("game_version_header"), "Cabecera validada": m.get("header_validated"),
            "Cuerpo leído completo": m["parse_complete"], "Final confirmado (postgame)": m["end_confirmed"], "Modo (inferido)": f"{m['mode']} · {m['mode_source']}",
            "Resultado": f"{m['result_source']} · fiabilidad {m['result_reliability']}", "Mapeo de rating validado": m.get("rating_mapping_validated"), "Errores": "; ".join(m["errors"]) or "ninguno"}
    _df(pd.DataFrame({"Campo": list(prov), "Valor": [str(v) for v in prov.values()]}))
    st.subheader("Avances de edad (valores originales)")
    ar = D.age_rows(res)
    if not ar.empty:
        t = ar.assign(Orden=ar.orden_ms.map(mmss), Inicio_efectivo=ar.inicio_efectivo_ms.map(mmss), Llegada=ar.llegada_ms.map(mmss),
                      Espera_cola_s=ar.espera_cola_s.round(2), Velocidad_implícita=ar.velocidad_implicita.round(3),
                      Aviso=ar.inconsistente.map({True: "⚠ llegó antes del tiempo nominal", False: ""}))
        _df(t[["Jugador", "Edad", "Orden", "Inicio_efectivo", "Llegada", "Espera_cola_s", "Velocidad_implícita", "Aviso"]])
        if ar.inconsistente.any():
            st.markdown(T.warn("Las esperas negativas son inconsistencias respecto al tiempo nominal (posible bono de civilización o granularidad del reloj; sin verificar). "
                               "El valor original se conserva; el algoritmo no se ha modificado."), unsafe_allow_html=True)
    st.subheader("Idle TC: escenario primario y de sensibilidad")
    it = D.tbl(res, "idle_tc")
    if not it.empty:
        it["Jugador"] = it.player.map(lambda n: R[n]["label"]); it["Edad"] = it.age.map(D.age_label)
        it["_o"] = it.age.map({a: i for i, a in enumerate(D.AGES)})
        _df(it.sort_values(["Jugador", "_o", "batch_exponent"]).drop(columns="_o"))
        st.caption("El motor reporta 0 para las edades no alcanzadas. En el gráfico de Economía figuran como “no alcanzada”.")
    st.subheader("Comparación con tus observaciones manuales")
    if obs:
        _df(pd.DataFrame(compare(res, obs), columns=["Métrica", "Observado", "Calculado", "Diferencia"]).fillna("—").astype(str))
    else:
        st.caption("Sin observaciones para esta partida (`data/validation/manual_observations.json`; la app no lo modifica).")
    with st.expander("Datos crudos del resultado (JSON)"):
        st.json({k: v for k, v in res.items() if k != "tables"}, expanded=False)
