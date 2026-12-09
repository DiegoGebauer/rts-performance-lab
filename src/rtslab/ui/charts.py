"""Gráficos Altair con la paleta del proyecto. Reciben DataFrames ya preparados por `ui.data`."""
import altair as alt
import pandas as pd
from . import assets as A
from .data import AGES, age_label, arrivals, color_scale, roles
from .theme import GOLD, LINE, MUTE, TEXT


def _fin(c, h=260):
    return (c.properties(height=h).configure(background="transparent")
            .configure_axis(labelColor=MUTE, titleColor=MUTE, gridColor=LINE, domainColor=LINE, tickColor=LINE)
            .configure_legend(labelColor=TEXT, titleColor=MUTE, orient="top", title=None).configure_view(stroke=None))


def _color(R):
    d, r = color_scale(R); return alt.Color("Jugador:N", scale=alt.Scale(domain=d, range=r), legend=alt.Legend(title=None))


def age_race(res):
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
    base = alt.Chart(df).encode(y=alt.Y("y:N", sort=order, title=None), x=alt.X("minuto:Q", title="minuto de partida"), color=_color(R))
    line = base.mark_line(strokeWidth=3, opacity=.6).encode(detail="Jugador:N")
    tip = ["Jugador", "Edad", alt.Tooltip("minuto:Q", format=".1f")]
    pts = base.mark_point(filled=True, size=190, opacity=1).encode(tooltip=tip)
    layers = line + pts
    if df.url.notna().any():  # con iconos: imagen sobre cada marca
        layers += alt.Chart(df.dropna(subset=["url"])).mark_image(width=30, height=30).encode(
            x="minuto:Q", y=alt.Y("y:N", sort=order), url="url:N", tooltip=tip)
    txt = base.mark_text(dy=-24, color=TEXT, fontSize=11).encode(text="Edad:N")
    return _fin(layers + txt, max(170, 48 * len(R) + 40))


def steps(df, res, ytitle):
    R = roles(res)
    c = alt.Chart(df).mark_line(interpolate="step-after", strokeWidth=2.4).encode(
        x=alt.X("minuto:Q", title="minuto de partida"), y=alt.Y("acumulado:Q", title=ytitle), color=_color(R),
        tooltip=["Jugador", alt.Tooltip("minuto:Q", format=".1f"), "acumulado"])
    return _fin(c)


def idle_bars(frames, res):
    """frames: {jugador_label: DataFrame de idle_by_age}. Edades en orden cronológico; las no alcanzadas no dibujan barra."""
    R = roles(res); rows = []
    for lab, f in frames.items():
        for _, r in f.iterrows():
            rows.append(dict(Jugador=lab, Edad=r.Edad, idle_s=r.idle_s))
    df = pd.DataFrame(rows).dropna(subset=["idle_s"])
    order = [age_label(a) for a in AGES]
    c = alt.Chart(df).mark_bar().encode(x=alt.X("Edad:N", sort=order, title=None), xOffset="Jugador:N", y=alt.Y("idle_s:Q", title="segundos sin cola (estimado)"),
                                        color=_color(R), tooltip=["Jugador", "Edad", alt.Tooltip("idle_s:Q", format=".1f")])
    return _fin(c)


def unit_bars(df, res):
    R = roles(res); order = df.groupby("Unidad").Pedidas.sum().sort_values(ascending=False).index.tolist()
    c = alt.Chart(df).mark_bar().encode(y=alt.Y("Unidad:N", sort=order, title=None), x=alt.X("Pedidas:Q", title="unidades pedidas (órdenes emitidas)"),
                                        yOffset="Jugador:N", color=_color(R), tooltip=["Jugador", "Unidad", "Pedidas"])
    return _fin(c, max(200, (26 if len(R) <= 2 else 11) * len(order) * max(1, len(R))))  # barras más finas con muchos jugadores


def activity_lines(df, res):
    R = roles(res)
    c = alt.Chart(df).mark_line(strokeWidth=2).encode(x=alt.X("minuto:Q", title="minuto de partida"), y=alt.Y("comandos:Q", title="comandos registrados por minuto"),
                                                       color=_color(R), tooltip=["Jugador", "minuto", "comandos"])
    return _fin(c)


def timeline(ev, res):
    """Carriles por jugador. Casas = marcas pequeñas; otros eventos = puntos por tipo."""
    R = roles(res); arr = arrivals(res); order = [v["label"] for v in R.values()]
    d = ev.copy(); d["minuto"] = d.t_ms / 60000; d["marca"] = d.es_casa.map({True: "Casa", False: "Otros eventos"})
    kinds = ["Avance de edad", "Construcción", "Tecnología", "Producción", "Mercado", "Otros"]
    pal = [GOLD, "#8fa3b8", "#b58cd9", "#59b88c", "#e0a526", "#777f8a"]
    big = alt.Chart(d[~d.es_casa]).mark_point(filled=True, size=70).encode(
        x=alt.X("minuto:Q", title="minuto de partida"), y=alt.Y("Jugador:N", sort=order, title=None),
        color=alt.Color("Tipo:N", scale=alt.Scale(domain=kinds, range=pal), legend=alt.Legend(title=None)),
        tooltip=["Jugador", "Tiempo", "Tipo", alt.Tooltip("evento:N", title="Evento")])
    small = alt.Chart(d[d.es_casa]).mark_tick(thickness=2, size=10, color="#d8c9a0", opacity=.8).encode(
        x="minuto:Q", y=alt.Y("Jugador:N", sort=order), tooltip=["Jugador", "Tiempo", alt.Tooltip("evento:N", title="Evento")])
    layers = big + small
    ic = _key_icons(d)
    if not ic.empty:
        layers += alt.Chart(ic).mark_image(width=22, height=22).encode(x="minuto:Q", y=alt.Y("Jugador:N", sort=order), url="url:N",
                                                                         tooltip=["Jugador", "Tiempo", alt.Tooltip("evento:N", title="Evento")])
    return _fin(layers, 90 + 80 * len(order))


def history_points(df):
    d = df.dropna(subset=["feudal_tu_s"]).copy(); d["feudal_min"] = d.feudal_tu_s / 60
    c = alt.Chart(d).mark_point(filled=True, size=90, color="#4c8dff").encode(
        x=alt.X("Fecha:N", title=None, sort=None), y=alt.Y("feudal_min:Q", title="llegada a Feudal (min)", scale=alt.Scale(zero=False)),
        tooltip=["Fecha", "Tu civ", "Civ rival", "Resultado", alt.Tooltip("feudal_min:Q", format=".1f")])
    return _fin(c, 220)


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
