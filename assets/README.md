# Iconos locales opcionales

Esta carpeta es **opcional**: sin iconos la app funciona igual (texto y monogramas). El contenido de `assets/` está en `.gitignore` y **no se versiona**; solo este README. El repositorio no incluye imágenes de Age of Empires II ni de nadie más. Usa únicamente imágenes que tengas derecho a usar y respeta los términos de cada fuente; los gráficos del juego son propiedad de sus titulares.

## Importar iconos (opcional, uso personal)
`.venv\Scripts\python scripts\import_assets.py --accept-personal-use` descarga en una sola operación (git parcial, commit fijado de `SiegeEngineers/aoe2techtree`) los iconos de civilizaciones, edades, unidades, edificios, tecnologías y recursos, y los guarda aquí con el nombre que usa la app. Se puede repetir sin duplicar (no sobrescribe si cambiaste un archivo; `--force` lo permite; `--dry-run` no escribe). Deja `assets/_manifest.json` (commit, ids, hashes, tamaños) y `assets/ATTRIBUTION.txt`. Condiciones: ver `research/licensing.md`; son de uso **personal y no comercial**, no se versionan y no deben redistribuirse.

## Estructura y nombres
```
assets/
  civs/       celts.png  persians.png  hei_guang... (nombre de la civilización)
  units/      villager.png  militia.png  archer.png  knight.png  spearman.png
  buildings/  house.png  town_center.png  barracks.png  lumber_camp.png  mill.png  mining_camp.png  market.png
  techs/      loom.png  feudal_age.png  castle_age.png  imperial_age.png  man_at_arms.png
  ui/         map.png  victory.png  defeat.png  result.png  commands.png  idle_tc.png
```
Reglas: nombre en inglés tal como lo muestra la app, en minúsculas, sin acentos, y cualquier carácter que no sea letra o número pasa a `_` (`Town Center` → `town_center`, `Man-at-Arms` → `man_at_arms`). También se acepta el id numérico del juego (`units/83.png`). Extensiones: png, webp, jpg, jpeg, gif, svg. Máximo 300 KB por archivo (los mayores se ignoran). Tamaño recomendado: 64×64 o 128×128, fondo transparente.

## Dónde se usan
Resumen (emblemas de civilización, mapa, resultado, tarjetas de edades y métricas) · Economía (títulos) · Militar (tabla de unidades y de tecnologías) · Build order y Timeline (columna "Icono" por evento). Historial y Validación técnica no usan iconos.
Otra carpeta: `assets_dir` en `config.local.toml` o la variable `RTSLAB_ASSETS_DIR`.
