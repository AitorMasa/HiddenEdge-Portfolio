# HiddenEdge — Human-in-the-loop trendline detection

HiddenEdge convierte una lectura visual discrecional de gráficos M1 en un sistema causal, auditable y reproducible. El proyecto propone líneas de tendencia, aprende de las correcciones de un experto y recorre cada sesión de izquierda a derecha sin utilizar velas futuras.

> Estado: **prototipo de investigación offline**. Detecta y prioriza estructuras; no conecta con un broker, no gestiona dinero real y no constituye asesoramiento financiero.

## Resultado principal

La versión congelada V7 combina:

- un generador geométrico causal de candidatas;
- reglas de dominio sobre MA200, dirección, inclinación y horario;
- consolidación de extensiones de una misma línea en una familia única;
- un selector aprendido con revisiones estructuradas del experto;
- inferencia secuencial y registro de las propuestas aceptadas y descartadas.

La evaluación *leave-one-session-out* usa 157 ejemplos revisados de 45 sesiones. Cada predicción se calcula dejando fuera la sesión completa correspondiente.

| Modelo | ROC AUC | Average precision | Balanced accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Random Forest | **0.738** | 0.780 | 0.647 | 0.703 | **0.703** | **0.703** |
| Extra Trees | 0.729 | **0.792** | **0.673** | **0.747** | 0.648 | 0.694 |
| Logistic Regression | 0.652 | 0.723 | 0.584 | 0.652 | 0.637 | 0.644 |

Random Forest se conserva como selector V7 por ROC AUC. Extra Trees ofrece el mejor equilibrio a umbral 0.50. Estas cifras son validación entre sesiones revisadas, no un test final ni evidencia de rentabilidad.

## Arquitectura

```mermaid
flowchart LR
    A[Velas M1 + MA200] --> B[Generador causal]
    B --> C[Candidatas geométricas]
    C --> D[Features estructurales]
    D --> E[Selector V7]
    E --> F[Familias LT]
    F --> G[Motor secuencial]
    G --> H[Eventos y auditoría]
    I[Correcciones del experto] --> D
    I --> E
```

La imagen es una herramienta de revisión humana. El modelo trabaja con velas y features estructuradas; no aprende de los píxeles de las anotaciones dibujadas.

## Reproducir el selector

Python 3.11 o superior:

```powershell
py -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
py scripts/build_trendline_v6_dataset.py
py scripts/train_trendline_selector_v7.py
```

Inferencia offline sobre una sesión disponible localmente:

```powershell
$env:PYTHONPATH = "src"
py scripts/infer_trendlines_day_v7.py --day 2023-07-03
```

Orquestación y verificación:

```powershell
py scripts/run_portfolio_pipeline.py --stage verify
py scripts/run_portfolio_pipeline.py --stage all
```

Los datos de mercado, imágenes privadas, modelos serializados y operaciones reales no se incluyen en el paquete público. Consulta [Reproducibilidad](docs/reproducibility.md) y [Data card](docs/data_card.md).

## Navegación

- [Alcance: portfolio frente a proyecto personal](docs/project_scope.md)
- [Arquitectura y causalidad](docs/architecture.md)
- [Gramática de trading](docs/trading_grammar.md)
- [Model card V7](docs/model_card_v7.md)
- [Data card](docs/data_card.md)
- [Catálogo de scripts](docs/script_catalog.md)
- [Desarrollo asistido por IA y autoría](docs/ai_assisted_development.md)
- [Checklist de publicación](PORTFOLIO_CHECKLIST.md)

## Autoría y rol humano

El propietario del proyecto aportó la estrategia, los datos, las reglas de dominio, el etiquetado, las correcciones visuales y la validación de resultados. Declara que **no escribió manualmente el código fuente**: la implementación fue generada mediante un asistente de programación con IA bajo su dirección y revisión iterativa. Esta atribución es deliberadamente explícita; el valor demostrado por el portfolio es la formulación del problema, la transferencia de conocimiento experto, el diseño de evaluación y la dirección del producto, no una falsa reivindicación de autoría manual del código.

## Licencia y datos

No se presupone licencia de redistribución sobre históricos, imágenes, operaciones o datos derivados. Antes de publicar debe añadirse una licencia únicamente para el código y confirmarse por separado el derecho a compartir cualquier muestra de datos.
