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
- Repositorio: privado y **sin licencia**; no se añade ninguna sin aprobación. Sin licencia, compartir con un colaborador requiere acuerdo expreso entre las partes.
- Datos del juego (nombres, costes, tiempos, iconos): las reglas de contenido de Microsoft siguen sin leerse íntegras. No se versionan imágenes ni iconos del juego. La futura KB (`aoe2techtree` candidata) exige verificar licencia, procedencia y build.
- No se incorpora código de terceros copiado (Squire MIT: solo ideas; AOE2TCIdleTime sin licencia: no copiar; delta-play-replay AGPL: no usar).
- Información personal: los inventarios con rutas/IDs quedaron en `research/_local/` (ignorado); `research/replay_inventory.md` es versión sanitizada.

## aocref: procedencia y redistribución (2026-12-06; verificado)
- Paquete PyPI `aocref 2.0.42`, repositorio `SiegeEngineers/aoc-reference-data`. La API de GitHub devuelve `license: null`; el wheel instalado no incluye archivo de licencia y sus metadatos no declaran ninguna. Es una dependencia transitiva de `mgz`.
- Este repositorio **no contiene ningún archivo de aocref** (se instala con `pip` desde `requirements*.lock`). Por tanto el primer commit no redistribuye sus datos. Que el repositorio sea privado no elimina la obligación: "sin licencia" significa todos los derechos reservados por su autor.
- Restricciones que se derivan: no copiar `aocref/*.json` al repositorio ni a una KB propia; no empaquetarlo en un instalador; antes de comercializar, pedir licencia al autor o reemplazar la fuente de nombres (p. ej. la KB desde `aoe2techtree`, MIT, y datos del propio juego, sujetos a las reglas de contenido de Microsoft sin leer íntegras).
- Recursos gráficos: el repositorio no incluye imágenes ni iconos del juego.
