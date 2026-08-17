# Model card — Trendline selector V7

## Uso previsto

Priorizar candidatas de líneas de tendencia generadas causalmente y aproximar cuáles conservaría el experto. Es un componente de investigación y asistencia visual, no un predictor directo de precio ni una orden de trading.

## Dataset de evaluación

- 157 candidatas revisadas.
- 45 sesiones completas.
- 91 positivas y 66 negativas.
- Features geométricas y de contexto causal.
- Umbral de clasificación mostrado: 0.50.

Las correcciones de junio de 2023 aumentaron la variedad de contexto y la dificultad del objetivo. Por eso una métrica similar a V6 no significa ausencia de progreso: el conjunto es mayor y contiene más negativos difíciles.

## Protocolo

*Leave-one-session-out*: para predecir una fila se reentrena sin ninguna observación de su sesión. Los intervalos se estiman con 2.000 remuestreos de sesiones completas.

| Modelo | ROC AUC | AP | Bal. acc. | Precision | Recall | F1 | MCC |
|---|---:|---:|---:|---:|---:|---:|---:|
| Random Forest | **0.738** | 0.780 | 0.647 | 0.703 | **0.703** | **0.703** | 0.294 |
| Extra Trees | 0.729 | **0.792** | **0.673** | **0.747** | 0.648 | 0.694 | **0.341** |
| Logistic Regression | 0.652 | 0.723 | 0.584 | 0.652 | 0.637 | 0.644 | 0.167 |

Random Forest: TN 39, FP 27, FN 27, TP 64. Intervalos bootstrap 95%: ROC AUC 0.649–0.820, AP 0.661–0.891 y balanced accuracy 0.570–0.720.

## Features más influyentes del Random Forest

1. `early_anchor_ratio` — 0.118
2. `first_anchor_bars_ago` — 0.107
3. `slope_atr` — 0.092
4. `directional_efficiency_60` — 0.090
5. `angle_degrees` — 0.078
6. `break_distance_atr` — 0.064
7. `min_ma_margin_atr` — 0.050
8. `span_bars` — 0.041

La importancia de árboles no expresa causalidad ni dirección del efecto.

## Limitaciones

- Muestra pequeña y procedente de un único experto.
- Las clases no cubren todas las condiciones de mercado.
- El generador limita lo que el selector puede elegir.
- LOSO mide generalización dentro del conjunto revisado; falta un test final completamente virgen.
- El umbral 0.50 no está calibrado para coste económico.
- No hay validación prospectiva, slippage, latencia ni ejecución de broker.

## Usos no permitidos

- afirmar rentabilidad a partir de estas métricas;
- operar capital real sin paper trading y controles adicionales;
- presentar ROC AUC como porcentaje de trades ganadores;
- mezclar imágenes con futuro en el input de inferencia.

## Trazabilidad

El entrenamiento guarda el SHA-256 exacto del CSV, predicciones out-of-fold, métricas, importancias y semilla 23 en `artifacts/models/trendline_teacher_v7`. Los binarios no deben publicarse por defecto.
