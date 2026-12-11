# Corrección de I1.3b (única ronda)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-10. Ejecutor: Codex `gpt-6.2-sol` `medium`, en el worktree `D:/Python/rts-performance-lab-codex`, rama `codex/i1-3`, **sobre los cambios sin commit de I1.3a e I1.3b**, que debes conservar. **No hagas commit.** El resto de `docs/tasks/i1_3b_web.md` sigue vigente.

## Hallazgos de la auditoría
1. **Suma entre participantes.** En `web/components/investment.tsx`, el estado `no_catalog` muestra «Recorded orders» como la suma de `orders.raw` de todos los participantes, lo que contradice la regla de no sumar participantes.
   - **Corrección:** muestra el número de órdenes registradas por participante, con `PlayerKey` y la cifra de cada uno, en el orden de `useMatch`, sin total.
   - **Pruebas:** ajusta la e2e de `investNoCatalog` para comprobar que figura cada participante y que no existe ningún total.
2. **Iconos inexistentes.** `ByCategory` pide `LocalIcon category="ui" name={category}` con nombres de categoría (`economic_unit`…) que no son iconos. Con iconos activos genera peticiones fallidas a la API local.
   - **Corrección:** quita ese `LocalIcon` y la regla CSS que solo servía para ocultarlo (`.investment-table .local-icon:empty`), si ya no se usa.

## Archivos que puedes modificar
`web/components/investment.tsx`, `web/app/globals.css` (solo la regla citada) y `web/e2e/i1.spec.ts`.

## Comandos
```powershell
cd web; npm run lint; npm run typecheck; npm run test:unit; npx playwright test e2e/i1.spec.ts
```
`e2e/w1.spec.ts` «foco visible…» falla también en la rama base: es un fallo previo e intermitente, ajeno a esta tarea. No lo toques.

## Restricciones
Sin commits, sin instalar nada, sin subagentes, sin red y sin leer datos privados.

## Informe final
Cambios por archivo, comandos con resultados y lo no verificado.
