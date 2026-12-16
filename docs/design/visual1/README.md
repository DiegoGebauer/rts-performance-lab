# Visual 1: antes y después (2026-12-16)

Capturas de la **primera pantalla, sin desplazar**, a 1920×1080 y 2560×1440 CSS px y zoom 100 %. La partida es **sintética e inventada** (`web/e2e/showcase-fixtures.mjs`); no hay datos de partidas ni de jugadores reales. Los iconos del juego están deshabilitados: se ven los monogramas de reserva. En una instalación local con iconos habilitados aparecen los del juego.

- `before/`: interfaz de `9b377fe`. `after/`: Visual 1. Mismos datos en ambas.
- Vistas: `review`, `economy`, `military`, `strategy`, `execution` (antes «Performance»), `player-performance`, `history`, `home`.

Regenerar, desde `web/`: `SHOWCASE_DIR=<carpeta> npx --no-install playwright test showcase.spec.ts`.

| Match Review antes | Match Review después |
|---|---|
| ![Antes](before/review-1920.png) | ![Después](after/review-1920.png) |
