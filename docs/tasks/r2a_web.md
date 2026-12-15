Delegado por Claude. Plan aprobado por el usuario el 2026-12-14 (bloque R2a): este encargo es el plan, implementa directamente.
Nivel: Feature. Modelo y esfuerzo: gpt-6-luna medium.

# R2a (web): carga múltiple e historial

## Objetivo
Subir varias grabaciones de una vez, iniciada por el usuario, y ver el historial local. La API ya existe: `GET /api/history` (`api/openapi.json`, `api/README.md` «Historial local») y `POST /api/uploads`. No la cambies.

## Archivos que puedes modificar
`web/app/page.tsx`, `web/app/historial/page.tsx` (nuevo), `web/app/globals.css`, `web/components/upload.tsx`, `web/components/history.tsx` (nuevo), `web/components/site-header.tsx`, `web/lib/api.ts`, `web/lib/api-types.ts` (solo con `npm run gen:api`), `web/lib/history.ts` y su prueba (nuevos, si hace falta), `web/e2e/fake-api.mjs`, `web/e2e/r2a.spec.ts` (nuevo).

## Fuera de alcance
`api/`, `src/`, dependencias, gráficos, filtros, borrado, subida automática o vigilancia de carpetas, consultas online, cambios visuales en las páginas de una partida.

## Requisitos

### Carga múltiple (`upload.tsx`)
- El selector y arrastrar admiten varios `.aoe2record`; máximo 50 por tanda, con un mensaje claro si se supera.
- Con **un** archivo, el comportamiento actual no cambia (incluida la redirección a la partida). Las pruebas de `w1.spec.ts` deben pasar sin tocarlas.
- Con varios: se suben **de uno en uno** (siguiente al terminar el anterior) con los mismos límites y tiempos de espera. Lista con el nombre y el estado de cada archivo: en cola, subiendo, analizando, listo, ya estaba, falló (con el mensaje actual de `errorMessage`). Un fallo no detiene los demás. Un archivo no válido se marca sin subirlo.
- Sin redirección al acabar: enlace «Ver análisis» por archivo y «Ver historial». Deja claro que hay que mantener la página abierta hasta que termine. Al salir se cancela lo pendiente.

### Historial (`/historial`)
- Totales de victorias, derrotas y desconocidas; partidas de la API en su orden, con paginación de 50.
- Por partida: fecha (o «Fecha desconocida»), mapa, modo, mi civilización y las rivales, resultado, rating, duración, build y número de perspectivas.
- Enlace al análisis del archivo vigente de mi perspectiva; si no hay, al primero vigente. Un archivo `outdated` no enlaza: indica que se vuelva a subir la grabación.
- Un dato ausente se muestra como «Desconocido», nunca 0 ni vacío. Respeta la evidencia como el resto de la web (componente `Metric` o su convención).
- Si no hay identidad («me» nulo), explica que se elige en la página de una partida. Estados de carga, vacío (con enlace a subir) y error (`requestMessage`).
- Utilizable en móvil sin desbordamiento horizontal de la página.

### Cabecera
- Enlace «Historial» en ambas variantes de `site-header.tsx`.
- Corrige los caracteres rotos («Navegaci?n», «Subir grabaci?n») guardando en UTF-8.

Texto en español, como la interfaz actual. Reutiliza los estilos y componentes Obsidian existentes; no es una pantalla de diseño nuevo.

## Criterios de aceptación
1. `npm run gen:api`, `typecheck`, `lint` y `test:unit` en verde.
2. `r2a.spec.ts` con API simulada: tanda de tres archivos con uno fallido y uno duplicado; historial con datos, vacío y con un archivo desactualizado; enlaces de la cabecera.
3. `w1.spec.ts` sin cambios y en verde.

Skills: ninguna.
Pruebas: lo anterior; ejecuta los e2e solo si el aislamiento lo permite y, si no, dilo.
Prohibido: commits, instalar dependencias, subagentes, leer datos privados.
Informa: cambios por archivo, pruebas ejecutadas, lo no verificado y desviaciones.
