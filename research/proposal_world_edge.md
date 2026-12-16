# Propuesta de contacto con World's Edge / Microsoft (borrador, NO enviado)

Reglas: sin datos personales, identificadores, rutas ni grabaciones. Lo revisas y envías tú, por el canal que elijas; **no se envía nada sin tu aprobación**. Sustituye a efectos comerciales el borrador 2 de `research/contact_drafts.md` (que describía una herramienta personal). Contexto y grados de certeza: `research/official_sources_matrix.md`.

## Canal
No encontré formulario de socios ni programa para desarrolladores. Opciones, de más a menos adecuada: (1) un ticket en el soporte oficial de AoE (el sitio de soporte bloqueó mi lector automático; ábrelo en un navegador para ver el formulario); (2) el foro oficial de AoE II, apartado de modding o feedback, para una pregunta pública sin datos sensibles; (3) las reglas de contenido de Xbox no ofrecen un contacto de licencias (solo un formulario para denunciar contenido). Si hay un contacto legal o de asociaciones, mejor ese.

## Texto (inglés)
**Subject:** Request for guidance and permission: independent post-game training service for Age of Empires II: DE

Hello,

I'm an independent developer building an application that helps Age of Empires II: DE players improve **after** their games. It analyzes recorded game files that the player uploads themselves and returns an analysis and training recommendations. It is a post-game tool only. Today it runs locally on the player's machine; I would like to offer it as a web service.

**What it does not do.** It does not read game memory, inject code, take screenshots or monitor the game. It does not ask for Steam or Microsoft credentials, does not scrape ageofempires.com or call any game service, and gives no live or in-match assistance. It reads the recorded game file with an open-source community parser whose knowledge of the format comes from reverse engineering that format.

**How it handles data.** It processes only files the player provides and deletes each uploaded file after processing it. It keeps the analysis, a hash of the file, the participants' in-game display names and salted hashes of the other participants' profile identifiers; the player's own identifier only if they set it. It reads in-game chat only to detect age-up announcements and does not store chat text. Deleting a single match is not built yet; I plan to add it before the service is shared with others. No public profiles or comparisons of other players.

**What data it needs.** To say anything reliable about matchups, the tool needs the game's rules per build: unit statistics (hit points, attack and armor by class, range, reload time, speed, costs, production and research times), the effects of technologies, and civilization bonuses. Those are not in the recorded file. Today we rely on a community-maintained tree dataset and on the game's own descriptions, which cover little of the effects, so we do not state combat advantages we cannot back up.

**What it needs to know.** Before charging anything or opening it beyond a free private beta, I'd like to understand what is permitted:
1. Do the Game Content Usage Rules allow a commercial service of this kind to display game-derived numeric facts (unit and building costs, research times, names of units, buildings and technologies)? If not, may we use our own wording, our own art and numbers we validate ourselves?
2. Is processing a replay file supplied by the player, and showing the player the analysis of that game (including the opponent's performance in it), acceptable in a paid service? Are there conditions on the opponent's data?
3. Is there, or will there be, an official way for a player to authorize a third-party service to receive their own finished-match replays or statistics (an API, an OAuth-style grant, a developer program)? If so, how does an independent developer apply and under what terms? If not, may we document the manual download from the Stats page as the supported route?
4. Is there a player-facing privacy or visibility setting for match history that a third-party service should respect?
5. What attribution and non-affiliation wording do you require? The product name does not include the game's name.
6. **Authorized structured source of game rules.** Is there, or could there be, an authorized and documented source of per-build statistics, technology effects and civilization bonuses for third-party tools (a published data export, a documented data format, or a license to use the data tables the game itself ships)? We noticed that the game's tools folder distributes Advanced Genie Editor and genieutils with their licenses and source, and that your patch notes mention updating the editor. We have **not** used any of this to read the game's data files and will not without your written permission. We would like to know:
   - whether reading those data files locally, with tools like these, for the purpose of a post-game analysis tool is permitted, and whether that changes if the tool is offered as a paid service;
   - whether the extracted numbers may be shown to players in a commercial product, and under what attribution;
   - whether tables derived from the data may be stored on our servers, or must be computed only on the player's device;
   - how updates are published: is there a build identifier and a notice of data changes with each patch, so a tool can stay in step and mark older analyses as out of date;
   - whether a lighter alternative exists, such as a read-only reference file per build that you approve us to use.

I'm happy to share a description of the product and its privacy design. Thank you for any guidance or a pointer to the right team.

Best regards,
[Name] · [contact email]

## Antes de enviar
- Las afirmaciones de privacidad se corrigieron el 2026-12-15 para describir el código de esa fecha (nombres guardados en local, identificadores ajenos como HMAC, chat leído solo para las llegadas de edad, sin borrado por partida, parser de la comunidad). Si el producto cambia, revísalas antes de enviar.
- Decidir el canal y la identidad que firma (no incluye datos personales hasta que tú los añadas).
- La pregunta 6 es nueva (CI-1b, 2026-12-15): el DAT del juego **no se ha leído** y la lectura sigue sin autorizar hasta aclarar las condiciones de uso ([licencias](licensing.md)). El texto no debe sugerir lo contrario ni mencionar rutas ni la instalación del usuario.
- Confirmar que no hay otro contacto previo (por ejemplo, el tuyo con CaptureAge: no se mezcla).
- Registrar la fecha y la respuesta en `research/official_sources_matrix.md` (§8). **No cambia lo implementado hasta tener respuesta escrita.**
