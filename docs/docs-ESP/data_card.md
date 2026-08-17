# Data card

## Fuentes locales

El entorno privado contiene históricos M1, caches MA200/Tricolor, labels, capturas canónicas, operaciones reales y correcciones del profesor. La referencia visual de `dataset_png_tricolor` y sus offsets existentes se consideran canónicos.

## Unidad de aprendizaje V7

Una fila representa una candidata geométrica en una sesión y contiene:

- identificadores de sesión y orden temporal;
- score de la etapa anterior;
- longitud, ángulo y número de contactos;
- distancias normalizadas por ATR;
- posición y margen respecto a MA200;
- prominencia y separación de swings;
- decisión estructurada del experto convertida a target binario.

Las notas de sesión y decisiones sin target inequívoco se conservan como contexto, pero no se fuerzan a positivo o negativo.

## Riesgos

- sesgo de selección del experto;
- dependencia de un instrumento y marco temporal;
- cambios de régimen;
- clases ambiguas y estructuras que evolucionan;
- duplicación si una extensión no se agrupa correctamente;
- leakage si se usa el gráfico de día completo como input.

## Política pública

No publicar por defecto:

- `data/`, `dataset_*`, `labels+info/`;
- `charts+trades_real/`, `trades/`, `perfect_entryes/`;
- Parquet, PNG, CSV con timestamps/precios o modelos `joblib`;
- `R_results_2024/` y artefactos de investigación personal.

Para una demo pública deben crearse datos sintéticos o unas pocas muestras desidentificadas con permiso explícito. El código puede publicarse separadamente bajo una licencia elegida por el propietario.
