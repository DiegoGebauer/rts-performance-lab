"""Criterio ÚNICO de duelo confirmado; lo usan el parser, la lectura de resultados y la UI.

Solo un 1v1 ranked demuestra que dos participantes se oponen. En un lobby sin ranking dos humanos pueden ser aliados
contra la IA (que la cabecera no identifica), y en equipos la pertenencia aún no está verificada.
"""
NO_DUEL = "sin duelo confirmado: resultado no inferido"


def is_confirmed_duel(mode, n_players):
    return mode == "ranked_1v1" and n_players == 2


def conservative(res):
    """Vista de un resultado guardado sin afirmaciones que ya no se sostienen. El archivo no se reescribe."""
    meta, players = res.get("meta") or {}, res.get("players") or []
    if not is_confirmed_duel(meta.get("mode"), len(players)):
        meta.update(winner=None, my_result=None, result_source=NO_DUEL, result_reliability="none")
        if (res.get("result_schema") or 1) < 3:  # hasta el esquema 2 el rating salía del primer leaderboard
            for p in players:
                p["rating_postgame"] = p["rank_postgame"] = None
    return res
