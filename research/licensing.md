# Licencias y propiedad intelectual (consulta: 2026-12-06). No es asesoría legal.

## Código (verificado vía GitHub API)
| Componente | Licencia | Implicación |
|---|---|---|
| aoc-mgz, mgz-fast, aoe2rec, aoe2techtree, aoe2-data-api, aoe2-apis | MIT | Uso comercial permitido con aviso de copyright/licencia |
| MnHebi/AoE2DE-AI-Replay-Analyzer, Mayor-Menino report | GPL-3.0 | No incorporar código al producto cerrado; solo leer ideas |
| construct 2.8.16 | MIT (PyPI) | OK |
| aocref 2.0.42 (datos de referencia) | **Sin licencia declarada en PyPI** | Aclarar antes de redistribuir |
| tabulate 0.10.0 | MIT según los metadatos instalados (ver actualización Fase 2C; antes figuraba sin verificar) | OK |

## Contenido del juego
Game Content Usage Rules de Microsoft (xbox.com/developers/rules; resultado de búsqueda, **texto completo no leído**): permite uso no comercial de contenido; promocionar un negocio comercial con contenido de juego requiere permiso; no usar contenido en una app vendida en tiendas; exige aviso de no afiliación y no sugerir respaldo. Datos de unidades/costes, nombres, iconos e imágenes se consideran contenido a verificar.

Las reglas de Xbox incluyen restricciones sobre ingeniería inversa de assets y monetización: su aplicación al parseo de replays y a métricas derivadas es una hipótesis jurídica pendiente. Informes: usar alias en vez de nombres/IDs y excluir el chat.

## Por escenario
| Escenario | Estado |
|---|---|
| Uso personal | Bajo riesgo: tus replays, procesamiento local |
| Beta privada con amigos | Medio: sus replays contienen nombres de rivales (datos personales); pedir consentimiento; sin iconos del juego redistribuidos |
| Publicación gratuita | Medio-alto: aviso de no afiliación, sin assets de Microsoft salvo permitido |
| Comercial / micro-SaaS | **Bloqueado hasta resolver**: permiso/licencia Microsoft para uso de contenido, ToS de cada fuente de datos, privacidad (GDPR/CCPA) de rivales |

## Condiciones previas a monetizar
1. Lectura íntegra de las reglas de Microsoft y consulta legal. 2. Producto sin assets de Microsoft (texto propio, datos numéricos con validación). 3. ToS/licencia de aoe2db, aoebuddy, aoestats, backend de World's Edge. 4. Política de privacidad y borrado. 5. Atribución MIT. Que otros cobren no es autorización.

## Actualización Fase 2C (2026-12-06; metadatos instalados en `.venv`, no asesoría legal)
- Dependencias directas: mgz 1.8.51 y construct 2.8.16 MIT · tabulate 0.10.0 **MIT** (los metadatos instalados ya lo declaran) · streamlit 1.68.0 Apache-2.0 · pandas, numpy, altair: BSD · **aocref 2.0.42: sin licencia declarada** (se instala vía pip; no se redistribuye; aclararlo antes de empaquetar o publicar).
- Transitivas destacables: certifi 2026.11.20 (MPL-2.0, sin modificar); pillow, protobuf y otras con licencias permisivas. Ninguna AGPL/GPL detectada en la lista instalada (revisión de metadatos, no de texto de licencia).
- Repositorio: **público desde el 2026-12-14 y sin licencia**; no se añade ninguna sin aprobación. GitHub permite verlo y bifurcarlo, sin conceder otros derechos; para colaborar sigue haciendo falta un acuerdo expreso entre las partes. No incluye grabaciones, catálogos ni assets del juego.
- Datos del juego (nombres, costes, tiempos, iconos): las reglas de contenido de Microsoft siguen sin leerse íntegras. No se versionan imágenes ni iconos del juego. La futura KB (`aoe2techtree` candidata) exige verificar licencia, procedencia y build.
- No se incorpora código de terceros copiado (Squire MIT: solo ideas; AOE2TCIdleTime sin licencia: no copiar; delta-play-replay AGPL: no usar).
- Información personal: los inventarios con rutas/IDs quedaron en `research/_local/` (ignorado); `research/replay_inventory.md` es versión sanitizada.

## aocref: procedencia y redistribución (2026-12-06; verificado)
- Paquete PyPI `aocref 2.0.42`, repositorio `SiegeEngineers/aoc-reference-data`. La API de GitHub devuelve `license: null`; el wheel instalado no incluye archivo de licencia y sus metadatos no declaran ninguna. Es una dependencia transitiva de `mgz`.
- Este repositorio **no contiene ningún archivo de aocref** (se instala con `pip` desde `requirements*.lock`). Por tanto el primer commit no redistribuye sus datos. Que el repositorio sea privado no elimina la obligación: "sin licencia" significa todos los derechos reservados por su autor.
- Restricciones que se derivan: no copiar `aocref/*.json` al repositorio ni a una KB propia; no empaquetarlo en un instalador; antes de comercializar, pedir licencia al autor o reemplazar la fuente de nombres (p. ej. la KB desde `aoe2techtree`, MIT, y datos del propio juego, sujetos a las reglas de contenido de Microsoft sin leer íntegras).
- Recursos gráficos: el repositorio no incluye imágenes ni iconos del juego.

## Iconos de aoe2techtree y Game Content Usage Rules (Fase 2G, 2026-12-06; no es asesoría legal)
**Fuente:** `SiegeEngineers/aoe2techtree`, commit `e56728e76b7d08301fba7b18d5f16bc8554c109a` (2026-10-27, "Implement DE Update 188329").
- **Código:** MIT (API de GitHub y `LICENSE`). **La MIT no cubre las imágenes**: `img/README` dice "Game Icons © Hidden Path Entertainment, Forgotten Empires, SkyBox Labs, Ensemble Studios", y el README del repositorio declara que está creado bajo las reglas de Microsoft, con aviso de no afiliación.
- **Procedencia de las imágenes:** `scripts/generateBuildingTechUnitImages.py` convierte texturas DDS de la instalación del juego (`widgetui/textures/ingame`) a PNG. Es decir, son derivados de archivos del juego producidos por terceros. Nosotros **no extraemos nada del juego** ni de su ejecutable; solo descargamos esos PNG ya publicados.
- **Reglas de Microsoft** (https://www.xbox.com/en-us/developers/rules; página con fecha "Last Updated: January 2015"; leída íntegra por un agente de lectura web, cita resumida, sin verificar contra una segunda copia):
  - Concede una licencia "personal, non-exclusive, non-sublicenseable, non-transferable, revocable, limited" para usar "Game Content" (metraje, capturas, música "y otros elementos de nuestros juegos") "strictly for your personal, noncommercial use". Revocable en cualquier momento.
  - Prohíbe vender o ganar dinero con el "Item" (incluida publicidad), usar Game Content en una app de pago en tiendas y, para promover un negocio comercial, exige permiso. Una app gratuita no puede cobrar ni llevar publicidad.
  - Prohíbe "reverse engineer our games to access the assets". No menciona iconos ni herramientas/overlays explícitamente, por lo que **su aplicación a esta herramienta es una interpretación nuestra, no una autorización expresa**.
  - No usar logotipos de Microsoft como parte del logo del "Item"; el uso referencial del nombre del juego es aceptable si no sugiere respaldo.
  - Si se comparte el "Item": aviso "[Juego] © Microsoft Corporation. [Título] was created under Microsoft's 'Game Content Usage Rules' using assets from [Juego], and it is not endorsed by or affiliated with Microsoft." más enlace a las reglas.
- **Decisión y condiciones (prototipo personal, no comercial):** se permite el importador porque el uso es local, personal y sin ánimo comercial, y no extraemos archivos del juego. Es **una interpretación razonable, no una garantía**: no está resuelto si Microsoft considera "Game Content" los PNG derivados que publica un tercero, ni si el origen de esos PNG cumple la regla de ingeniería inversa.
  - Los iconos se guardan solo en `assets/` (ignorado por Git, nunca versionados ni redistribuidos); cada persona los importa por sí misma (`scripts/import_assets.py --accept-personal-use`).
  - Se escribe `assets/ATTRIBUTION.txt` y la app muestra un aviso de no afiliación cuando hay iconos.
  - No se usa el logotipo de Age of Empires como logo del producto (el nombre "RTS Performance Lab" no incluye el nombre del juego).
  - Un colaborador que ejecute el importador lo hace para su uso personal; compartir la carpeta `assets/` o ponerla en el repositorio queda fuera de lo permitido.
- **Comercialización: no cubierta.** Las reglas exigen permiso para promover un negocio con Game Content y prohíben cobrar o monetizar con él. Antes de cualquier uso comercial habría que sustituir los iconos por arte propio o licenciado, o pedir permiso a Microsoft.
- **Riesgo residual:** la licencia es revocable y la página puede haber cambiado desde su fecha; la procedencia de los PNG no es nuestra y no está verificada por nosotros.

## Datos numéricos y textos de aoe2techtree (Fase 3A, 2026-12-08; no es asesoría legal)
- `data/data.json`, árboles y cadenas se generan desde el DAT y los recursos de una instalación del juego (`scripts/generateDataFiles.py`). La MIT del repositorio no puede conceder derechos que su autor no tiene sobre ese contenido.
- Mismo criterio que con los iconos: uso local, personal y no comercial; **no** se versionan ni redistribuyen. En el repositorio solo entrarían código propio, un manifiesto (commit y hashes) y correcciones de autoría propia (alias, mapeos).
- Los textos de bonos son redacción del juego: no copiarlos al repositorio; los modificadores curados se expresan como datos propios.
- Sin resolver: si los datos derivados por terceros son "Game Content" a efectos de las reglas, y la situación de `aocref` (sin licencia).

## Lectura del DAT y herramientas distribuidas con el juego (CI-1b, 2026-12-15; no es asesoría legal)
- **Qué se comprobó:** la carpeta de herramientas de la instalación incluye Advanced Genie Editor (AGE, GPLv3) y genieutils en C++ (LGPLv3), con sus licencias, sus notas y su código fuente. Las notas oficiales del juego mencionan actualizaciones de AGE y remiten a sus ayudas. Es un antecedente de que el flujo de modding de datos con estas herramientas es conocido y soportado por los editores del juego.
- **Qué no dice:** el EULA publicado de Age of Empires no contiene cláusulas sobre ingeniería inversa, extracción, mods ni uso de datos derivados, y remite a los Términos de Servicios de Microsoft y a los de la plataforma de compra (no revisados aquí). Las reglas de contenido de Microsoft siguen prohibiendo la ingeniería inversa «para acceder a los assets». Ninguna fuente autoriza expresamente leer el DAT para un análisis externo ni un uso comercial.
- **Exportación:** AGE edita archivos de datos con una interfaz gráfica. Ni sus notas locales ni la página pública documentan exportación o consulta por línea de comandos de efectos, clases de armadura o modificadores; sí documentan una opción que escribe la versión de DAT soportada. Por tanto no sustituye a un lector del DAT.
- **Decisión:** la lectura del DAT con `genieutils-py` (reimplementación del mismo formato) sigue sin ejecutarse. Si se autorizara, sería local, en solo lectura, para uso personal y no comercial, con lo derivado fuera de Git; no cubre un uso comercial.
