# Reproducibilidad

## Preparación

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements-dev.txt
$env:PYTHONPATH = "src"
```

## Construcción y entrenamiento

```powershell
py scripts/build_trendline_v6_dataset.py
py scripts/train_trendline_selector_v7.py
```

Resultados esperados del snapshot actual: 157 filas, 45 sesiones, 91 positivos y 66 negativos. El modelo seleccionado debe ser Random Forest con ROC AUC LOSO aproximado 0.738. Pequeñas diferencias de librería pueden alterar decimales, no el protocolo.

## Inferencia

```powershell
py scripts/infer_trendlines_day_v7.py --day 2023-07-03 --threshold 0.55
```

Requiere los datos privados locales. Exporta cruces, familias, auditoría de estado, eventos y PNG bajo `artifacts/inference/trendline_teacher_v7/`.

## Verificación

```powershell
py scripts/run_portfolio_pipeline.py --stage verify
```

`--stage all` reconstruye el dataset, entrena y prueba. No debe ejecutarse antes de congelar un test final si esas fechas aún se quieren mantener vírgenes.

## Test final recomendado

1. Elegir fechas nunca vistas ni comentadas.
2. Bloquearlas antes de observar outputs.
3. Ejecutar una única inferencia congelada.
4. Medir precisión de propuestas, cobertura, redundancia y falsas activaciones por sesión.
5. Publicar también los fallos.

No usar el test final para cambiar features o umbrales; cualquier cambio obliga a reservar otro test.
