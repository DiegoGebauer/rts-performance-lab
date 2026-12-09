"""Fragmentos de render con iconos opcionales (HTML/Streamlit). Resolución en `assets`; nombres de eventos en `data.icon_key`."""
from html import escape
import streamlit as st
from . import assets as A, data as D, theme as T


def icon(category, name, size=18, alt=None, cls="ico"):
    """<img> del icono o '' si no existe (el texto que lo acompaña sigue funcionando solo)."""
    u = A.default().data_uri(category, name, alt)
    return f'<img class="{cls}" src="{u}" width="{size}" height="{size}" alt="">' if u else ""


def emblem(civ, color, size=52):
    """Emblema de civilización o monograma dorado si no hay icono."""
    i = icon("civs", civ, size, cls="emblem")
    if i:
        return i
    ini = "".join(w[0] for w in str(civ).split()[:2]).upper() or "?"
    return f'<span class="mono" style="width:{size}px;height:{size}px;color:{color}">{escape(ini)}</span>'


def title(text, category=None, name=None, level=3, *, evidence=None, color=None):
    """Título de sección con icono y etiqueta de evidencia opcionales."""
    ic = icon(category, name, 22) if category else ""
    badge = T.tag(evidence) if evidence else ""
    style = f' style="color:{color}"' if color else ""
    st.markdown(f'<h{level} class="ic"{style}>{ic}{escape(text)}{badge}</h{level}>', unsafe_allow_html=True)


def with_icons(df, keys):
    """Añade la columna 'Icono' (imagen) a una tabla SOLO si al menos una fila tiene icono. `keys` = [(categoría, nombre) | None, ...].
    Devuelve (df, column_config)."""
    uris = [A.default().data_uri(*k) if k else None for k in keys]
    if not any(uris):
        return df, None
    out = df.copy(); out.insert(0, "Icono", uris)
    return out, {"Icono": st.column_config.ImageColumn("", width="small")}


def table(df, keys, **kw):
    d, cfg = with_icons(df, keys)
    st.dataframe(d, hide_index=True, width="stretch", column_config=cfg, **kw)


def keys_for(df, tipo_col, text_col, age_col=None):
    return [D.icon_key(r[tipo_col], r[text_col]) for _, r in df.iterrows()]
