# SAGE S2a: descarga de las 10 grabaciones y comprobación del parser (2026-12-09)

Autorizado por el usuario con la condición de comprobar antes las condiciones de uso. Complementa `research/sage_s0_s1.md`.

## 1. Condiciones comprobadas (uso experimental local)
| Fuente | Qué establece | ¿Permite este uso? |
|---|---|---|
| Ficha del dataset (Hugging Face) | Público, sin acceso restringido (`gated: false`); licencia `cc0-1.0` para las partes no textuales; los `.aoe2record` siguen las reglas de Microsoft | Sí para descarga pública; los `.aoe2record` quedan sujetos a las reglas de Microsoft |
| Game Content Usage Rules | Licencia "personal, noncommercial", revocable; no concede uso comercial | **Sí** para uso personal, local, no comercial y sin redistribución. **No** habilita usarlos en el producto |
| Microsoft Developer Agreement ("MDSA", enlazado por los autores; cuerpo fechado junio de 2018) | Obliga a quien usa los servicios/APIs de Microsoft; contiene reglas de copia y de borrado de datos personales obtenidos mediante los servicios. **No dice** que se aplique a quien solo tiene archivos obtenidos de un tercero | Inferencia mía: no nos vincula, porque no usamos esas APIs. Si se quisiera uso comercial, hay que consultarlo |
| Privacidad | `may2026` está anonimizado (alias, `profileId` y UUID a cero) | Sí; no se almacenan ni se muestran nombres |
| Permisos de los autores (CaptureAge escrito, Microsoft verbal) | Afirmaciones de los autores | **No se extienden a nosotros**; no se usan como base |

**Conclusión:** sin bloqueo para descargar las diez grabaciones y usarlas localmente para validar. **Siguen sin resolverse** (y no se usan) el uso comercial, la redistribución y la inclusión en el producto. No es asesoría legal.

## 2. Procedencia y conservación
- Fuente: `Siewart/sage` (Hugging Face), subconjunto `may2026`, revisión fijada `4a5f43317d1afec1e49a0c6950cf10b09abc0f58`. Descarga el 2026-12-09, solo las diez `.aoe2record` (31,7 MB). **No** se descargaron exports, `.caderec` ni el dataset.
- Cada tamaño y SHA-256 coincide con el `oid` LFS que publica Hugging Face (10/10).
- Ubicación: `data/external/sage/aoe2rec/` (ignorada por Git, separada de `data/raw` y `data/app` del producto), con `manifest.json` (procedencia, URL, revisión, hash, fecha). Los archivos se tratan como no confiables: se leen solo con `python -I`, en procesos con tiempo máximo.

| # | Prefijo | Tamaño (B) | SHA-256 (16 primeros) |
|---|---|---|---|
| 1 | 02314 | 2.267.267 | `b231cfd8eade5410` |
| 2 | 00804 | 2.649.875 | `9071fa2e38d97351` |
| 3 | 02117 | 2.890.828 | `b9b5d2987dfb8e8a` |
| 4 | 02684 | 3.151.994 | `b365c7732eb9f4bd` |
| 5 | 01864 | 3.302.501 | `e092d031599fcb36` |
| 6 | 02280 | 4.401.917 | `5d502bbc69a023ae` |
| 7 | 01892 | 2.632.985 | `34e817265f6f3f30` |
| 8 | 01328 | 3.392.185 | `1deb9c00a3bdf04d` |
| 9 | 01509 | 3.240.262 | `6b60f9c33efcaa2c` |
| 10 | 02298 | 3.804.990 | `dfaf4baf33c1ddbb` |

## 3. Cabeceras, build y compatibilidad con el parser (código de E1; solo lectura)
**Cabecera (10/10):** se lee; versión de juego `VER 9.4`; **formato de guardado 67.2** (el nuestro validado es 68.9); **build 175278** (coincide con lo que declara SAGE; nuestro catálogo es 188329).

| Comprobación | Resultado |
|---|---|
| Cabecera interpretable y cuerpo leído hasta el final | **10/10** (`header_ok` y `parse_complete`) |
| Postgame leído y duración coincidente (`end_confirmed`) | **9/10**. La #6 (02280, 28,1 min) **no trae postgame**: E1 la clasifica `awaiting_end`, y su modo queda `desconocido` |
| Modo inferido | 9/10 `ranked_1v1` (los leaderboards del postgame se leen bajo el formato 67.2); la #6 `desconocido` |
| Jugadores | 2 en todas; civilización y mapa `version_no_validada` (la cabecera no está validada para 67.2: **no se inventan**) |
| `game_build` en `meta` | `None`: el motor solo lo rellena para formatos validados |
| Comandos | 1.631–4.006 por partida; los tipos dominantes son los mismos (`MOVE`, `ORDER`, `GATHER_POINT`, `DE_QUEUE`) |
| `compute()` | Termina sin error en 10/10 |
| **`age_ups`** | **(corregido en S2b: causa = anonimización del chat, no el build)** **0 filas en 10/10**: la llegada a cada edad sale de mensajes de chat en inglés ("advanced to the Feudal Age.") y en estas grabaciones **no aparecen** (en su lugar hay tokens codificados). Por eso el `idle_tc` se calcula sin particiones por edad: **fallo silencioso** |

**Lectura de los resultados:**
1. **El criterio de parada del PoC no se activa:** el cuerpo se lee en las diez. Se puede seguir con S2b (exports de 60 s) y S3/S4.
2. **La detección de edades por chat es dependiente del build/idioma** y falla sin avisar en 175278. Es un hallazgo directo para E5 (matriz de compatibilidad): el motor debe declarar "llegada a edad: no disponible" en vez de seguir calculando. Esta es la métrica que SAGE puede aportar con referencia exacta (`techStatus`, `currentAge`).
3. **Una grabación real de 28 min sin postgame** confirma que `awaiting_end` no es solo teórico (causa desconocida; puede ser cierre anómalo del juego o del dataset).
4. No se modificó el parser, el catálogo ni los datos del producto.

## 4. Límites
- Que `compute()` no falle **no** valida sus cifras en 175278: ni el catálogo ni la cabecera están validados para ese build.
- Diez partidas de un solo mapa y modo; no representan al resto.
- No se ha comparado todavía con el estado de SAGE (exports): eso es S2b/S4.

## 5. Siguiente paso propuesto (espera autorización)
S2b: descargar los exports de 60 s de las diez (≈ 20 MB, ambos formatos; bastaría uno) para la referencia de edades, población y recursos; y decidir después los de 1 s de 2–3 partidas (idle TC y `amount`).
