# Housed time: viabilidad (investigación acotada, 2026-12-06; sin implementación)

Base: una partida independiente de validación + 10 de desarrollo. El housed total observado por el usuario se conserva solo en local (`research/_local/`).

## Qué dicen los datos actuales
| Elemento | Clase | Evidencia / límite |
|---|---|---|
| Órdenes de construcción de casas (instante, posición, constructores = `object_ids`) | 1 observado | 16 casas ordenadas en la partida nueva. Orden != casa terminada |
| Órdenes de producción (`DE_QUEUE`: unidad, cantidad, TC) | 1 observado | Orden != unidad creada |
| Casas terminadas / capacidad poblacional | 3 estimable | Requiere tiempo de construcción (depende de nº de constructores que permanezcan) y fuentes de capacidad (TC, otras): constantes sin verificar en este proyecto |
| Población efectiva | 4 depende del motor | Bajas, órdenes rechazadas o canceladas no son observables; aldeanos iniciales y producción real tampoco |
| Intervalos de housed | 4 / 5 | No hay mensaje en el chat ni evento de bloqueo en los comandos (buscado `house`/`population` en el chat: 0 resultados) |
| Órdenes rechazadas o bloqueadas | 5 no verificado | No sabemos si el juego registra comandos rechazados; la "cola fantasma" (0–1736 s en 20 jugadores) sugiere que sí, pero no distingue el motivo (recursos, población, cancelación) |

## Contraste con los datos (partida nueva)
Proxy "capacidad nominal = 5 + 5 x casas ordenadas" frente a unidades ordenadas acumuladas (+3 iniciales): hacia el minuto 26-28 las unidades ordenadas (76-91) **superan** la capacidad nominal (70-75). La población no puede exceder la capacidad, así que el proxy falla: faltan fuentes de capacidad o sobran unidades (bajas, órdenes no ejecutadas). Conclusión: **el housed no es reconstruible solo con órdenes**.

## Efecto del housed en el idle TC actual
Nuestro idle es **tiempo sin cola** (modelo de cola con duraciones nominales). Un TC bloqueado por población con cola no vacía cuenta como ocupado, aunque no produzca. Efectos:
1. **Subestimación** si el valor observado cuenta "TC sin producir": el housed añade idle observado que el modelo no ve.
2. **Desfase posterior**: cada bloqueo retrasa en la realidad la finalización de la cola; el modelo cree que la cola termina antes y puede generar huecos o tramos finales de más.
3. Con varios TC en housed a la vez, el idle observado se acumula por TC (hasta ~2 x 86 s en esta partida).
Evidencia compatible, no concluyente: en Feudal el modelo arrastra una cola de mediana 94 s (máx. 203 s) en el TC principal mientras el valor observado es 64 s de idle; el error total (102,5 s) es del orden del housed observado (86 s) y no se demostró causalidad. Alternativas igual de plausibles: órdenes no ejecutadas, otra definición de idle en la herramienta usada.

## Para decidir antes de implementar (preguntas al usuario)
1. ¿El idle TC observado procede del juego o de CaptureAge, y cuenta TC bloqueado por población como idle?
2. ¿Puedes anotar los intervalos de housed (inicio-fin) de esta partida? Permitiría contrastar si el error de Feudal coincide con ellos.
3. Una implementación mínima sería estimar capacidad por órdenes de casa + constantes, marcada como `estimated` con intervalo, y reportar el housed solo como "posible bloqueo" hasta validarlo.
