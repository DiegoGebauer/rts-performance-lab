# Propuesta de contacto con World's Edge / Microsoft (borrador, NO enviado)

Reglas: sin datos personales, identificadores, rutas ni grabaciones. Lo revisas y envías tú, por el canal que elijas; **no se envía nada sin tu aprobación**. Sustituye a efectos comerciales el borrador 2 de `research/contact_drafts.md` (que describía una herramienta personal). Contexto y grados de certeza: `research/official_sources_matrix.md`.

## Canal
No encontré formulario de socios ni programa para desarrolladores. Opciones, de más a menos adecuada: (1) un ticket en el soporte oficial de AoE (el sitio de soporte bloqueó mi lector automático; ábrelo en un navegador para ver el formulario); (2) el foro oficial de AoE II, apartado de modding o feedback, para una pregunta pública sin datos sensibles; (3) las reglas de contenido de Xbox no ofrecen un contacto de licencias (solo un formulario para denunciar contenido). Si hay un contacto legal o de asociaciones, mejor ese.

## Texto (inglés)
**Subject:** Request for guidance and permission: independent post-game training service for Age of Empires II: DE

Hello,

I'm an independent developer building a web service that helps Age of Empires II: DE players improve **after** their games. It analyzes recorded game files that the player uploads themselves and returns an analysis and training recommendations. It is a post-game tool only.

**What it does not do.** It has no client to install. It does not read game memory, inject code, take screenshots or monitor the player's computer. It does not ask for Steam or Microsoft credentials, does not scrape ageofempires.com, and gives no live or in-match assistance. It uses no unofficial or reverse-engineered interfaces.

**How it handles data.** It processes only files the player provides. It does not store opponents' names or profile identifiers (they are replaced by aliases). It does not process chat. The original file is not retained by default. Deletion on request. No public profiles or comparisons of other players.

**What it needs to know.** Before charging anything or opening it beyond a free private beta, I'd like to understand what is permitted:
1. Do the Game Content Usage Rules allow a commercial service of this kind to display game-derived numeric facts (unit and building costs, research times, names of units, buildings and technologies)? If not, may we use our own wording, our own art and numbers we validate ourselves?
2. Is processing a replay file supplied by the player, and showing the player the analysis of that game (including the opponent's performance in it), acceptable in a paid service? Are there conditions on the opponent's data?
3. Is there, or will there be, an official way for a player to authorize a third-party service to receive their own finished-match replays or statistics (an API, an OAuth-style grant, a developer program)? If so, how does an independent developer apply and under what terms? If not, may we document the manual download from the Stats page as the supported route?
4. Is there a player-facing privacy or visibility setting for match history that a third-party service should respect?
5. What attribution and non-affiliation wording do you require? The product name does not include the game's name.

I'm happy to share a description of the product and its privacy design. Thank you for any guidance or a pointer to the right team.

Best regards,
[Name] · [contact email]

## Antes de enviar
- **No enviar tal cual:** tres afirmaciones de privacidad del texto no coinciden con el código (comprobado el 2026-12-14). La web guarda en local los nombres de los participantes (los identificadores, como HMAC); el parser lee mensajes de chat para obtener las llegadas de edad; y no hay borrado de una partida a petición. Además, el formato de grabación se lee con un parser de la comunidad obtenido por ingeniería inversa (`mgz`), lo que conviene explicar junto a «no unofficial or reverse-engineered interfaces». Se corrige el texto o el producto antes de enviarlo.
- Decidir el canal y la identidad que firma (no incluye datos personales hasta que tú los añadas).
- Confirmar que no hay otro contacto previo (por ejemplo, el tuyo con CaptureAge: no se mezcla).
- Registrar la fecha y la respuesta en `research/official_sources_matrix.md` (§8). **No cambia lo implementado hasta tener respuesta escrita.**
