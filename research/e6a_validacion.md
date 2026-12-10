# E6a: validación de Idle TC v2 frente a SAGE (2026-12-10)

Comparación local hecha por Claude. Codex no accedió a SAGE ni a grabaciones. Método idéntico a S2c (`research/sage_s2c.md` §2): la verdad es la cola vacía de cada TC en el export de 1 s, ignorando huecos < 2 s, con las llegadas de edad de `players.currentAge`. El estimador se ejecuta sin modificar sobre cada `.aoe2record` de SAGE: v1 desde la rama de fase y v2 desde `codex/k1-e6a`. La v1 reproduce las cifras de S2c (diferencias de 0,1 s por redondeo).

**Alcance:** 3 partidas, 6 jugadores, build 175278, Arabia 1v1, ELO 2100–2300. Es un **objetivo experimental**, no una evaluación independiente: estas partidas ya se usaron para diagnosticar la causa.

## Por jugador (TC-segundos; error = estimado − verdad)
| Partida:jugador | Civ (aocref) | TC | Órdenes multi-TC | Ambiguas (`amount > 1`) | Verdad | v1 | Error v1 | v2 | Error v2 |
|---|---|---|---|---|---|---|---|---|---|
| 01328:1 | Tupi | 1 | 0 | 0 | 148,0 | 7,3 | −140,7 | 7,3 | −140,7 |
| 01328:2 | Wei | 3 | 92 | 0 | 88,4 | 9,9 | −78,5 | 9,9 | −78,5 |
| 02280:1 | Italians | 3 | 33 | 2 | 297,7 | 5,0 | −292,7 | 167,9 | −129,8 |
| 02280:2 | Portuguese | 2 | 9 | 0 | 28,0 | 19,3 | −8,7 | 19,3 | −8,7 |
| 01864:1 | Berbers | 2 | 12 | 0 | 387,1 | 58,3 | −328,8 | 337,5 | −49,6 |
| 01864:2 | Franks | 3 | 39 | 0 | 52,4 | 0,0 | −52,4 | 0,0 | −52,4 |
| **MAE** | | | | | | | **150,3** | | **76,6** |

Criterios: MAE ≤ 90 s ✔ (76,6). Ningún jugador empeora ✔ (4 sin cambio, 2 mejoran 163 y 279 s). La variante `per_building` de v2 reproduce **exactamente** la v1 en los 6 jugadores.

## Por edad
| Jugador | Edad | Verdad | Error v1 | Error v2 |
|---|---|---|---|---|
| 02280:1 | Dark | 7,0 | −2,0 | −2,0 |
| 02280:1 | Feudal | 20,1 | −20,1 | −20,1 |
| 02280:1 | Castle | 270,6 | −270,6 | −107,7 |
| 01864:1 | Feudal | 3,0 | +0,1 | +0,1 |
| 01864:1 | Castle | 384,1 | −328,9 | −49,7 |
| 01328:1 | Castle | 144,0 | −136,7 | −136,7 |
| 01328:2 | Castle | 88,4 | −78,5 | −78,5 |
| 02280:2 | Feudal / Castle | 19,0 / 9,0 | −2,5 / −6,2 | −2,5 / −6,2 |
| 01864:2 | Feudal / Castle | 4,0 / 48,4 | −4,0 / −48,4 | −4,0 / −48,4 |

## Lectura
- La corrección elimina la causa 1 (`amount` aplicado a cada TC) donde actúa: jugadores con TC que realmente se quedaban sin cola mientras el modelo los creía ocupados.
- **Sigue subestimando en 6/6.** La causa 2 (órdenes que no se convierten en producción: 56–94 %) no está modelada. El caso de un solo TC (−140,7 s) lo muestra: ahí no influye el reparto.
- Wei (92 órdenes multi-TC) y Franks (39) no cambian. Es coherente con colas que no llegan a vaciarse: quitar 25 s a un TC que recibe otra orden antes de vaciarse no crea hueco. El reparto proporcional de S2c, que asigna fracciones a todos los TC, sí los movía unos segundos; «la cola que termina antes» no.
- Civs con bonificación de producción del TC: ninguna en la muestra. Solo lo cubre la prueba sintética de E6a (el modelo las ignora y lo declara).

## Pendiente
- Equivalencia en el build 188329: P1 (partida de control).
- Observaciones manuales propias (2 + 1 partidas): recalcular sobre esas grabaciones requiere autorización expresa. Hasta entonces se conservan como referencia de la v1 (MAE 4,5 s en desarrollo; 34,2 s/edad en la independiente).
- Caso límite: una orden repartida con `amount = 0` no mueve la cola en v2 (la v1 sí). Es inválido y no aparece en la muestra.

Reproducción: `scripts/validate_idle_tc_sage.py --out <salida.json> 01328 02280 01864` (v2) y, con `--src` apuntando al `src/` de `edd74e2`, la v1. El 2026-12-10 reprodujo exactamente las dos filas de MAE (150,3 y 76,6). Datos: `data/external/sage/` (revisión `4a5f4331`), fuera de Git; el script no descarga nada.
