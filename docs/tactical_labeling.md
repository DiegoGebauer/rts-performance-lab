# Etiquetado humano de momentos tácticos (protocolo)

La referencia SAGE permite comprobar si hubo daño cerca de donde el motor señala contacto. No permite comprobar **qué fue** ese episodio (incursión, defensa, retirada, contraataque) ni si **merecía revisión**. Eso solo lo puede etiquetar una persona. Sin estas etiquetas, esos eventos se presentan como hipótesis.

## Regla principal: a ciegas
**Etiqueta antes de abrir el informe táctico.** Si ves primero lo que señala el motor, tus etiquetas quedan contaminadas y ya no sirven para evaluarlo.

## Qué partidas
Partidas propias 1v1 ya terminadas, con el replay disponible en el juego. Para una primera lectura, **3 partidas** de al menos 20 minutos. No elijas solo las que recuerdes por un momento llamativo. No sirve ninguna cuyo informe táctico ya hayas abierto (p. ej. Romans contra Ethiopians, 35:18).

## Cómo (unos 30 minutos por partida)
1. Mira el replay a velocidad alta con la vista de ambos jugadores. Pausa cuando pase algo que revisarías.
2. Anota **hasta 8 momentos**, los que más te importen:

| Campo | Valores |
|---|---|
| Inicio y fin | reloj del juego, `m:ss` aproximado |
| Quién actúa | J1 o J2 |
| Zona | base rival, base propia, centro, o recurso (oro, piedra, madera, comida) |
| Tipo | `early_aggression`, `raid`, `building_attack`, `tc_pressure`, `tower_rush`, `defense`, `reinforcement`, `retreat`, `counterattack`, `multi_front`, `other` |
| ¿Hubo contacto? | sí, no, no lo sé |
| Importancia | 1 (curioso) a 3 (decidió algo) |
| Nota | una línea, opcional |

3. Anota también **2 tramos de 2 minutos en los que creas que no pasó nada militar**. Sirven de control.
4. Solo entonces ejecuta el informe y guarda su JSON:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\tactical_report.py "<grabación>" `
  --catalog data\knowledge\_staging\188329\aoe2techtree-e56728e76b7d-s4-6a4e18228e02 `
  --html data\reports\tactico_1.html --json data\reports\tactico_1.json
```

5. Envía la hoja y el JSON. El JSON no lleva nombres ni datos de tu cuenta. No envíes la grabación.

## Cómo se evaluará (fijado antes de recibir etiquetas)
- **Recall:** fracción de tus momentos de importancia 2 o 3 que contienen (±30 s) uno de los 5 primeros puntos de revisión.
- **Precisión:** fracción de los 5 primeros puntos de revisión que caen en alguno de tus momentos (±30 s). Los 5 primeros momentos amplios se miden igual, como baseline.
- **Tipo:** por cada hipótesis con al menos 5 casos, precisión frente a tu etiqueta.
- **Controles:** puntos del motor dentro de tus tramos sin actividad.

Estas reglas se actualizaron para el algoritmo 2 el 2026-12-13, antes de recibir ninguna etiqueta.

Con 3 partidas los resultados son **orientativos**, no una validación: un solo etiquetador, su propio juego y muy pocos casos por tipo. Una hipótesis solo deja de serlo con más partidas, otro etiquetador o ambas cosas.
