# HiddenEdge: gramática causal enseñada por el profesor

Este documento conserva la interpretación explicada durante la revisión humana. No es todavía
un conjunto de variables entrenables: es la especificación que debe guiar el etiquetado, el lector
causal y las pruebas walk-forward. Los offsets existentes y `dataset_png_tricolor` son referencias
canónicas y no se recalculan.

## Reglas fundamentales

- Se trabaja en M1 y se lee el gráfico de izquierda a derecha, sin utilizar velas futuras.
- La siguiente vela se considera aleatoria: una apariencia o sesgo no es por sí solo una entrada.
- No se compra debajo de la MA200 ni se vende encima de la MA200.
- BUY: ruptura al alza de una LT descendente válida, con formación y contexto permitidos.
- SELL: ruptura a la baja de una LT ascendente válida, con formación y contexto permitidos.
- Ángulos canónicos: LT ascendente 10–35°; LT descendente 325–350°.
- Los puntos y la LT activa deben mantenerse en el lado correcto de la MA200 desde su formación
  hasta la ruptura. Después de la ruptura la LT queda consumida: su prolongación imaginaria ya no
  participa en este filtro.
- Mayor longitud y más contactos distribuidos suelen aportar fiabilidad, pero las LT cortas pueden
  ser disparadores válidos dentro de una continuación ya contextualizada.

## Geometría

- Una LT no tiene que pasar exactamente por cada tick: representa una zona diagonal estrecha de
  interacción. Se toleran contactos cercanos y pequeñas penetraciones.
- Hay líneas limpias apoyadas en extremos claros y líneas sucias que atraviesan la zona de mayor
  interacción del precio.
- Un primer punto aislado no constituye una LT. La estructura solo existe cuando el desarrollo
  posterior permite reconocerla causalmente.
- Una LT se prolonga hacia la izquierda hasta el extremo estructural anterior que pertenezca a la
  misma zona diagonal. Esa prolongación puede convertir una aparente ruptura en un simple contacto;
  si el precio nunca cruza la recta correctamente extendida, no existe operación.
- Una familia geométrica permanece viva mientras aparecen nuevos extremos compatibles: la recta
  inicial puede desplazarse o prolongarse para incorporar esos puntos. No se crean LT distintas por
  cada actualización de la misma estructura.
- Dos paralelas pueden ser representaciones válidas de una misma zona diagonal. Se prioriza la que
  reúna más contactos estructurales y mayor recorrido sin convertir la otra en una operación nueva.
- Pueden coexistir varias LT de distinta longitud y dirección. Deben ordenarse por su momento de
  formación completa y por su ruptura, no por el primer punto que aparece en el gráfico.
- En la representación visual, sin embargo, la numeración se asigna por el primer punto de anclaje
  de cada LT: la que comienza más a la izquierda recibe el número menor. La cronología operativa
  continúa determinada por sus rupturas, no por esa numeración.
- Una pauta plana/rango es una excepción válida: el sesgo puede anticiparse, pero la entrada solo
  existe tras la ruptura del rango.

## Zonas y cancelación

- Las horizontales pueden representar zona protegida, cancelación, acumulación/rango o zona neutral.
- Un cruce aislado no cancela necesariamente una zona. Una falsa ruptura que recupera rápidamente
  puede reforzar el escenario contrario.
- Una estructura anterior se cancela de forma completa cuando aparece un setup contrario válido:
  LT con geometría permitida, lado correcto de MA200, ruptura de esa LT y ruptura/recuperación de la
  zona estructural correspondiente.
- Entre dos zonas de validación opuestas puede existir una zona de nadie: allí no se abre una nueva
  dirección solo por intuición.
- Diferenciar dirección probable de operación disponible: el precio puede seguir cayendo o subiendo,
  pero sin un disparador válido no existe una nueva entrada.

## Estados causales

Secuencia general:

`vacío → estructura reconocible → esperando → ruptura → entrada → confirmación/fallo → neutral → cancelación/reversión`

- Una ruptura contraria puede significar solo salida/alerta, no necesariamente entrada opuesta.
- El instante de entrada es el primer cruce causal confirmado del precio con la LT, no el extremo
  final con el que posteriormente se dibuja o prolonga la recta.
- Transición posible: `SELL → neutral → BUY` o `BUY → neutral → SELL`.
- También puede existir inversión directa si el setup contrario ya estaba formado y su ruptura
  completa las reglas: `BUY activo → romper LT bajista preparada → cerrar BUY y activar SELL`.
- Una LT contraria ya formada antes del disparo tiene prioridad contextual sobre una LT improvisada
  después. Si aparece un falso BUY con la LT SELL ya preparada, la pérdida de MA200 invalida el largo
  y la ruptura bajista permite invertir directamente.
- El contexto se incorpora únicamente cuando queda confirmado en tiempo real. Una zona de máximos,
  un patrón de ida y vuelta o una sacudida no pueden utilizarse antes del instante en que el precio
  completa la estructura que permite reconocerlos; nunca se reinterpretan retroactivamente.
- Una operación temprana y una confirmada son variantes distintas: la confirmación mejora evidencia,
  pero puede perder el movimiento. Deben evaluarse por separado.

### Estado de rango / trituradora

- Una LT puede ser geométricamente correcta y aun así producir una ruptura fallida. Geometría y
  permiso para volver a operar son decisiones diferentes.
- Un fallo se reconoce de forma causal cuando, después de la ruptura, no aparece continuación
  suficiente y el precio recupera rápidamente la LT, la MA200 o la zona que justificaba la entrada.
- Los fallos se cuentan por familias de LT, no por cada variante casi idéntica de la misma recta.
- Dos fallos de la misma familia cancelan nuevos intentos de esa familia. Tres fallos de ruptura
  confirmados durante la sesión activan `RANGE_LOCK`: no se abren más operaciones ese día.
- En `RANGE_LOCK` el lector puede seguir dibujando estructuras como contexto, pero no ejecutarlas.
- Refuerzan el diagnóstico: MA200 plana, cruces repetidos de la MA200, baja eficiencia direccional,
  alternancia rápida BUY/SELL y expansiones verticales que regresan inmediatamente al rango.
- Ninguna de esas señales aislada basta para declarar rango; el bloqueo se apoya principalmente en
  fallos de rupturas que ya han ocurrido, para no utilizar información futura.

## Horario operativo en la escala canónica

- Se conservan sin cambios la sesión y los offsets canónicos existentes.
- De 10:00 a 00:00: solo contexto. Los swings significativos de este tramo pueden originar una LT
  larga que se rompa después, pero aquí no se abren operaciones.
- Una LT formada parcial o totalmente durante el tramo de contexto puede permanecer preparada y
  disparar una operación si su ruptura causal sucede dentro de 00:00–05:30. La ventana restringe
  la ejecución, no borra la geometría anterior útil.
- De 00:00 a 05:30: ventana para detectar rupturas, dibujar LT ejecutables y abrir operaciones.
- De 05:30 a 07:30: solo gestión y cierre de una operación que ya esté abierta. No se generan nuevas
  LT ni nuevas entradas.
- De 07:30 a 10:00: fuera del sistema operativo.
- Solo puede existir una operación abierta simultáneamente. Las demás rupturas pueden conservarse
  como contexto, pero no se convierten en nuevas operaciones hasta que la anterior termine.
- Las sesiones con decisiones de tipos de la FED se marcan como régimen de calendario especial y
  quedan fuera de la política operativa normal. La geometría previa puede conservarse para estudio,
  pero no se abren nuevas operaciones cerca del anuncio ni se usan esas sesiones para medir el
  comportamiento ordinario del sistema.
- Las sesiones de cierre temprano también constituyen un régimen especial: se conserva su geometría,
  pero se restringen especialmente las entradas tardías y no se comparan sin más con una sesión
  completa.

## Casos observados

- Varias entradas de continuación dentro del mismo régimen: cada LT rota es un evento independiente,
  aunque posteriormente el gestor decida tratarlas como incorporaciones.
- Cuña de dos fronteras: una base recuperada conserva la estructura y una LT contraria actúa como
  disparador.
- Rotura de mínimo/máximo por pocos ticks y recuperación rápida: alerta de fallo de continuación;
  no crea automáticamente la operación contraria.
- Romper el mínimo del día y recuperarlo con una V clara aporta una señal fuerte de rechazo, pero no
  autoriza una compra por sí sola: después debe formarse una estructura causal y romperse su LT.
- Tras una caída y con contexto bajista no se acepta una LT BUY aislada apoyada en ruido. En el tramo
  operativo debe aparecer primero una figura de reversión reconocible que permita trazar la LT sobre
  sus máximos; sin esa formación se considera baiteo alcista.
- Mínimos que dejan de progresar durante un SELL: alerta; la compra requiere su propio disparador y
  contexto.
- Después de una expansión favorable, volver a la base de la ruptura puede justificar BE o pérdida
  pequeña. Esta es una regla de gestión, no de detección geométrica.
- Después de haber capturado una expansión extensa, una figura contraria cerca del final de la
  ventana puede ser geométricamente válida sin merecer una nueva operación. Se separan por tanto
  `geometría válida`, `contexto útil` y `permiso de entrada`.
- Secuencia de barrido estructural: romper una zona de máximos puede activar compras y situar sus
  stops bajo el mínimo relevante; barrer después ese mínimo puede atraer ventas y colocar sus stops
  sobre el último máximo. Si el precio recupera y supera ese máximo, la segunda sacudida invalida el
  corto. Esta lectura solo se habilita evento a evento y no anticipando el desenlace completo.
- En un lateral de alta volatilidad no se fuerzan entradas sucesivas. Si no existe una LT limpia y
  una ruptura inequívoca, se conserva como contexto o se omite; una LT válida dentro de ese régimen
  exige gestión especialmente rápida ante recuperación de la recta o de la MA200.
- El ángulo numérico depende de la normalización de tiempo y precio. Si una recta supera visualmente
  el rango enseñado aunque su ángulo calculado lo cumpla, se etiqueta como fallo de calibración y no
  se fuerza su aceptación.

## Separación de modelos

1. Generador geométrico: propone LT y zonas posibles.
2. Ranker del profesor: ordena las propuestas por parecido con las correcciones humanas.
3. Lector causal: mantiene estructuras y estados vela a vela.
4. Motor de resultados: calcula stop estructural, MAE/MFE, recorrido en R y tiempos hasta fin de día.
5. Modelo de decisión/gestión: entrar temprano, esperar, no operar, mantener, BE, cancelar o invertir.

Las explicaciones humanas sirven para esta gramática y para diseñar nuevas etiquetas. Solo pasan a
formar parte del aprendizaje estadístico cuando se guardan como LT, zonas, relaciones, estados o
decisiones estructuradas.
