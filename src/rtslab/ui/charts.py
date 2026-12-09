"""Gráficos Altair con la paleta del proyecto. Reciben DataFrames ya preparados por `ui.data`."""
import altair as alt
import pandas as pd
from . import assets as A
from .data import AGES, OWN, age_label, amount_text, arrivals, color_scale, idle_unit, roles
from .theme import GOLD, LINE, MUTE, SANS, TEXT


def _fin(c, h=260):
    return (c.properties(height=h).configure(background="transparent", font=SANS)
            .configure_axis(labelColor=MUTE, titleColor=MUTE, gridColor=LINE, domainColor=LINE, tickColor=LINE)
            .configure_legend(labelColor=TEXT, titleColor=MUTE, orient="top", title=None).configure_view(stroke=None))


def _color(R, **legend):
    d, r = color_scale(R); return alt.Color("Jugador:N", scale=alt.Scale(domain=d, range=r), legend=alt.Legend(title=None, **legend))


def _opacity(R, players, active, muted=.24):
    if players is None or all(n in players for n in R):
        return alt.value(active)
    labels = [v["label"] for n, v in R.items() if n in players]
    return alt.condition(alt.FieldOneOfPredicate(field="Jugador", oneOf=labels), alt.value(active), alt.value(muted))


def age_race(res, players=None):
    """Pista de avances: una fila por jugador, marcas en el minuto de llegada a cada edad."""
    R = roles(res); arr = arrivals(res); rows = []
    for n, v in R.items():
        rows.append(dict(Jugador=v["label"], minuto=0.0, Edad="Oscura", y=v["label"]))
        for a in AGES[1:]:
            if a in arr.get(n, {}):
                rows.append(dict(Jugador=v["label"], minuto=arr[n][a] / 60000, Edad=age_label(a), y=v["label"]))
    for r in rows:  # icono de la edad si existe (se usa en lugar del punto)
        inv = {age_label(x): x for x in AGES}; inv["Oscura"] = AGES[0]
        r["url"] = A.default().data_uri("techs", inv[r["Edad"]])
    df = pd.DataFrame(rows); order = [v["label"] for v in R.values()]
    base = alt.Chart(df).encode(y=alt.Y("y:N", sort=order, title=None), x=alt.X("minuto:Q", title="minuto de partida", axis=alt.Axis(format="d", tickMinStep=1)), color=_color(R))
    line = base.mark_line(strokeWidth=3).encode(detail="Jugador:N", opacity=_opacity(R, players, .65))
    tip = ["Jugador", "Edad", alt.Tooltip("minuto:Q", format=".1f")]
    pts = base.mark_point(filled=True, size=130).encode(tooltip=tip, opacity=_opacity(R, players, 1))
    layers = line + pts
    if df.url.notna().any():  # con iconos: imagen sobre cada marca
        layers += alt.Chart(df.dropna(subset=["url"])).mark_image(width=22, height=22).encode(
            x="minuto:Q", y=alt.Y("y:N", sort=order), url="url:N", tooltip=tip, opacity=_opacity(R, players, 1))
    txt = base.mark_text(dy=-16, fontSize=11).encode(text="Edad:N", color=alt.value(TEXT), opacity=_opacity(R, players, 1))
    # Streamlit descuenta la leyenda, el eje y el relleno de la altura declarada.
    return _fin(layers + txt, 40 * len(R) + 100)


def steps(df, res, ytitle, players=None, *, only_selected=False):
    R = roles(res)
    if only_selected and players is not None:
        R = {n: R[n] for n in players}
        df = df.loc[df.Jugador.isin(color_scale(R)[0])]
    time = alt.Tooltip("minuto:Q", format=".1f")
    if "acumulado_por_edificio" in df:
        tip = ["Jugador", time, alt.Tooltip("acumulado:Q", title="Lectura total"),
               alt.Tooltip("acumulado_por_edificio:Q", title="Lectura por edificio")]
    else:
        tip = ["Jugador", time, "acumulado"]
    c = alt.Chart(df).mark_line(interpolate="step-after", strokeWidth=2.4).encode(
        x=alt.X("minuto:Q", title="minuto de partida"), y=alt.Y("acumulado:Q", title=ytitle), color=_color(R),
        tooltip=tip, opacity=_opacity(R, players, 1))
    if "acumulado_por_edificio" in df:
        different = df.loc[df.acumulado != df.acumulado_por_edificio, "Jugador"]
        if not different.empty:
            dashed = c.properties(data=df[df.Jugador.isin(different)]).mark_line(
                interpolate="step-after", strokeWidth=2.4, strokeDash=[6, 4]
            ).encode(y=alt.Y("acumulado_por_edificio:Q", title=ytitle))
            return _fin(c + dashed)
    return _fin(c)


def idle_bars(frames: dict[str, pd.DataFrame], res):
    """Conserva el espacio de cada edad y participante aunque falte la barra."""
    R = {n: v for n, v in roles(res).items() if v["label"] in frames}
    df = pd.concat([f.assign(Jugador=lab) for lab, f in frames.items()])
    estimates = df.dropna(subset=["idle_s"]).assign(Unidad=lambda d: d.n_tcs.map(idle_unit))
    order = [age_label(a) for a in AGES]
    ytitle = estimates.Unidad.iloc[0] if estimates.Unidad.nunique() == 1 else "TC-segundos"
    slots = alt.Chart().encode(
        x=alt.X("Edad:N", sort=order, scale=alt.Scale(domain=order), title=None),
        xOffset=alt.XOffset("Jugador:N", scale=alt.Scale(domain=list(frames))),
    )
    measured = slots.properties(data=estimates).encode(
        y=alt.Y("idle_s:Q", title=ytitle),
        tooltip=["Jugador", "Edad", "Unidad", alt.Tooltip("idle_s:Q", format=".1f", title="Idle TC")],
    )
    bars = measured.mark_bar().encode(color=_color(R))
    labels = measured.mark_text(dy=-5, baseline="bottom", color=TEXT).encode(text=alt.Text("idle_s:Q", format=".1f"))
    many_players = len(frames) > 2
    unreached = slots.properties(data=df.loc[~df.alcanzada]).mark_text(
        dy=-5, color=TEXT, angle=270 if many_players else 0,
        align="left" if many_players else "center", baseline="middle" if many_players else "bottom",
    ).encode(
        y=alt.YValue("height"), text=alt.value("no alcanzada"), tooltip=["Jugador", "Edad"],
    )
    return _fin(bars + labels + unreached)


def unit_bars(df, res, players=None):
    R = {n: v for n, v in roles(res).items() if players is None or n in players}
    # La lectura por edificio siempre alcanza al menos la cantidad de la lectura total.
    maxima = df.groupby("Unidad").Pedidas_por_edificio.max().sort_index()
    order = maxima.sort_values(ascending=False, kind="stable").index.tolist()
    df = df.assign(Cantidad=[amount_text(total, by_building) for total, by_building in
                            zip(df.Pedidas, df.Pedidas_por_edificio)])
    base = alt.Chart(df).encode(y=alt.Y("Unidad:N", scale=alt.Scale(domain=order), title=None),
                                yOffset=alt.YOffset("Jugador:N", scale=alt.Scale(domain=sorted(df.Jugador.unique()))),
                                tooltip=["Jugador", "Unidad", alt.Tooltip("Pedidas:Q", title="Lectura total"),
                                         alt.Tooltip("Pedidas_por_edificio:Q", title="Lectura por edificio")])
    # Reserva espacio en píxeles para el texto incluso cuando cambia el ancho del gráfico.
    label_space = 10 * df.Cantidad.str.len().max() + 14
    scale = alt.Scale(range=[0, alt.ExprRef(expr=f"max(1, width - {label_space})")])
    title = "unidades pedidas (órdenes emitidas)"
    x = alt.X("Pedidas:Q", title=title, scale=scale, stack=None)
    x_end = alt.X("Pedidas_por_edificio:Q", title=title, scale=scale)
    color = _color(R, symbolOpacity=1)
    total = base.mark_bar().encode(x=x, color=color)
    extra = base.mark_bar(opacity=.35).encode(x=x_end, x2="Pedidas:Q", color=color)
    labels = base.mark_text(align="left", dx=5, color=TEXT, fontSize=11).encode(x=x_end, text="Cantidad:N")
    return _fin(total + extra + labels, max(200, (26 if len(R) <= 2 else 11) * len(order) * max(1, len(R))))


def activity_lines(df, res, players=None):
    R = roles(res)
    c = alt.Chart(df).mark_line(strokeWidth=2).encode(x=alt.X("minuto:Q", title="minuto de partida"), y=alt.Y("comandos:Q", title="comandos registrados por minuto"),
                                                       color=_color(R), tooltip=["Jugador", "minuto", "comandos"],
                                                       opacity=_opacity(R, players, 1))
    return _fin(c)


def timeline(ev, res, players=None):
    """Carriles por jugador. Casas = marcas pequeñas; otros eventos = puntos por tipo."""
    order = [v["label"] for n, v in roles(res).items() if players is None or n in players]
    d = ev.copy(); d["minuto"] = d.t_ms / 60000; d["marca"] = d.es_casa.map({True: "Casa", False: "Otros eventos"})
    kinds = ["Avance de edad", "Construcción", "Tecnología", "Producción", "Mercado", "Otros"]
    pal = [GOLD, "#8fa3b8", "#b58cd9", "#59b88c", "#e0a526", "#777f8a"]
    y = alt.Y("Jugador:N", scale=alt.Scale(domain=order), title=None)
    big = alt.Chart(d[~d.es_casa]).mark_point(filled=True, size=70).encode(
        x=alt.X("minuto:Q", title="minuto de partida"), y=y,
        color=alt.Color("Tipo:N", scale=alt.Scale(domain=kinds, range=pal), legend=alt.Legend(title=None)),
        tooltip=["Jugador", "Tiempo", "Tipo", alt.Tooltip("evento:N", title="Evento")])
    small = alt.Chart(d[d.es_casa]).mark_tick(thickness=2, size=10, color="#d8c9a0", opacity=.8).encode(
        x="minuto:Q", y=y, tooltip=["Jugador", "Tiempo", alt.Tooltip("evento:N", title="Evento")])
    layers = big + small
    ic = _key_icons(d)
    if not ic.empty:
        layers += alt.Chart(ic).mark_image(width=22, height=22).encode(x="minuto:Q", y=y, url="url:N",
                                                                         tooltip=["Jugador", "Tiempo", alt.Tooltip("evento:N", title="Evento")])
    return _fin(layers, 90 + 80 * len(order))


def history_points(df):
    d = df.dropna(subset=["feudal_tu_s"]).copy(); d["feudal_min"] = d.feudal_tu_s / 60
    d["icon"] = [A.default().data_uri("civs", civ) if known else None
                 for civ, known in zip(d["Tu civ"], d.tu_identificado)]
    title = "Llegada a Feudal (min)"
    base = alt.Chart(d).encode(
        x=alt.X("Fecha:N", title=None, sort="ascending", axis=alt.Axis(labelOverlap="greedy")),
        y=alt.Y("feudal_min:Q", title=title, scale=alt.Scale(zero=False), axis=alt.Axis(format=".2~f")),
        tooltip=["Fecha", "Tu civ", "Civ rival", "Resultado", alt.Tooltip("feudal_min:Q", title=title, format=".1f")])
    points = base.mark_point(filled=True, size=90, color=OWN)
    if d.icon.notna().any():
        points = (points.transform_filter("!isValid(datum.icon)") +
                  base.transform_filter("isValid(datum.icon)").mark_image(width=24, height=24).encode(url="icon:N"))
    return _fin(points, 320)


_SKIP = ("Farm", "Wall", "Palisade", "Gate", "House")


def _key_icons(d):
    """Eventos con icono para el timeline sin saturar: llegadas de edad, 1.ª orden de cada tipo de edificio/tecnología por jugador y 1.ª operación de mercado."""
    from .data import icon_key
    seen, rows = set(), []
    for r in d.sort_values("t_ms").itertuples():
        if r.tipo == "age" and not str(r.evento).startswith("Llegada"):
            continue
        if r.tipo not in ("age", "build", "market") or (r.tipo == "build" and any(s in str(r.evento) for s in _SKIP)):
            continue
        k = icon_key(r.tipo, r.evento, r.edad)
        key = (r.player, r.tipo, k)
        if not k or key in seen:
            continue
        seen.add(key); u = A.default().data_uri(*k)
        if u:
            rows.append(dict(Jugador=r.Jugador, minuto=r.minuto, Tiempo=r.Tiempo, evento=r.evento, url=u))
    return pd.DataFrame(rows)
