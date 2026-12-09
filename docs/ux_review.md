# Revisión del frontend desde la perspectiva del jugador (diagnóstico del 2026-12-08; el plan vigente está en `ui_design_system.md`)

Método: Playwright en localhost sobre los datos reales en modo lectura (huella de resultados idéntica antes y después), con una 1v1 de 40 min y la 4v4. Capturas locales e ignoradas por Git en `.playwright-cli/fase3c/`.

## Utilidad por sección
| Sección | Utilidad hoy | Problema principal |
|---|---|---|
| Resumen | Alta | 7 tarjetas y, debajo, 8 hallazgos que repiten 7 de ellas |
| Economía | Media | Idle TC engañoso; tabla que repite el gráfico |
| Militar | Media-baja, con el mayor potencial | Tabla que suma jugadores; sin tiempo ni edad |
| Build order | Alta en 1v1 | Columnas cortadas, dos scrolls independientes |
| Timeline | Media | La producción militar son puntos sin icono |
| Actividad | Baja | Cifra sin acción posible para el jugador |
| Historial | Media | Eje temporal invertido; botón de abrir lejos del selector |
| Team Games | Baja-media | Ocho series a la vez; solo Build order permite elegir |

## Hallazgos

### Veracidad
1. **Idle TC no es lo que parece.** "1686 s" en una partida de 2390 s es la suma de 4 centros urbanos, sin decirlo. Además, `idle_tc` aplica `amount` a cada TC de una orden colectiva (supuesto sin verificar): en la 1v1 revisada, un jugador tiene 1 orden multi-TC y el otro 62. La comparación entre ambos (1686 frente a 159) puede reflejar **cómo seleccionan los TC**, no cuánto los dejan parados.
2. **Cantidades militares.** El 52 % de las órdenes militares de las 14 partidas (603 de 1155) usan varios edificios, y la vista suma `amount` como total, la lectura opuesta a la de idle TC. Backlog #14 afecta a lo que ya se muestra.
3. La tabla de Militar suma las unidades de todos los jugadores (también en 1v1).
4. Mercado omite a quien tiene 0 operaciones: un cero observado parece un dato ausente.
5. Actividad dibuja el último minuto, incompleto, como una caída.
6. Historial ordena el eje de fechas de nuevo a antiguo y mezcla la 4v4 con las 1v1.

### Navegación y filtros
7. El selector de partida solo muestra fecha y duración: no se sabe qué partida es.
8. A 1280×720 las últimas secciones quedan fuera de la pantalla; arriba hay dos botones de ingesta y un nombre de archivo.
9. Los filtros de Edad y Tipo aparecen cortados ("Cast…", "Construc…").
10. En Team Games no hay un participante elegido que valga para toda la app. "Jugador 5" no dice nada sin la civ.
11. En Historial no se abre una partida desde la fila.

### Gráficos, espacio y texto
12. Con 8 jugadores, barras, líneas y carriles no se leen.
13. Militar y Economía ocupan más de dos pantallas, en parte por tablas redundantes y listas con scroll propio.
14. Los iconos se usan bien en cabeceras y Build order, pero el gráfico militar no los tiene y por eso existe una tabla aparte. En Mercado, los cuatro iconos de recursos no informan de nada.
15. Texto interno a la vista: `ranked_1v1 · ranked`, `t_ms`, `data/raw`, `Choose options`, botón "Deploy".
16. `observado` y `estimado` solo se marcan en Resumen y con un aviso en Economía; `reconstruido` se define en la barra lateral y no se usa.

## Propuesta incremental
Todo sale de datos ya guardados: sin cambiar `events/`, `metrics/` ni el esquema, y sin esperar al motor de inversión.

| # | Incremento | Contenido | Tamaño |
|---|---|---|---|
| 1 | **Que no engañe** | Quitar la suma mezclada; rotular Idle TC como TC-segundos de N TCs y no compararlo cuando haya órdenes multi-TC; avisar de la lectura de `amount`; ceros de mercado; minuto parcial; orden del Historial | Pequeño |
| 2 | **Saber qué miro** | Selector "fecha · civs · resultado · duración"; secciones arriba; participante global en Team Games ("Tú" por defecto, comparar hasta 3, el resto atenuado); etiquetas "Britons (J5)" | Pequeño-medio |
| 3 | **Militar** | Timeline militar con iconos; composición pedida por edad y participante; mejoras como matriz | Medio |
| 4 | **Comparación 1v1** | Resumen en un solo panel enfrentado que sustituye tarjetas y hallazgos, con la composición de ambos | Medio |
| 5 | **Limpieza** | Build order sin `t_ms` ni doble scroll; filtros como botones (`st.pills`); abrir desde la fila; balance por civ en Historial; Actividad pasa a bloque plegado; textos y barra de Streamlit | Pequeño |

Cuando llegue el motor de inversión (3C), sus vistas entran en la sección Militar del incremento 3.

### Timeline militar (elemento central)
```
              Oscura          Feudal                 Castillos               Imperial
Tú     ──────|──────── [⚔×3] [🏹×4] ───|── [⚔×6] [🛞×2] ───────────|── ...
       mejoras            ▫ Man-at-Arms      ▫ Fletching   ▫ Bodkin
       ───────────────────────────── minuto ───────────────────────────────
Rival  mejoras         ▫ Man-at-Arms      ▫ Fletching
       ──────|──── [⚔×3] ──────|── [🏹×8] ...
```
Iconos reales de unidad y tecnología (en el boceto, símbolos). Órdenes agrupadas en tramos de 30 s con contador; las bandas de edad son las llegadas observadas de cada jugador; al pasar el cursor, tiempos originales. En 1v1 los dos carriles se enfrentan sobre el mismo eje; en 4v4 solo los participantes elegidos.

### Composición por edad
```
            Oscura        Feudal              Castillos             Imperial
Tú          sin órdenes   ⚔ 12   🛡 4          ⚔ 20  🛞 6            no alcanzada
Rival       sin órdenes   ⚔ 5    🏹 8          🪓 21  🏹 6            🪓 3
```
La edad es la vigente al emitir la orden (reconstruido). "sin órdenes" y "no alcanzada" son cosas distintas. Las unidades se nombran por la línea base que registra el juego.

### Marcas de evidencia
Una sola etiqueta junto al título de cada gráfico (`observado` · `reconstruido` · `estimado`), trazo discontinuo para lo estimado, y "desconocido" con su motivo en lugar de 0.

## Lo que sigue sin ser posible
Unidades completadas, bajas, ejército vivo, gasto efectivo y equipos. Ninguna propuesta los simula.
