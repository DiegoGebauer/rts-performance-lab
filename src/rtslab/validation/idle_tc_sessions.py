"""Guiones de observación manual para las sesiones controladas de Idle TC."""

import csv
import io

from rtslab.validation.idle_tc_obs import HEADER


def _step(step, event, note, *, tc="", tag="", optional=False):
    return dict(step=step, tc=tc, event=event, tag=tag, value="", note=note, optional=optional)


def _empty(step, tag, note, *, tc="TC1", optional=False):
    return _step(step, "empty", note, tc=tc, tag=tag, optional=optional)


def _anchor(step):
    return _step(step, "anchor", "Pausa justo tras el primer clic de producción y anota el reloj.")


def _multi(step, targets, action):
    rows = []
    for index in range(1, targets + 1):
        tc = f"TC{index}"
        rows.extend((
            _step(step, "queue", f"{action}. Anota cuántos iconos hay en {tc} justo después.",
                  tc=tc, tag="multi_tc"),
            _empty(step, "multi_tc", f"Anota cuándo se vacía {tc}.", tc=tc),
        ))
    return rows


def _age(step, name, *, optional=False, start_note="Anota cuándo empieza a avanzar la barra."):
    return [
        _step(step, "age_start", f"{name} — {start_note}",
              tag="age_up", optional=optional),
        _step(step, "age_arrival", f"{name} — Anota cuándo aparece el mensaje de llegada.",
              tag="age_up", optional=optional),
    ]


SESSIONS = {
    "S1": dict(
        id="S1", title="Colas, housed y rechazos", lobby="Franks · Dark Age · recursos Standard · 1 TC",
        steps=[
            _anchor("S1-00"),
            _step("S1-01", "stall_start", "housed — Anota cuándo se detiene la cola por población.",
                  tc="TC1", tag="housed"),
            _step("S1-01", "stall_end", "housed — Anota cuándo vuelve a avanzar la cola.",
                  tc="TC1", tag="housed"),
            _empty("S1-01", "housed", "Anota el vaciado tras resolver el bloqueo por población."),
            _empty("S1-02", "single", "Pide un aldeano y anota cuándo se vacía la cola."),
            _step("S1-03", "ignored", "Haz 1 clic sin alimento suficiente. En value, los clics que no encolaron nada (1).",
                  tc="TC1", tag="rejected"),
            _step("S1-04", "ignored", "Haz 5 clics rápidos sin alimento. En value, los clics que no encolaron nada.",
                  tc="TC1", tag="rejected"),
            _step("S1-05", "queue", "Haz Shift+clic con alimento para 2–3 aldeanos. En value, los iconos que quedan en la cola.",
                  tc="TC1", tag="rejected"),
            _empty("S1-05", "rejected", "Anota cuándo se vacía la cola tras el pedido parcial."),
            _empty("S1-06", "batch", "Haz Shift+clic con alimento suficiente. Anota cuándo se vacía la cola."),
            _step("S1-07", "ignored", "Haz 5 clics rápidos con alimento de sobra. En value, los clics que no encolaron nada; omite la fila si todos encolaron.",
                  tc="TC1", tag="batch"),
            _empty("S1-07", "batch", "Anota cuándo se vacía la cola tras los 5 clics rápidos."),
        ],
    ),
    "S2": dict(
        id="S2", title="Reparto de órdenes entre TC", lobby="Franks · Castle Age · recursos High · 3 TC",
        steps=[
            _anchor("S2-00"),
            _empty("S2-01", "single", "Pide un aldeano y anota cuándo se vacía la cola."),
            _empty("S2-02", "batch", "Haz Shift+clic y anota cuándo se vacía la cola."),
            *_multi("S2-03", 2, "Selecciona TC1 y TC2 y haz 1 clic"),
            *_multi("S2-04", 2, "Selecciona TC1 y TC2 y haz Shift+clic"),
            *_multi("S2-05", 3, "Selecciona los 3 TC y haz 1 clic"),
            *_multi("S2-06", 3, "Selecciona los 3 TC y haz Shift+clic"),
            *_multi("S2-07", 3, "Selecciona los 3 TC y haz 3 clics rápidos"),
        ],
    ),
    "S3": dict(
        id="S3", title="Cancelaciones y avances de edad", lobby="Franks · Dark Age · recursos High · 1 TC",
        steps=[
            _anchor("S3-00"),
            _empty("S3-01", "single", "Pide un aldeano y anota cuándo se vacía la cola."),
            _empty("S3-02", "batch", "Haz Shift+clic y anota cuándo se vacía la cola."),
            _step("S3-03", "cancel", "Cancela 2 aldeanos y anota cuántos desaparecen.", tc="TC1", tag="cancel"),
            _empty("S3-03", "cancel", "Anota cuándo se vacía la cola tras cancelar 2 aldeanos."),
            _step("S3-04", "cancel", "Cancela 1 aldeano y anota cuántos desaparecen.", tc="TC1", tag="cancel"),
            _empty("S3-04", "cancel", "Anota cuándo se vacía la cola tras cancelar 1 aldeano."),
            _step("S3-05", "cancel", "age — Cancela el avance de edad y anota 1 si se cancela.",
                  tc="TC1", tag="cancel"),
            _empty("S3-05", "cancel", "Anota cuándo se vacía la cola tras cancelar el avance."),
            *_age("S3-06", "Feudal Age"),
            _empty("S3-07", "single", "Pide un aldeano en Feudal Age y anota cuándo se vacía la cola."),
            _empty("S3-08", "batch", "Haz Shift+clic en Feudal Age y anota cuándo se vacía la cola."),
            *_age("S3-09", "Castle Age"),
            _empty("S3-10", "single", "Pide un aldeano en Castle Age y anota cuándo se vacía la cola."),
            _empty("S3-11", "batch", "Haz Shift+clic en Castle Age y anota cuándo se vacía la cola."),
        ],
    ),
    "S4": dict(
        id="S4", title="Bonificación de TC (sesión opcional)",
        lobby="Civilización con bonificación de TC · Dark Age · recursos High · 1 TC",
        steps=[
            _anchor("S4-00"),
            _empty("S4-01", "civ_bonus", "Pide un aldeano en Dark Age y anota cuándo se vacía la cola."),
            _empty("S4-02", "civ_bonus", "Haz Shift+clic en Dark Age y anota cuándo se vacía la cola."),
            *_age("S4-03", "Feudal Age", start_note="Avanza con la cola vacía. Anota cuándo empieza a avanzar la barra."),
            _empty("S4-04", "civ_bonus", "Pide un aldeano en Feudal Age y anota cuándo se vacía la cola."),
            _empty("S4-05", "civ_bonus", "Haz Shift+clic en Feudal Age y anota cuándo se vacía la cola."),
            *_age("S4-06", "Castle Age", optional=True),
            _empty("S4-07", "civ_bonus", "Pide un aldeano en Castle Age y anota cuándo se vacía la cola.", optional=True),
            _empty("S4-08", "civ_bonus", "Haz Shift+clic en Castle Age y anota cuándo se vacía la cola.", optional=True),
        ],
    ),
}


def render_template(session, *, civ, build, round_label="r1"):
    try:
        spec = SESSIONS[session]
    except KeyError:
        raise ValueError("Sesión desconocida. Elige S1, S2, S3 o S4.") from None
    civ, build = str(civ).strip(), str(build).strip()
    if not civ or not build or "\n" in civ or "\r" in civ or "\n" in build or "\r" in build:
        raise ValueError("--civ y --build deben tener un valor de una sola línea.")
    output = io.StringIO()
    for key, value in (("session", f"{session}-{round_label}"), ("source", "manual_controlled"), ("role", "development"),
                       ("civ", civ), ("build", build), ("lobby", spec["lobby"])):
        output.write(f"# {key}: {value}\n")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(HEADER)
    for step in spec["steps"]:
        note = step["note"] + (" (opcional)" if step["optional"] else "")
        writer.writerow([step["step"], "", step["tc"], step["event"], step["value"], step["tag"], note])
    return output.getvalue()
