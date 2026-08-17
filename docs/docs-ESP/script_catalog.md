# Catálogo de componentes

## Núcleo recomendado para el portfolio

| Componente | Responsabilidad |
|---|---|
| `src/hiddenedge/teacher_ranker.py` | Generación amplia y features de candidatas |
| `src/hiddenedge/trendline_engine_v6.py` | Ranking, familias evolutivas y estado causal |
| `src/hiddenedge/trendline.py` | Primitivas y detección geométrica histórica |
| `scripts/build_trendline_v6_dataset.py` | Convierte revisiones estructuradas en dataset |
| `scripts/train_trendline_selector_v7.py` | LOSO, comparación de modelos y selector V7 |
| `scripts/infer_trendlines_day_v7.py` | Inferencia diaria congelada y exportación auditable |
| `apps/trendline_teacher.py` | Interfaz de corrección humana |
| `tests/test_trendline_engine_v6.py` | Pruebas del motor causal y familias |

## Soporte y auditoría

| Componente | Responsabilidad |
|---|---|
| `scripts/add_unseen_trendline_review.py` | Añade anotaciones estructuradas de sesiones vírgenes |
| `scripts/build_unseen_review_dataset.py` | Enriquece revisiones con geometría |
| `scripts/export_trendline_feedback_images.py` | Renderiza comparaciones detector/profesor |
| `scripts/analyze_v5_session_regimes.py` | Análisis exploratorio de regímenes |
| `scripts/run_portfolio_pipeline.py` | Orquesta reconstrucción, entrenamiento y tests |

## Investigación personal, no claim central

| Componente | Responsabilidad |
|---|---|
| `src/hiddenedge/entry_rules.py` | Reglas experimentales de entrada |
| `src/hiddenedge/trade_outcomes.py` | Cálculo retrospectivo de resultados |
| `src/hiddenedge/exit_management.py` | Simulaciones de salida y gestión |
| `scripts/calculate_trade_outcomes.py` | Construcción de resultados por operación |
| `scripts/train_exit_policy.py` | Política experimental de salida |
| `apps/trade_outcomes_dashboard.py` | Auditoría visual de operaciones |

## Historia y prototipos

Los scripts V1–V6 se conservan como trazabilidad, no deben presentarse todos en la portada. `utils/` contiene reconstrucción histórica y renderizadores con rutas heredadas. Los bloques clásico, visión y multimodal demuestran exploraciones previas, pero mezclar sus métricas con V7 confundiría el objetivo del portfolio.

## “Agentes” y orquestación

No hay que llamar agentes autónomos a estos archivos. Son etapas reproducibles:

1. generación;
2. anotación humana;
3. construcción del dataset;
4. entrenamiento/evaluación;
5. inferencia;
6. auditoría.

`run_portfolio_pipeline.py` es el orquestador local de esas etapas. La decisión experta sigue siendo humana.
