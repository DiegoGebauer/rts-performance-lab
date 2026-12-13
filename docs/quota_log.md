# Registro de cuota por incremento

Formato y reglas: [agent_workflow.md](agent_workflow.md). Cifras aproximadas.

| Fecha | Incremento | Nivel | Implementó (modelo y esfuerzo) | Rondas | Cuota aprox. (Claude / Codex) | Nota |
|---|---|---|---|---|---|---|
| 2026-12-12 | C2b.5b | Feature | `gpt-6.2-sol` medium; corrección `gpt-6-luna` medium | 1 + 1 de corrección | no medida / ≈134 000 tokens (Sol ≈103 000, Luna ≈31 000) | Excepción puntual: Luna medium para una corrección acotada del motor; no cambia el flujo. Contexto de Claude compactado durante la auditoría |
| 2026-12-12 | GS-T nivel 2 (#13, #14) | Feature (motor y contrato) | `gpt-6.2-sol` medium; corrección `gpt-6.2-sol` medium | 1 + 1 de corrección | no medida / ≈148 000 tokens (≈103 000 + ≈45 000) | Sin subagentes de investigación ni búsquedas web. Correcciones de presentación hechas directamente por Claude |
| 2026-12-13 | #27: mejoras militares en Strategy (algoritmo 3) | Feature (motor) | Claude `claude-sonnet-5-5`, directo | 0 | no medida / 0 (sin Codex) | Implementación directa como excepción autorizada. Sin subagentes ni búsquedas web. Diagnóstico previo aparte |
| 2026-12-13 | Spatial Intelligence: PoC y validación técnica (incluye cambio de workflow) | Research & Critical | `gpt-6.2-sol` medium; correcciones menores Claude `claude-sonnet-5-5` | 1 (sin ronda de corrección delegada) | no medida / ≈90 000 tokens | Primer bloque con autorización de extremo a extremo. Sin subagentes ni búsquedas web. Contexto de Claude ya muy largo |
| 2026-12-13 | Spatial Intelligence fase 2: recursos y mapa | Research & Critical | `gpt-6.2-sol` medium; correcciones menores Claude `claude-sonnet-5-5` | 1 (sin ronda de corrección delegada) | no medida / ≈111 000 tokens | Sin subagentes ni búsquedas web. Contexto de Claude ya muy largo |
| 2026-12-13 | Game Knowledge Engine: esquema 4 | Research & Critical | `gpt-6.2-sol` medium; correcciones Claude `claude-sonnet-5-5` | 1 (sin ronda de corrección delegada) | no medida / ≈165 000 tokens | Criterios cumplidos: 0 errores de controles, 290+1 pruebas, Pyright igual a la base. Claude corrigió prerrequisitos, objetivos de bonificaciones y el aviso de caza. Contexto compactado |
