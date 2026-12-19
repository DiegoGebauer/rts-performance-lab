# Formatos SI-3 v1

JSON UTF-8. Los nombres entre comillas son literales. Los identificadores son cadenas opacas, no vacías. Una versión es una cadena. Se prohíben identificadores personales. La implementación de las comprobaciones de anotación está en `si3_annotations.py`.

```text
Level = "opening" | "transition" | "plan"
Unit = {case_id: Id, player: Id, level: Level}
Versions = {bench_version: Version, taxonomy_version: Version}
Labels = Id[] (únicos, al menos uno del nivel) | "no_decision" | "out_of_taxonomy"
Source = "constructed" | "consensus" | "adjudicated"
Time = fecha y hora ISO 8601 con zona
Taxonomy = {taxonomy_version: Version, labels: Record<Level, Id[]>}
Bank = Versions & {cases: Case[]}
Case = {case_id: Id, player: Id, match_id: Id, split: "development" | "reserved",
        tags: Id[], declared_intent: string | null, orders: Input[],
        references: Record<Level, Labels>, reference_source: "constructed", expected: Id[]}
Input = "ARCHERS" | "BOOM" | "LAST" | ["unit", string, segundos, cantidad]
      | ["building" | "tech", string, segundos]
Order = {player: Id, t_ms: entero >= 0, id: entero >= 0, kind: "unit" | "building" | "tech",
         amount: entero >= 0 solo para unit}
Package = Unit & Versions & {orders: Order[], t_ms: entero >= 0, catalog: Id, civ: Id, map: Id}
Annotation = Unit & Versions & {annotation_id: Id, rater_id: Id, labels: Labels, blind: true,
                                confidence?: número en [0,1], timestamp: Time}
Adjudication = Unit & Versions & {labels: Labels, adjudicator: Id, reason: string, timestamp: Time}
Accuracy = "correct_useful" | "correct_trivial" | "debatable" | "incorrect" | "insufficient_evidence"
Score = 1 | 2 | 3 | 4 | "not_assessable"
Utility = {specificity: Score, timeliness: Score, applicability: Score,
           practice: Score, strategy: Score, evidence: Score}
Coach = Versions & {case_id: Id, player: Id, finding_id: Id, rater_id: Id, timestamp: Time,
                    accuracy: Accuracy, utility: Utility | null}
Prediction = {status: Id, labels: Id[], evidence: "estimated", limits: Id[]}
Evaluation = Unit & {tags: Id[], reference: Labels, reference_source: Source, prediction: Prediction}
```

`taxonomy.json` contiene Taxonomy. Cada partición usa `cases.json` (Bank) y, opcionalmente, tres archivos independientes con listas de registros `annotations.json` (Annotation), `adjudications.json` (Adjudication) y `coach.json` (Coach). Una decisión ocupa una fila por unidad. Los metadatos de versión coinciden en todos los archivos. El banco versionado incluye solo referencias construidas.

El identificador del jugador es estable entre partidas y distinto del número de posición local. Cada caso evalúa la posición 1. La expansión de Input usa los constructores y el catálogo sintético de las pruebas de S1 y SI-2. El paquete lleva el identificador del catálogo estático compartido y la identidad opaca en cada orden. No incluye las claves de Input. La salida del informe es independiente del formato de anotación.
