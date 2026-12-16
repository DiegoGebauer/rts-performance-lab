# Borradores de contacto (NO enviados)

Los revisas y envías tú; **no se envía nada sin tu aprobación**. Sin datos personales, identificadores, rutas ni grabaciones: añade nombre y correo al enviarlos. Contexto y grados de certeza: [full_game_state_discovery.md](full_game_state_discovery.md). Las frases sobre privacidad describen el código a 2026-12-15; si el producto cambia, revísalas antes de enviar.

El borrador comercial largo a World's Edge (permisos para cobrar) sigue en [proposal_world_edge.md](proposal_world_edge.md). El 2 de abajo es la pregunta corta de acceso a estado; no envíes los dos a la vez. La pregunta 6 del borrador comercial pide una fuente estructurada autorizada de estadísticas, efectos y bonificaciones por build.

## Datos, por si piden más detalle
Los borradores 1 y 2 llevan un resumen. El detalle: la aplicación corre hoy en el equipo del usuario; guarda en local el análisis, una huella de cada archivo, los nombres visibles de los participantes y, de sus identificadores de perfil, una huella con sal local (el identificador propio, solo si el usuario lo configura). Borra el archivo subido al terminar de procesarlo. Lee el chat solo para detectar los avisos de cambio de edad y no guarda su texto. **Todavía no permite borrar una partida concreta.** No llama a ningún servicio del juego.

## 1. CaptureAge
Canal: support@captureage.com (publicado en sus términos) o su Discord.

**Subject:** Authorized access to finished-match statistics for an independent post-game coaching tool

Hello,

I'm an independent developer building a post-game coaching application for Age of Empires II: DE. Players upload their own recorded games and get an analysis after the match. It does no live or in-match assistance. Today it runs locally on the player's machine; I would like to offer it as a web service later, possibly paid.

It reads the recorded game with an open-source community parser, so it only sees the players' commands. It cannot tell what actually happened: losses, destroyed buildings, resources, population or completed production.

I would like to ask:
1. Is there, or could there be, an authorized way for a third party to obtain statistics of finished matches from CaptureAge (an export, an API, a documented file format, or a processing service)? Under what terms and at what cost?
2. May CaptureAge's displayed values be used as a manual reference to validate my own estimates?
3. Is any commercial use possible through a separate agreement, and whom should I talk to?

About data: uploaded files are deleted after processing; the local database keeps the analysis, participants' display names and salted hashes of other players' profile IDs. There is no per-match deletion yet; I plan to add it before sharing the product.

I will not use undocumented endpoints, third-party credentials or reverse-engineered access to your software. Thank you for your work on CaptureAge.

Best regards,
[Name] · [contact]

## 2. World's Edge
Canal: soporte oficial de Age of Empires (ábrelo en un navegador) o el foro oficial de AoE II. No encontré un canal para desarrolladores.

**Subject:** Is there an authorized way for independent developers to access finished-match data in AoE II: DE?

Hello,

I'm an independent developer building a post-game coaching application for Age of Empires II: Definitive Edition. Players upload their own recorded games; there is no live or in-match assistance. Today it runs locally on the player's machine, and I would like to offer it as a web service later, possibly paid.

Recorded games store player commands but not game state, so losses, destroyed buildings, resources or completed production cannot be known from the file.

1. Is there an official or planned way (an API, a statistics export from a replay, a developer program) for a third-party tool to obtain statistics or state of finished matches? How would I apply, and under what terms?
2. The game exposes an interface during replay playback that spectator software uses. Is third-party use of it permitted, or can it be licensed? I have not used it and will not without permission.
3. Do the Game Content Usage Rules allow this kind of tool, and is a separate agreement needed for a paid version?

About data: uploaded files are deleted after processing; the database keeps the analysis, participants' display names and salted hashes of other players' profile IDs. Per-match deletion is not built yet; I plan to add it before sharing the product.

Thank you for any guidance or a pointer to the right team.

Best regards,
[Name] · [contact]

## 3. SAGE (investigadores)
Canal: un issue en github.com/Siewart/sage, las discusiones del dataset en Hugging Face o su Discord. **Un issue es público**: no añadas datos personales.

**Subject:** Using the SAGE corpus to validate command-only replay analysis, and a possible collaboration

Hello,

I'm building a post-game coaching application for AoE II: DE that works only from recorded commands. I have used a small sample of your `may2026` set as ground truth to measure how far command-based reconstruction is from the real game state (queues, orders, age arrivals, cancellations). Thank you for publishing it.

Questions:
1. Does the dataset's CC0 dedication cover using it to validate, or to train models for, a product that might later be paid? Do the permissions you received from CaptureAge and Microsoft set any limits we should respect?
2. In the events table, which entity is the attacker and which the victim for `death` and `damage`? Is the damage table complete?
3. Would you be willing to describe how the `.caderec` to Arrow export works, or to run it on a small number of consented games for validation?

In return I can share error measurements of command-only reconstruction against your state data, if that is useful for your work.

Best regards,
[Name]

## 4. LibreMatch
Canal: discusiones de github.com/librematch/genie. **Es público**: no añadas datos personales.

**Subject:** genie for server-side post-game analysis: roadmap, stable state API and licensing

Hello,

I'm building a post-game coaching application for AoE II: DE that today works only from recorded commands. I have been reading genie and its progress dashboard with interest.

1. Which game builds do you plan to support next, and how long after a patch do you expect support to follow?
2. Do you plan a stable API or export of game state (kills with attacker and victim, buildings destroyed, resources, population, completed production)?
3. For a web service that runs genie unmodified as a separate process, how do you read the AGPL obligations? Is a separate licence conceivable for that case?
4. How should a server obtain the matching game data file in a way you consider legitimate?

I have not copied or integrated any of your code. If running your checkpoint comparison on recordings I am allowed to share would help, tell me what you need.

Best regards,
[Name]
