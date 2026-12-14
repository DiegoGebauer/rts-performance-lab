# Comprobaciones pendientes del Product Owner

2026-12-13. En el orden en que desbloquean decisiones. Cada una remite a su protocolo; aquí solo está lo que cambia. Las grabaciones no se envían ni se suben: bastan tus notas y los informes, que no llevan nombres.

**Antes de empezar:** elige las 3 partidas de E2 y **no abras ningún informe suyo**. E1 usa otra partida.

| Orden | Qué | Tiempo | Desbloquea | Protocolo |
|---|---|---|---|---|
| 1 | E1: comprobación en 68.9 | 30 min | Mapa, destinos y contacto en el producto | Abajo |
| 2 | E2: etiquetado a ciegas de 3 partidas | 3 × 30 min | Llamar «útiles» a las 5 sugerencias | [tactical_labeling.md](tactical_labeling.md) |
| 3 | P1-B: cancelaciones | 6 min | Producción y máximo ordenado en 68.9 | [p1_protocolo.md](p1_protocolo.md) §3 |
| 4 | P1-C: rechazos | 4 min | Cuánto fiarse de las unidades estimadas | §4 |
| 5 | P1-D: housed | 4 min | Capacidad de población | §5 |

## E1: comprobación en 68.9
Una partida propia ya terminada que no sea de E2. Sirve la de 35:18, que además permite revisar el `SPECIAL`.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\tactical_report.py "<grabación>" `
  --catalog data\knowledge\_staging\188329\aoe2techtree-e56728e76b7d-s4-6a4e18228e02 --html data\reports\e1_tactico.html
.\.venv\Scripts\python.exe -X utf8 scripts\spatial_report.py "<grabación>" --html data\reports\e1_mapa.html
.\.venv\Scripts\python.exe -X utf8 scripts\game_state_report.py "<grabación>" `
  --catalog data\knowledge\_staging\188329\aoe2techtree-e56728e76b7d-s4-6a4e18228e02 --html data\reports\e1_estado.html
.\.venv\Scripts\python.exe -X utf8 scripts\p1_diagnose.py "<grabación>" --out data\reports\e1_diagnose.md
```

Anota sí o no, fijado antes de mirar:

| Id | Comprobación | Pasa si |
|---|---|---|
| E1.1 | «Formatos no reconocidos» en el informe táctico | ninguno |
| E1.2 | `SPECIAL` en la sección de formatos del diagnóstico | ya no aparece; si aparece, copia esa sección |
| E1.3 | Centros iniciales y recursos principales frente al replay al minuto 0 | coinciden |
| E1.4 | Las 5 sugerencias: abre el replay en cada una | en al menos 4 hay combate o ataque en los 30 s siguientes |
| E1.5 | Tres producciones del Gantt: ¿ese edificio? | las 3 |
| E1.6 | Capacidad estimada a los 10 y 20 min frente al juego | difiere 10 como mucho |

Desde PI-1, E1.3 puede mirarse también en la web: arranca la API con `RTSLAB_WEB_EXPERIMENTAL=1`, sube la partida y abre «Match map» en Match Review, con el deslizador en 00:00.

```powershell
$env:RTSLAB_WEB_EXPERIMENTAL = "1"; .\run_web.bat
```

Si la API ya estaba abierta, cierra antes su ventana: el modo se lee al arrancar. Una partida subida antes de los motores pide volver a subirla.

E1 es una **comprobación funcional**: una partida no mide precisión. Si E1.4 falla, no se activa nada y se investiga.

## E2
Sin cambios respecto al protocolo. Si la partida es en Nomad, anótalo: es la primera vez que el laboratorio la admite.

## Entrega
Las tablas rellenas y, si algo falla, el informe correspondiente. Si hace falta abrir una grabación, autoriza **ese archivo** por su nombre.
