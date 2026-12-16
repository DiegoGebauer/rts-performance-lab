# Fuentes oficiales y autorizadas: matriz de acceso (2026-12-09)

> **Actualizado el 2026-12-14 por [V-R2](online_sources_vr2.md)**, que sí consultó la API comunitaria: cambia la fila 4 y matiza la conclusión 1.

**No es asesoría legal.** Pregunta: qué datos de AoE2 podemos obtener oficialmente y bajo qué condiciones se pueden automatizar y usar en un **producto comercial** (micro-SaaS web). Complementa `research/licensing.md` y `research/future_state_reconstruction.md` (no se repiten). Decisión de producto del 2026-12-09: sin instalación, sin memoria del juego, sin inyección, sin capturas, sin monitorización del equipo, sin credenciales de Steam/Microsoft, sin asistencia en vivo, respeto a la privacidad de los jugadores, solo fuentes y métodos autorizados, análisis posterior a la partida.

## 1. Cómo se leyó y qué grado tiene cada afirmación
- **[V] Verificado**: leído directamente en esta sesión (texto de la página o archivo).
- **[B] Resumen de búsqueda**: lo dice el resumen de un buscador sobre una página que **mi lector automático no pudo abrir** (HTTP 403). No lo he leído yo; hay que abrirlo en un navegador antes de apoyarse en ello.
- **[C] Comunidad**: documentación o afirmación de terceros. Sirve como referencia técnica, **no como autorización**.
- **[H] Hipótesis / inferencia mía.**
- **[A] Ausencia**: no lo encontré en las fuentes leídas; no prueba que no exista un acuerdo privado.

No se usó ningún identificador personal, credencial ni acceso con sesión iniciada. Se respetaron los 403: no se intentó eludirlos.

## 2. Qué hay oficialmente
| Fuente | Qué contiene | Grado |
|---|---|---|
| [ageofempires.com/stats](https://www.ageofempires.com/stats/) | Página de estadísticas. Sin sesión solo muestra "Please sign in to see game stats." Inicio de sesión con cuenta Microsoft/Xbox, Steam o PlayStation. El menú lista clasificaciones de AoE DE, **AoE II DE**, AoE III DE, AoE IV y AoM Retold, y "My Stats" por juego. El contenido tras iniciar sesión **no se pudo ver** | [V] la puerta de acceso y el menú |
| Artículo de soporte: [descargar replays desde Stats](https://support.ageofempires.com/hc/en-us/articles/34920298779540-Downloading-Replay-Files-through-the-Age-of-Empires-Stats-page) | Desde Global Stats o My Stats, el botón de "film strip" junto al nombre del jugador descarga una carpeta comprimida; se descomprime y el `.aoe2record` se copia a la carpeta de replays del juego. **Es un procedimiento manual del jugador, con sesión iniciada** | [B] (403 a mi lector) |
| Artículo de soporte: [ver estadísticas en la web](https://support.ageofempires.com/hc/en-us/articles/4403007717012-How-to-view-Age-of-Empires-stats-on-the-website) | Las estadísticas varían por juego: clasificaciones, estadísticas de carrera por modo y progreso de campañas | [B] (403 a mi lector) |
| Ajuste de privacidad del perfil en la web | **No encontré ninguno** (los foros piden que las estadísticas puedan ocultarse) | [A] |
| API pública o programa para desarrolladores de datos de partidas de AoE II DE | **No encontré ninguno.** learn.microsoft.com/gaming no menciona AoE; sus recursos son GDK, PlayFab e ID@Xbox (publicar juegos, no leer datos de partidas). Tres hilos del foro oficial (2021–2022) piden una API; **ninguno tiene respuesta de personal** (leí la página 1 del tercero) | [A] |
| Mods oficiales | Existen "Submit a Mod" y guías (no se pudieron abrir). No son una API de estadísticas | [B] |

## 3. Condiciones aplicables (texto leído)
**[V] Game Content Usage Rules** ([xbox.com/developers/rules](https://www.xbox.com/en-US/developers/rules); "Last Updated: January 2015"; el lector limita las citas):
- Licencia "personal, non-exclusive, non-sublicenseable, non-transferable, revocable, limited"; uso "personal, noncommercial". Cubre juegos publicados y propiedad de Microsoft Studios.
- "You can't sell or otherwise earn any compensation from your Item, including through advertisements"; no publicar en un sitio con suscripción o pagos ni en una página donde se vendan otros servicios; no usar Game Content en una app de pago.
- "Where someone is trying to use Game Content to promote their commercial venture (even just a commercial website), they need our permission", y la página añade que **hasta ahora no se la han dado a nadie**. No indica proceso ni contacto para solicitarla.
- Exige aviso "© Microsoft Corporation" y de no afiliación, y un enlace a las reglas. Prohíbe "reverse engineer our games to access the assets".
- **No menciona** herramientas de terceros, replays ni datos derivados de archivos del juego.
- [H] Las reglas regulan obras creativas ("Items": vídeos, capturas), no servicios de datos. Si el nombre, iconos, textos y cifras del juego cuentan como "Game Content" en un SaaS es **una pregunta abierta que solo Microsoft puede contestar**.

**[V] Microsoft Services Agreement** (enlazado desde ageofempires.com y la página de Stats; versión publicada el 2026-07-30, en vigor el 2026-09-30; solo se verificó textualmente el primer tramo): 3.a.vi "Don't circumvent any restrictions on access to, usage, or availability of the Services", con "impermissible scraping" como ejemplo; 3.a.v prohíbe manipular los servicios para alterar clasificaciones; 8.b.ii prohíbe la ingeniería inversa. [H] Extraer datos del sitio de Stats de forma automática, o con credenciales del usuario, cae en la primera cláusula como mínimo en espíritu.

**[V] Código de conducta de AoE:** menciona "tampering with the game" y socavar partidas. [H] Nada de lo planeado interfiere con el juego (análisis posterior, sin captura ni memoria).

## 4. Tres niveles de acceso, por vía
**Acceso público** = cualquiera puede verlo. **Técnicamente posible** = existe una forma de obtenerlo, esté o no permitida. **Comercialmente autorizado** = hay un permiso o término que lo cubre para un producto de pago.

| # | Vía | Público | Técnicamente posible | Comercialmente autorizado | Decisión |
|---|---|---|---|---|---|
| 1 | **Carga manual** de un `.aoe2record` que el jugador ya tiene (su carpeta de replays) | sí: es su archivo | sí, ya funciona | **No aclarado.** No hallé una cláusula que lo prohíba ni una que lo autorice. [H] El riesgo principal no es el archivo sino los **datos personales de los rivales** que contiene y el contenido del juego que mostramos | **MVP.** Con diseño de privacidad (§6) y revisión legal antes de cobrar |
| 2 | **Descarga manual desde Stats** por el propio jugador (botón oficial) y posterior carga a nuestra web | sí, con su sesión | sí | Es el flujo oficial del jugador; subirlo a un tercero cae en el caso 1 | Se **documenta** como forma de obtener el archivo, sin automatizar |
| 3 | **Automatizar** la descarga desde Stats (scraping o sesión del usuario) | no: requiere inicio de sesión | sí, con credenciales | **No**: choca con 3.a.vi y con el principio de no pedir credenciales | **Descartada** |
| 4 | API comunitaria de World's Edge (listado de partidas y clasificaciones, documentada por LibreMatch; su propio README declara que el endpoint de partidas en curso exige Steam) | sin autenticación en parte de los endpoints [C] | sí [C] | **Sin licencia ni condiciones para terceros.** Una nota oficial de 2023 retira el inicio de sesión de `/community/` | **2026-12-14:** investigación sí; beta gratuita condicionada a tu decisión; producto de pago no sin permiso escrito ([V-R2](online_sources_vr2.md) §10) |
| 5 | gRPC / API privada del juego | no | sí, por ingeniería inversa | no | **Descartada** (ya decidido) |
| 6 | Sitios de terceros (AoE2 Insights, aoestats, AoEBuddy…) | sí | sí | sus propios términos, no leídos en esta sesión; no son fuente autorizada para nosotros | **No integrar** sin acuerdo escrito con cada uno |
| 7 | CaptureAge / `.caderec` | cliente propio | solo desde su cliente | sus términos prohíben ingeniería inversa y uso comercial no previsto (leídos antes) | **Fuera** del producto. SAGE usó `.caderec` con permiso escrito de CaptureAge: **no se extiende a nosotros** |
| 8 | Datos del catálogo (costes, tiempos) y nombres de aoe2techtree | sí (MIT el código) | sí | derivan de archivos del juego; la MIT no concede lo que el autor no tiene (ver `licensing.md`) | **Sin resolver para comercial.** Plan: catálogo propio de cifras validadas + consulta a Microsoft |
| 9 | Iconos e imágenes del juego | locales | sí | **No** en un producto comercial sin permiso | **No se usan** en la web de pago; arte propio (el diseño actual ya admite sustituirlos) |
| 10 | Dataset SAGE | sí (HF) | sí | CC0 para las partes no textuales; los `.aoe2record` originales y las cadenas siguen las reglas de Microsoft | **Solo validación interna y local**; no se redistribuye ni forma parte del producto |

## 5. Qué hace falta para automatizar la obtención en un producto comercial [H]
1. **Autorización escrita** de Microsoft / World's Edge para (a) acceder a los datos o replays de los jugadores por un canal que no sea el manual y (b) usar contenido del juego en un servicio comercial. No hay programa público: habría que pedirla (hay un borrador privado en `research/_private/`, **sin enviar**).
2. **Consentimiento del jugador** para cada sincronización, por un mecanismo oficial de autorización (tipo OAuth) **si existiera**; hoy no existe. Por eso no se piden credenciales.
3. Respeto a la **visibilidad del perfil**: hoy no hay ajuste oficial documentado; hasta entonces no se publican perfiles ni comparaciones de otros jugadores, solo el análisis de las partidas que cada usuario sube.
4. Política de privacidad, base legal y borrado (rivales: nombres e identificadores presentes en el archivo).

**Mientras tanto:** carga manual (admite varios archivos a la vez y arrastrar una carpeta). Es el plan base, no un parche.

## 6. Privacidad por diseño para el caso 1 (carga manual)
- Un `.aoe2record` contiene nombres y perfiles de **todos** los jugadores, incluidos rivales que no son usuarios nuestros. Propuesta: el analizador **no persiste** nombres ni IDs de perfil ajenos; guarda alias (`Jugador 1/2`) y un hash con sal para reconocer "mi cuenta", de modo que el usuario se identifica a sí mismo (campo en su perfil) sin que se muestre ni se conserve el nombre del rival.
- No se retiene el archivo original por defecto: se procesa y se conserva el resultado y el hash. Conservar el original para reanalizar (nuevas versiones del motor) requiere consentimiento explícito y borrado a petición.
- El chat de la partida no se procesa ni se guarda (ya es criterio de `licensing.md`).
- Acceso a la zona privada solo del propio usuario; sin perfiles públicos ni comparación con terceros en la beta.
- Aviso de no afiliación y atribución exigida por las reglas de Microsoft en el pie.
- **Esto cambia el modelo actual**, que guarda nombres reales de los jugadores en el JSON local. Es trabajo previo a cualquier beta con terceros (ver `docs/web_architecture.md`, W2).

## 7. Conclusión
1. **No existe, que yo haya encontrado, programa para desarrolladores ni permiso de uso** (la API comunitaria responde sin autenticación, sin condiciones publicadas). Lo oficial es: el jugador descarga su replay a mano desde Stats (con su cuenta) o usa su carpeta local.
2. **La carga manual es la única vía hoy sin autorización adicional pendiente**, y aun así su uso comercial no está aclarado por escrito: necesita revisión legal.
3. **El bloqueo comercial real es de contenido, no técnico:** las reglas de Microsoft exigen permiso para un negocio comercial que use Game Content y dicen que no se ha concedido a nadie. Hasta que se aclare, el producto de pago debe llevar texto propio, arte propio y cifras validadas, y **la beta privada debe ser gratuita**.
4. Ninguna integración automática se implementa. La propuesta de contacto está preparada y sin enviar.

## 8. Pendiente de verificar (por ti, en navegador, o con consulta a Microsoft)
- Texto íntegro de los dos artículos de soporte (403 para mi cliente) y si Stats ofrece ajuste de visibilidad tras iniciar sesión.
- Texto completo de la Política de privacidad de Microsoft aplicable a Stats.
- Condiciones del endpoint comunitario de World's Edge para terceros.
- Si las cifras y nombres del juego, usados como datos en un servicio, son "Game Content" para Microsoft.
