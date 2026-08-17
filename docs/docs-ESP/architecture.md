# Arquitectura y garantías causales

## Flujo principal

```mermaid
sequenceDiagram
    participant M as Mercado M1
    participant G as Generador
    participant S as Selector V7
    participant F as Familias LT
    participant E as Estado causal
    participant A as Auditoría
    loop Cada minuto de la ventana operativa
        M->>G: velas observadas hasta t
        G->>S: candidatas + features en t
        S->>F: score y geometría
        F->>E: familia nueva o extensión
        E->>A: conservar, suprimir o activar
    end
```

## Componentes

### Generador geométrico

`teacher_ranker.generate_broad_candidates` propone LT desde extremos locales del tramo observado. No selecciona todavía cuál dibujaría el experto.

### Selector aprendido

`trendline_engine_v6.rank_candidates_v6` combina el score histórico del profesor con features de longitud, contactos, inclinación, separación temporal, posición respecto a MA200 y calidad estructural. V7 reutiliza este motor estable y sustituye únicamente el selector entrenado.

### Familias evolutivas

`consolidate_evolving_families` evita contar como eventos independientes líneas casi idénticas que se alargan al aparecer nuevos puntos. La identidad de la estructura se conserva aunque cambie su extremo final.

### Estado causal

`apply_causal_execution_state` ordena eventos por tiempo y registra por qué una propuesta queda disponible o suprimida. La ejecución real sigue fuera del alcance público.

## Garantías y límites

- En cada instante solo se entrega al detector el prefijo observado de la sesión.
- La validación deja fuera sesiones completas, no filas aleatorias.
- El futuro puede usarse después para medir un resultado, nunca para construir la candidata.
- Las imágenes completas son material de auditoría humana, no input causal del selector.
- Los offsets horarios existentes son fuente canónica y no se recalculan.
- V7 no descubre semántica desde lenguaje natural: las explicaciones humanas se convierten en decisiones y features estructuradas mediante reglas explícitas.

## Por qué hay dos versiones en el nombre

El motor geométrico estable se llama V6. El selector estadístico reentrenado se llama V7. `infer_trendlines_day_v7.py` combina ambos; no es un error ni implica que falte un motor V7 distinto.
