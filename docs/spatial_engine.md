# Motor espacial experimental

`rtslab.analysis.spatial.analyze(orders, *, players, duel, town_centers=None)` es una función pura. Recibe los números de jugador, la confirmación de duelo y órdenes de inversión `building` o `tech` con `id`, `player`, `t_ms` y `seq` único. Las órdenes BUILD pueden tener `x` e `y`. El mapa opcional de TC iniciales relaciona cada jugador con sus coordenadas. Las componentes ausentes o inválidas salen como `null`.

La salida serializable incluye `status`, `reason`, `algorithm_version`, `thresholds`, `bases`, `rows` y `summary`. `bases.players` contiene por jugador la posición de cabecera, la estimada, la usada y la distancia entre cabecera y estimación. `bases.source` usa la cabecera cuando ambos jugadores tienen coordenadas válidas. En los demás casos usa el estimador para los dos. Sin duelo o sin BUILD el análisis queda `unavailable`. Con BUILD y bases insuficientes queda `ok` con `reason=base_unknown`. Cada fila BUILD lleva `evidence=estimated`.

- La base estimada es la mediana por eje de al menos tres órdenes de casa o edificios de apoyo económico distintos. Solo entran órdenes anteriores al tiempo del último clic a Feudal, o de toda la partida si no hubo clic. `used_for_base` marca las órdenes que contribuyeron a una estimación, incluso cuando se usa la cabecera.
- La razón entre la distancia propia y la suma de ambas distancias determina `home` por debajo de 0,4, `forward` por encima de 0,6 e `intermediate` entre ambos límites, incluidos. Una torre o castillo `home` recibe la etiqueta `defensive` si tiene una orden económica propia previa a diez casillas o menos. El orden temporal usa `(t_ms, seq)`. El empate de proximidad se resuelve con la primera orden.
- Las repeticiones con igual jugador, edificio y posición conservan su fila y referencian la primera orden mediante `repeat_of_seq`. La cobertura incluye las repeticiones. Los recuentos y la señal usan órdenes distintas. `potential_pressure` cuenta torres y castillos próximos a una orden económica rival anterior.
- La señal `compatible` requiere una torre y otra construcción `forward` distintas antes del último clic a Castle en orden temporal, o durante toda la partida si no hubo clic. `seqs` contiene las dos órdenes que sostienen la señal. Sin ambas bases, o si falta la coordenada de alguna torre de esa ventana y no se alcanza `compatible`, la señal es `unknown`. En los demás casos es `not_observed`.

`rtslab.ingest.start_positions.read(path)` explora la cabecera descomprimida en modo de solo lectura. Devuelve `status`, `reason`, `save_version`, `validation` y `positions`. Requiere exactamente una posición distinta y plausible de TC por jugador. La evidencia de referencia para `sage_67_2` es la coincidencia de 20 de 20 jugadores en las muestras públicas de Claude. En 68.9 el lector sigue `unverified`.

`scripts/spatial_report.py <grabación> [--all] [--json f] [--svg f]` genera el informe de un replay utilizable con cierre confirmado. La orientación del SVG frente al minimapa sigue sin verificar. `scripts/validate_spatial_sage.py --out <json> [--sage-dir d]` empareja las BUILD por tiempo, jugador e ID y compara las posiciones iniciales y zonas contra SAGE. El corte primario excluye las filas que contribuyeron a la base estimada. La matriz de confusión usa las zonas de referencia en las filas y las estimadas en las columnas. El acuerdo exige una zona de referencia `home` o `forward` y una zona estimada conocida. Las salidas de ambos scripts se crean fuera del repositorio o en `data/`.

El PoC interpreta órdenes emitidas y su proximidad geométrica. Quedan fuera la finalización de edificios, daño, bajas, alcance, recursos del mapa e intención. Los umbrales v1 son hipótesis fijadas antes de la validación.

## Estado y uso

**Experimental.** No está conectado a la API, la web, Strategy ni el Coach, y no se conectará hasta que el Product Owner compruebe la coherencia espacial en el build 188329. Resultados de validación: `research/spatial_intelligence_feasibility.md` §12. Una coordenada fuera de `[0, 100000]` se trata como ausente.

Desde la raíz del repositorio, con la grabación propia (solo se lee) y una salida nueva fuera del repositorio:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\spatial_report.py <grabación.aoe2record> --svg <carpeta-fuera-del-repo>\mapa.svg
```

`--all` lista también casas, granjas y campamentos. Los scripts de validación contra SAGE son `scripts/validate_spatial_sage.py` y `scripts/probe_sync_sage.py`; solo leen las muestras públicas.
