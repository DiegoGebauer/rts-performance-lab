# CI-1b: hechos de combate deterministas (sin simulador)

Delegado por Claude. Plan aprobado por el usuario el 2026-12-15: este encargo es el plan, implementa directamente.
Nivel: Research & Critical (motor de conocimiento; sin API ni web). Modelo y esfuerzo: `gpt-6.2-sol` `medium`. Skills: `aoe2-domain-expert` y `aoe2-data-validation` (léelas antes).
Autorizaciones concedidas: escritura solo en el worktree y TEMP; crear módulos, pruebas y un script. Sin commits, sin red, sin instalar nada, sin leer `data/` (Claude ejecuta el script sobre el catálogo local), sin leer grabaciones, sin leer ni tocar archivos del juego ni su instalación.
Contexto: [ci1_effects.md](../ci1_effects.md), `analysis/effective_stats.py`, `knowledge/effects.py`, `knowledge/availability.py`. Reuse Before Build: consume `effective_stats`; no reescribas efectos ni disponibilidad.

## Objetivo
Dado un atacante y un defensor, cada uno con civilización, edad y escenario de mejoras explícito, calcular **hechos de combate teóricos por golpe**: daño por golpe y golpes necesarios para eliminar una unidad. Sin simular batallas, sin posiciones, sin atribuir daño, bajas ni resultados reales. Todo depende de la fórmula de daño y de efectos que aún no están verificados en el juego, y la salida lo declara.

## Alcance y límites
Puedes crear o modificar solo:
`src/rtslab/analysis/combat_facts.py` (nuevo), `src/rtslab/analysis/declared_effects.py` (nuevo), `scripts/ci1_matchups.py` (nuevo), `tests/test_combat_facts.py`, `tests/test_declared_effects.py` (nuevos).
Fuera de alcance: `effective_stats.py`, `civ_effects.py`, `effects.py`, `availability.py` y el catálogo (no cambian; si necesitas un cambio, deténte e infórmalo), API, web, `metrics/`, `events/`, consumidores, dependencias, lectura del DAT o de la instalación del juego, simulador de batalla, cadencia de ataque agregada (DPS), proyectiles múltiples, daño de área, precisión, altura, carga, curación y conversión.

## Requisitos

### 1. Proveedor declarado (`declared_effects.py`)
Implementa el protocolo `TechEffects` con un proveedor que lee **un archivo JSON explícito** de efectos que el usuario o un experimento declara (no hay efectos de tecnologías en el catálogo y no se inventan). Cada entrada: `tech_id` o `name`, `attribute`, `op`, `values` (uno por edad o un valor único), `targets` (ids de unidad o líneas), `armor_class` o `attack_class` si aplica, `source` (`family` y `origin` libres, por ejemplo `observation` con la descripción de un experimento, o `declared`), `status`.
- Valida el esquema con errores claros (atributo u operación desconocidos, objetivos vacíos, valores no numéricos, clases no enteras).
- **Un efecto declarado nunca es `verified` por sí solo**: solo `verification_status` (CI-1a) puede dar `verified`, con una fuente `observation` y otra de familia distinta que coincidan. El proveedor debe poder representar varias fuentes por efecto.
- Efectos sin estado explícito entran como `described`. Un archivo ausente o inválido no rompe: devuelve un proveedor vacío con la razón (`provider_unavailable:<motivo>`), de modo que las técnicas del escenario aporten `unknown`.
- Pruebas con archivos JSON sintéticos en TEMP (válido, inválido, vacío, con conflicto de fuentes).

### 2. Hechos de combate (`combat_facts.py`)
`combat_fact(catalog, attacker, defender, scenario_a, scenario_d, tech_effects=None) -> CombatFact`, con `attacker` y `defender` = `(civ, unit_id)`. Para ahorrar mensajes de error: una unidad no disponible lanza `UnitUnavailable` de CI-1a, no se atrapa.
- Entradas: `effective_stats` del atacante (canales `attack.*`, `reload_time`, `cost`) y del defensor (`hp`, `armor.*`).
- **Fórmula (estado `described`, no verificada en el juego):** por cada clase de ataque del atacante, `max(0, ataque − armadura del defensor en esa misma clase)` (si el defensor no tiene esa clase, su armadura es 0), sumado sobre clases. Si el total es menor que 1 se aplica un mínimo de 1, **declarado** como supuesto separado (`minimum_damage_rule`, valor 1, sin verificar). La salida lleva `raw_damage` (sin mínimo) y `damage` (con mínimo) y el supuesto.
- Casación **por id numérico de clase**, no por nombre: solo las clases 3 y 4 tienen nombre en el catálogo. Las demás se muestran como `class_<n>`.
- `hits_to_kill = ceil(hp_defensor / damage)`; con `damage` desconocido o `hp` desconocido, `None`. No uses ceil sobre valores flotantes con ruido: redondea a 6 decimales antes (documéntalo y pruébalo).
- Estado del resultado: el peor de las entradas, aplicando el orden de CI-1a (`weakest`). `techs=None` en cualquiera de los dos escenarios devuelve el hecho con `unknown` y la razón `techs_unspecified`; una técnica sin efectos conocidos suma `tech_effects_unavailable:<id>`; no cuentes la base como si fueran mejoras.
- Efectos condicionales que no se pudieron aplicar (`not_applied` de `effective_stats`: «vs. Ranged Soldiers», bonus recibido) se propagan al resultado como `conditional_effects_not_applied` con sus ids. **No** los apliques por tu cuenta aunque el rival coincida con su `versus_group`: la membresía de grupos no está verificada.
- `not_modeled`: lista fija y probada: `area_damage`, `multiple_projectiles`, `accuracy`, `elevation`, `charge`, `garrison_or_formation`, `healing`, `conversion`, `positions`, `unit_ai`.
- Coste: `attacker_cost` y `defender_cost` con el estado de `effective_stats`, y `defender_cost_per_hit_taken = coste_defensor / golpes` **solo** si ambos son conocidos (por recurso). No lo llames «eficiencia» ni «intercambio».
- Recarga: se informa tal cual (`reload_time` efectivo) sin multiplicar por golpes.
- Prohibido: calcular tiempo de combate, DPS agregado, ganador, bajas o resultado. Una prueba debe garantizar que el módulo no emite campos con esos nombres ni textos con «wins», «kills», «damage dealt» o «casualties».
- Determinismo: dos ejecuciones dan la misma salida serializada.

### 3. Composición mínima
`compare_scenarios(catalog, attacker, defender, scenarios) -> list[CombatFact]` donde `scenarios` es una lista de pares `(Scenario_atacante, Scenario_defensor)` con etiqueta; devuelve un hecho por escenario y un resumen de las diferencias (daño por golpe y golpes necesarios) entre el primero y los demás. Sin agregar nada más.

### 4. Script (`scripts/ci1_matchups.py`)
`python scripts/ci1_matchups.py <carpeta del catálogo> <salida.json> [--effects archivo.json]` carga el catálogo de esquema 4 (`catalog.load_folder`, mismo patrón que `scripts/check_availability.py`), resuelve las unidades **por nombre exacto del catálogo** (nunca por ids escritos de memoria; si un nombre es ambiguo o no existe en la civ, el emparejamiento se marca `unavailable` con la razón y el script continúa) y escribe un archivo **nuevo** (falla si existe) con los emparejamientos:
1. Romans: línea de Spearman (todas las unidades de la línea disponibles) y Scorpion, frente a una unidad de caballería y a una de arquero elegidas por nombre en el catálogo (por ejemplo `Knight` y `Archer`); y Knight y Archer de Romans como defensores.
2. Italians: línea de Knight y Genoese Crossbowman.
3. Muisca frente a Teutons: una unidad de cada civilización con bonificaciones descritas de armadura (usa las que `effects_v2` interpreta; elige por nombre y declara las elegidas en la salida).
4. Genérico: Militia y Knight con y sin `effects.json` declarado (Blacksmith y Bloodlines solo si el archivo de efectos los trae; sin archivo, la salida los marca `unknown`).
Escenarios mínimos: `Scenario(age, frozenset())` por edad Castle e Imperial, y con el archivo declarado cuando se pase. La salida no contiene rutas absolutas y no copia textos del juego (los nombres de unidades del catálogo están permitidos).
El script no ejecuta nada sobre archivos del juego: solo lee el catálogo ya importado.

## Criterios de aceptación
1. Pruebas nuevas y las existentes del núcleo pasan (`PYTHONPATH=src`, en el worktree), sin regresiones.
2. Ninguna modificación fuera de los cinco archivos permitidos (`git diff --stat`).
3. Pyright sin errores nuevos en los archivos tocados.
4. Casos de prueba con catálogo sintético: sin armadura; con armadura parcial y total; clase desconocida del defensor; ataque con bonus por clase no nombrada; mínimo de daño; `hp` desconocido; técnicas sin proveedor; proveedor declarado con una fuente y con dos fuentes independientes (`verified`) y con conflicto; efecto condicional no aplicado; unidad no disponible; determinismo; y la prueba de campos y textos prohibidos.
5. Sin datos del juego en el repositorio: solo fixtures sintéticos.

Prohibido: commits, dependencias, subagentes, leer `data/` o la instalación del juego, red.
Informa: cambios por archivo, pruebas y resultados, supuestos de la fórmula tal como los declaraste, lo no verificado y desviaciones.
