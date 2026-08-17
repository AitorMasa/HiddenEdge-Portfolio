# Motor causal de gestión de salidas

La unidad de validación es la **operación completa**, no cada minuto. Todos los
minutos de una operación pertenecen al mismo bloque temporal.

## Acciones iniciales

- `HOLD`: mantener el stop vigente.
- `MOVE_TO_BE`: mover el stop al precio de entrada después de alcanzar el umbral.
- `CLOSE`: cerrar por objetivo fijo o por tiempo en los baselines.

La política principal no usa BE temprano. Al alcanzar 3R, todas las políticas
de seguimiento mueven obligatoriamente el stop a entrada. También se simulan
salidas completas al primer cierre que alcanza las bandas M5 p90 y p95,
calculadas como desplazamientos porcentuales paralelos a MA200 M5.

El cierre de sesión es el límite de observación del dataset, no una afirmación de
que ésa deba ser la salida definitiva del sistema.

## Variables causales

Cada fila M1 contiene únicamente información conocida en ese minuto: R actual,
MFE y MAE acumulados hasta entonces, retroceso desde el mejor R observado,
distancia y pendiente de MA200, retornos y rangos recientes, tiempo desde la
entrada y régimen de percentiles M1/M5/M15/H1/H4.

Los percentiles proceden de `labels+info/percentiles_summary.csv`. Miden dónde
se encuentra la distancia actual `close - MA200` frente a su distribución
histórica, separada por temporalidad y por lado de la media. No son retornos
acumulados. Para cada estado se guardan distancia en puntos, distancia porcentual,
percentil con signo del mercado y percentil favorable/adverso para la operación.
Un movimiento futuro nunca modifica el percentil de una fila anterior.

Las columnas cuyo nombre comienza por `target_` utilizan futuro y se reservan
exclusivamente para construir objetivos de entrenamiento. No pueden entrar en
las variables del modelo.

La primera referencia de decisión usa un horizonte de 30 minutos y guarda por
separado el resultado contrafactual de cerrar ahora, mantener o mover a BE. Es
una etiqueta retrospectiva para entrenar; no se presenta al modelo como dato.

## Controles contra leakage

1. División cronológica por `sample_id` completo: 60 % train, 20 % validación y
   20 % test.
2. Ninguna operación comparte minutos entre bloques.
3. Las correcciones humanas se aplican antes de calcular R.
4. Los casos `not_an_operation` quedan excluidos.
5. Si stop y objetivo aparecen dentro de la misma vela M1, el simulador adjudica
   primero el stop. Es la hipótesis conservadora porque M1 no revela el orden
   intravela.

## Artefactos

`scripts/build_exit_management_dataset.py` genera en
`artifacts/reports/exit_management_v0`:

- `effective_trade_outcomes.csv`
- `temporal_split_manifest.csv`
- `sequential_m1_dataset.parquet`
- `policy_trade_results.csv`
- `policy_summary.csv`
- `percentile_reference_used.csv`
