# Configuración de catálogo por motor (opción A)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-14: este encargo es el plan, implementa directamente.
Nivel: Feature (API). Modelo y esfuerzo: `gpt-6.2-sol` medium.

## Objetivo
Implementar la opción A de `docs/research/external_technology_review.md` §5, **sin activar el esquema 4**: cada motor tiene su propia configuración de catálogo.

| Motor (`engine`) | Con un catálogo de esquema 4 activo |
|---|---|
| `spatial` | lo usa |
| `production` (Game State) | lo usa |
| `tactical` | no lo usa nunca: es la configuración evaluada en su benchmark (`tactical.review_suggestions: False`) |

## Archivos que puedes modificar
`api/catalogs.py`, `api/engine_child.py`, `api/repo.py`, `api/engine_views.py`, `api/capabilities.py`, `api/tests/`, `api/README.md`.

## Fuera de alcance
`src/`, `web/`, `api/openapi.json`, contrato público (campos, enums, `contract_version`), activar o generar catálogos, `metrics/`, `events/`, dependencias.

## Requisitos
- R1. Una sola fuente de verdad: qué motor usa catálogo se declara en un único sitio y la consultan el cálculo (`engine_child`), la comprobación de resultados pendientes (`repo._pending_engines`), la invalidación al leer (`engine_views`) y las puertas de capacidades.
- R2. Identidad y caché usan la configuración **efectiva** de cada motor. Para `tactical`, activar, cambiar o retirar un catálogo no marca su resultado como pendiente ni como `catalog_changed`, y su `catalog_id` es `null`.
- R3. Un resultado de `tactical` guardado antes con `catalog_id` distinto de `null` (configuración que ya no se usa) se trata como obsoleto y se recalcula.
- R4. La salida de `tactical` es idéntica a la actual sin catálogo, incluidas sus limitaciones. No introduzcas identificadores nuevos. Si el texto de `catalog_unavailable` queda impreciso para Tactical con un s4 activo, descríbelo en el informe y propón la alternativa sin implementarla.
- R5. Las puertas de `tactical` se evalúan con `catalog=False`; las de `spatial` y `production`, con lo que realmente usaron. Las capacidades cuya salida no depende del catálogo no cambian.
- R6. Sin s4 activo (estado actual: esquema 3), el comportamiento observable no cambia en ningún motor.

## Criterios de aceptación (con pruebas)
- A1. Con s4 activo (catálogo sintético): `spatial` y `production` calculan con su `id`; `tactical` con `None`.
- A2. Activar s4 después de calcular deja pendientes `spatial` y `production` y no `tactical`; cambiar de catálogo, igual; retirar el catálogo, igual.
- A3. La vista de lectura muestra `catalog_changed` para `spatial`/`production` y nunca para `tactical` con `catalog_id` nulo.
- A4. R3 cubierto: un resultado `tactical` sembrado con `catalog_id` no nulo queda pendiente.
- A5. Con esquema 3 o sin catálogo, los tres motores se comportan como antes.
- A6. La puerta `tactical.review_suggestions` conserva su comportamiento con s4 activo.

## Pruebas
- API completa: `<repo principal>\.venv-web\Scripts\python.exe -X utf8 -m unittest discover -s api/tests -t .` (con `PYTHONPATH=src`); las de paridad, con `.venv`.
- `pyright` sobre `api` (base: 3 preexistentes): 0 nuevos.
- `npm` no hace falta: el contrato no cambia. Comprueba con `python -m api.export_openapi` solo si tienes dudas, sin dejar cambios en `openapi.json`.
- Datos solo sintéticos.

Prohibido: commits, instalar dependencias, subagentes, red, leer datos privados (`data/`, `config.local.toml`, `research/_local/`, `.env`) ni incluirlos en búsquedas recursivas.
Informa: cambios por archivo según R1–R6 y A1–A6, pruebas ejecutadas y resultados, lo no verificado y desviaciones.
