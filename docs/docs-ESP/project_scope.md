# Frontera del proyecto

## Entregable público de portfolio

El portfolio termina en un detector offline de estructuras explicable:

1. recibe velas M1 y MA200 con offsets canónicos ya fijados;
2. genera candidatas sin mirar el futuro;
3. aplica restricciones geométricas y de dominio;
4. aprende a priorizarlas a partir de revisiones del experto;
5. consolida repintados de una misma LT;
6. recorre una sesión de izquierda a derecha;
7. exporta propuestas, decisiones y gráficos auditables;
8. informa métricas por sesión y limitaciones.

El portfolio demuestra ingeniería de datos, modelado clásico, validación temporal, aprendizaje humano-en-el-bucle y diseño de producto. No afirma que el detector sea una estrategia rentable.

## Proyecto personal privado

Empieza después del evento detectado:

- selección definitiva de entrada y cancelación;
- una sola posición, giros y reentradas;
- stop estructural y tamaño monetario;
- política de salida, BE, percentiles y cierre horario;
- paper trading en tiempo real;
- conectividad, latencia y controles de broker;
- cualquier ejecución con capital.

`entry_rules.py`, `trade_outcomes.py`, `exit_management.py` y sus dashboards son investigación personal útil, pero no forman parte del claim central del portfolio.

## Estado congelado

- Generador causal: disponible.
- Selector V7: entrenado y evaluado entre sesiones.
- Consolidación de familias: disponible.
- Inferencia diaria offline: disponible.
- Revisión visual Streamlit: disponible.
- Test final sobre fechas totalmente vírgenes: pendiente.
- Producción o ejecución real: fuera de alcance.

## Definition of done del portfolio

- README y diagrama comprensibles sin datos privados.
- Model card con métricas honestas e intervalos.
- Una demo reproducible con datos autorizados o sintéticos.
- Un pequeño test final bloqueado, no usado para ajustar.
- Ningún histórico, operación real, modelo binario o credencial en el repositorio público.
