"""Páginas de la app: cada `render_*` recibe un resultado ya guardado y lo presenta. No calcula métricas del motor."""
import json
from html import escape
import pandas as pd
import streamlit as st
from . import assets as A, charts as C, data as D, theme as T
from .render_helpers import emblem, icon, table, title, keys_for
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


def render_participantes(res, R):
    """Resumen sin duelo confirmado: quién jugó y con qué civ. Ni bandos, ni comparaciones, ni resultado."""
    m = res["meta"]
    st.markdown(T.warn("Equipos sin verificar: se muestran los participantes sin asignar aliados, rivales ni resultado colectivo." if len(R) > 2 else
                       "Oposición sin verificar (solo se confirma en 1v1 ranked): no se asigna rival ni ganador."), unsafe_allow_html=True)
    if m.get("me") is None:
        st.markdown(T.warn("No sé cuál jugador eres: configura `my_profile_ids` para marcarte como 'Tú'."), unsafe_allow_html=True)
    if not m.get("end_confirmed"):
        st.markdown(T.warn("El final no está confirmado por el postgame: duración y tiempos finales pueden ser parciales."), unsafe_allow_html=True)
    st.markdown(f'<div class="hero-meta">{icon("ui", "map", 16)}{escape(m.get("map_name") or "Mapa desconocido")} · {mmss(m["duration_ms"])} · '
                f'{escape(m["mode"])} · {len(R)} participantes</div>', unsafe_allow_html=True)
    st.markdown(T.roster(R, {n: emblem(v["civ"], v["color"], 52) for n, v in R.items()}), unsafe_allow_html=True)
    title("Avance de edades", evidence="observed")
    _chart(C.age_race(res))
    st.caption("Llegadas observadas de cada participante. Los hallazgos comparativos requieren un duelo confirmado.")


def render_resumen(res):
    R = D.roles(res); d = D.duo(res); m = res["meta"]
    if not R:
        st.info("Esta partida no tiene jugadores identificables."); return
    if not d:
        render_participantes(res, R); return
    a, b = d
    st.markdown(T.hero(R, a, b, m.get("my_result"), m.get("map_name") or "Mapa desconocido", mmss(m["duration_ms"]),
                       m["mode"] + (" · ranked" if m.get("ranked_1v1") else ""), emblem(R[a]["civ"], R[a]["color"], 92), emblem(R[b]["civ"], R[b]["color"], 92),
                       icon("ui", "map", 16), icon("ui", {"win": "victory", "loss": "defeat"}.get(m.get("my_result"), "result"), 16)), unsafe_allow_html=True)
    if m.get("me") is None:
        st.markdown(T.warn("No sé cuál jugador eres: configura `my_profile_ids` para ver 'Tú/Rival' y el resultado propio."), unsafe_allow_html=True)
    if not m.get("end_confirmed"):
        st.markdown(T.warn("El final no está confirmado por el postgame: duración y tiempos finales pueden ser parciales."), unsafe_allow_html=True)
    arr = D.arrivals(res); cards = []
    for age in D.AGES[1:]:
        ta, tb = arr.get(a, {}).get(age), arr.get(b, {}).get(age)
        if ta is None and tb is None:
            continue
        v = f"{R[a]['label']} {mmss(ta) if ta is not None else '—'} · {R[b]['label']} {mmss(tb) if tb is not None else '—'}"
        if ta is not None and tb is not None:
            dt = (ta - tb) / 1000; me = R[a]["is_me"]
            col = (T.WIN if dt < 0 else T.RIVAL) if me and dt != 0 else T.GOLD
            sub = f"{abs(dt):.0f} s {'antes' if dt < 0 else 'después'} que {R[b]['label'].lower()}" if dt else "a la vez"
        else:
            col, sub = T.GOLD, "solo uno de los dos llegó"
        cards.append(T.stat(f"Llegada a {D.age_label(age)}", v, sub, col, T.tag("observed"), icon("techs", age)))
    for c, h in zip(_cols(max(1, len(cards))), cards):
        c.markdown(h, unsafe_allow_html=True)
    cpm = D.commands_per_min(res); vil = D.villagers_at_ten(res, (a, b))
    hs = {n: sum(1 for r in D.houses(res) if r["player"] == n) for n in (a, b)}; ia = D.idle_by_age(res, a)
    two = lambda x: f"{R[a]['label']} {x[a]} · {R[b]['label']} {x[b]}" if a in x and b in x else "—"
    st.write("")
    c1, c2, c3, c4 = _cols(4)
    c1.markdown(T.stat("Comandos por minuto", two(cpm), "registrados; no es eAPM", T.GOLD, T.tag("observed"), icon("ui", "commands")), unsafe_allow_html=True)
    c2.markdown(T.stat("Aldeanos pedidos hasta el min 10", two(vil) if m["duration_ms"] >= 600_000 and D.production(res, "villager") else "—", "lecturas sin verificar de órdenes emitidas", T.GOLD, T.tag("reconstructed"), icon("units", "Villager")), unsafe_allow_html=True)
    c3.markdown(T.stat("Casas ordenadas", two(hs), "colocadas, no completadas", T.GOLD, T.tag("observed"), icon("buildings", "House")), unsafe_allow_html=True)
    has_idle = not ia.empty and ia.idle_s.notna().any()
    idle_label = f"{D.idle_unit(ia.n_tcs.max())} · error medio ~34 s por edad" if has_idle else "Sin estimación disponible"
    c4.markdown(T.stat(f"Idle TC de {R[a]['label']}", f"{ia.idle_s.sum():.0f}" if has_idle else "—", idle_label,
                        T.GOLD, T.tag("estimated"), icon("ui", "idle_tc")), unsafe_allow_html=True)
    title("Avance de edades", evidence="observed")
    _chart(C.age_race(res))
    st.subheader("Hallazgos")
    for f in D.findings(res):
        st.markdown(f'<div class="finding">{f}</div>', unsafe_allow_html=True)
    st.caption("Hallazgos descriptivos generados por reglas simples sobre cifras presentes; no explican causas ni recomiendan acciones.")


def render_economia(res, obs):
    R = D.roles(res)
    title("Órdenes de aldeanos acumuladas", "units", "Villager", evidence="reconstructed")
    st.caption("Pedidos en la cola del TC, no aldeanos producidos: las órdenes rechazadas o canceladas no se ven en el archivo.")
    if D.production(res, "villager"):
        _chart(C.steps(D.cum_orders(D.production(res, "villager"), res), res, "aldeanos pedidos (acumulado)"))
        st.caption(AMOUNT_LINES)
    else:
        st.caption("Sin órdenes de aldeanos registradas.")
    title("Idle TC por edad", "ui", "idle_tc", evidence="estimated")
    st.markdown(T.warn("Estimación, no medición. Supone colas FIFO nominales, sin cancelaciones, rechazos por recursos o población, ni bonos de civilización. "
                       "En la única validación independiente el error medio fue de ~34 s por edad."), unsafe_allow_html=True)
    players = list(R)
    if players and not D.idle_comparable(res, players):
        issues = D.idle_comparison_issues(res, players)
        st.caption("Se muestra un participante a la vez porque " + " y ".join(issues) + ".")
        me = res["meta"].get("me")
        selected = st.segmented_control("Participante", players, default=me if me in R else players[0],
                                        format_func=lambda n: R[n]["label"], key=f"idle_player_{res['match_id']}",
                                        required=True)
        players = [selected] if selected is not None else []
    frames = {R[n]["label"]: D.idle_by_age(res, n) for n in players}
    frames = {k: v for k, v in frames.items() if not v.empty and v.idle_s.notna().any()}
    if frames:
        _chart(C.idle_bars(frames, res))
        st.caption(" · ".join(f"{label}: {D.idle_unit(frame.n_tcs.max())}" for label, frame in frames.items()))
        st.caption("Las barras aparecen cuando hay una estimación para la edad. “No alcanzada” no equivale a 0 s. "
                   "Validación técnica incluye el escenario alternativo con descuento por lote.")
    else:
        st.info("Sin TC con órdenes de aldeano: no hay estimación de idle TC.")
    if obs:
        rows = [r for r in compare(res, obs) if r[0].startswith("Idle TC")]
        if rows:
            title("Tus observaciones manuales frente a la estimación", level=4, evidence="estimated")
            _df(pd.DataFrame(rows, columns=["Métrica", "Observado", "Estimado", "Diferencia"]).fillna("—").astype(str))
    st.markdown('<div class="unavailable"><strong>Housed: no disponible</strong><br>'
                'El replay no registra población ni bloqueos por falta de espacio.</div>', unsafe_allow_html=True)
    title("Casas ordenadas", "buildings", "House", evidence="observed")
    st.caption("Órdenes de construcción de casas (colocación), no casas completadas.")
    if D.houses(res):
        _chart(C.steps(D.cum_orders(D.houses(res), res, amount=None), res, "casas ordenadas (acumulado)"))
    else:
        st.caption("Sin órdenes de casas registradas.")
    mk = D.market_orders(res)
    title("Mercado", "buildings", "Market", evidence="observed" if mk is not None else None)
    if mk is None:
        st.caption("Mercado desconocido porque el resultado guardado carece del registro de operaciones.")
    else:
        _df(mk)
        st.caption("Número de órdenes de mercado (cada una es un lote); no se conoce el saldo de recursos.")


def render_militar(res):
    R = D.roles(res); un = D.unit_distribution(res)
    title("Órdenes militares por tipo de unidad", evidence="reconstructed")
    st.caption("Unidades pedidas (órdenes emitidas). El juego registra el botón base: 'Militia' incluye Man-at-Arms y líneas posteriores; 'Archer', 'Knight', 'Spearman' y 'Skirmisher' igual.")
    if un.empty:
        st.info("No hay órdenes militares registradas.")
    else:
        _chart(C.unit_bars(un, res))
        st.caption("Cada barra muestra la lectura “total” en sólido y la extensión de la lectura “por edificio” en tenue.")
        title("Evolución acumulada", evidence="reconstructed")
        _chart(C.steps(D.cum_orders(D.production(res, "military"), res), res, "unidades militares pedidas (acumulado)"))
        st.caption(AMOUNT_LINES)
    mil, other = D.military_techs(res)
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


def render_build(res):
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
    ps = list(R); shown = D.duo(res) or ps
    if len(shown) > 2:  # con más de dos no se elige una pareja por el usuario
        me = res["meta"].get("me")
        shown = [st.selectbox("Participante", ps, index=ps.index(me) if me in ps else 0, format_func=lambda n: f"{R[n]['label']} · {R[n]['civ']}")]
    for col, n in zip(_cols(len(shown)), shown):
        v = R[n]
        x = b.loc[b.player == n]
        with col:
            title(f"{v['label']} · {v['civ']}", level=4, evidence="reconstructed", color=v["color"])
            display = x.assign(Orden=[D.order_label(text, order) for text, order in zip(x.Orden, x.produccion)])
            table(display[["Tiempo", "Tipo", "Orden"]], keys_for(x, "tipo", "Orden"), height=520)
    st.caption("Órdenes emitidas en orden cronológico y edad según las llegadas observadas. "
               "El acumulado de aldeanos usa la lectura “total”. Cuando aparecen dos cantidades, son las lecturas "
               "“total” y “por edificio”, ambas sin verificar. Desmarca las casillas para ver las filas individuales.")


def render_timeline(res):
    ev = D.timeline_events(res)
    if ev.empty:
        st.info("Sin eventos."); return
    f1, f2, f3 = _cols(3)
    ages = f1.multiselect("Edad", AGE_OPTS, AGE_OPTS, key="tl_age"); kinds = f2.multiselect("Tipo", sorted(ev.Tipo.unique()), sorted(ev.Tipo.unique()), key="tl_kind")
    farms = f3.checkbox("Mostrar granjas y muros", False)
    inv = {D.age_label(a): a for a in D.AGES}
    e = ev[ev.edad.isin([inv[a] for a in ages]) & ev.Tipo.isin(kinds)]
    if not farms: e = e[~e.evento.str.contains("Farm|Wall|Palisade|Gate", regex=True)]
    if e.empty:
        st.info("Ningún evento con esos filtros."); return
    title("Eventos por participante", evidence="observed")
    _chart(C.timeline(e, res))
    st.caption("Las marcas pequeñas son órdenes de casas. Construcciones, tecnologías y producción son órdenes emitidas, no completadas. "
               "Si aparecen dos cantidades, corresponden a las lecturas “total” y “por edificio”, ambas sin verificar.")
    with st.expander("Tabla de eventos (tiempos originales)"):
        title("Eventos registrados", level=4, evidence="observed")
        table(e[["Tiempo", "Jugador", "Tipo", "evento"]].rename(columns={"evento": "Evento"}),
              [D.icon_key(r.tipo, r.evento, r.edad) for r in e.itertuples()], height=420)


def render_actividad(res, data_dir, cfg):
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
        _chart(C.activity_lines(a, res))
    cpm = D.commands_per_min(res); R = D.roles(res)
    items = list(R.items()); per_row = min(4, len(items)) or 1
    for i in range(0, len(items), per_row):
        for c, (n, v) in zip(_cols(per_row), items[i:i + per_row]):
            c.markdown(T.stat(v["label"], f"{cpm.get(n, '—')}", "comandos/min de media", v["color"], T.tag("observed")), unsafe_allow_html=True)
    ac = pd.DataFrame(res.get("action_counts") or [])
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
    hx = x[["Fecha", "Duración", "Mapa", "Jugadores", "Tu civ", "Civ rival", "Resultado"]].copy(); cfg = {}
    u1, u2 = ([A.default().data_uri("civs", c) or "" for c in hx[col]] for col in ("Tu civ", "Civ rival"))  # None se vería como texto
    if any(u1) or any(u2):  # emblemas pequeños solo si hay iconos
        hx.insert(hx.columns.get_loc("Tu civ"), "Tú", u1); hx.insert(hx.columns.get_loc("Civ rival"), "Rival", u2)
        cfg = {"Tú": st.column_config.ImageColumn("", width="small"), "Rival": st.column_config.ImageColumn("", width="small")}
    title("Partidas analizadas", evidence="reconstructed")
    st.dataframe(hx, hide_index=True, width="stretch", column_config=cfg or None)
    labels = {r["match_id"]: f"{r['Fecha']} · {r['Tu civ']} vs {r['Civ rival']}" if r["Civ rival"] != "—" else f"{r['Fecha']} · {r['Jugadores']} jugadores · {r['Tu civ']}"
              for r in x.to_dict("records")}
    pick = st.selectbox("Abrir partida", x.match_id.tolist(), format_func=labels.get) if len(x) else None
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
