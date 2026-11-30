# Auditoría de Grafisript PC — 30/11/2026

Revisión de código de los intérpretes Python (Studio PC) y C++ (motor nativo). **14 hallazgos confirmados en esta pasada**: 8 defectos/limitaciones que afectan el comportamiento del runtime Python PC, y 6 discrepancias o defectos del runtime C++/paridad. No es un conteo de todos los errores posibles; es lo que quedó confirmado leyendo el código, no sospechas.

## Python PC — 8 hallazgos

1. **Variable desconocida se vuelve texto literal (impacto alto):** `eval_expr` devuelve el nombre como string si no existe en variables. Un typo en Mostrar/operaciones puede aparentar funcionar en vez de reportar variable no definida.
2. **Límite de instrucciones se reinicia en cada función (impacto alto):** `_call` guarda y reinicia el contador. Código con muchas llamadas puede esquivar el presupuesto global de instrucciones.
3. **Repeticiones no enteras se truncan (impacto medio):** `int(...)` convierte el conteo; un valor como 2.7 ejecuta 2 veces sin error.
4. **Repeticiones negativas se aceptan como cero (impacto medio):** `max(0,count)` evita ejecutar, pero no avisa que el conteo es inválido.
5. **Tipos de variables tipadas no se conservan al reasignar (impacto alto):** Crear numero/texto/etc. valida al inicio; Cambiar puede sustituir después por un valor de otro tipo.
6. **Declaración tipada duplicada se ignora silenciosamente (impacto medio):** si el nombre ya existe, la inicialización no se aplica y tampoco hay diagnóstico.
7. **La evaluación aritmética permite resultados no finitos fuera de los comandos que los validan (impacto medio):** expresiones con valores extremos pueden generar Infinity/NaN y propagarse por variables/mostrar.
8. **El runtime Python y el C++ no comparten tabla de comandos ni pruebas de paridad (impacto alto):** cada implementación interpreta un subconjunto distinto; un script probado en un runtime puede fallar en otro.

## Runtime C++ — 6 hallazgos

9. **Funciones y retorno no están implementados en C++ (impacto alto):** la sintaxis Python `Funcion`, llamadas y `Retornar` no existe en el intérprete C++.
10. **Constantes y declaraciones tipadas no están implementadas en C++ (impacto medio/alto):** `Crear constante` y `Crear numero/texto/booleano/diccionario` no tienen soporte equivalente.
11. **Comentarios de línea con // no se reconocen de forma coherente (impacto medio):** la condición C++ exige que el primer y último carácter sean '/', por lo que `// comentario` normal no se salta.
12. **Listas C++ solo guardan texto y separan por comas simples (impacto medio):** no equivalen a listas Python con números, valores mixtos o elementos que contienen comas.
13. **Entrada del usuario C++ se guarda como texto sin un sistema equivalente de tipos (impacto medio):** resultados de scripts pueden divergir del runtime Python.
14. **El runtime C++ carece de callbacks `Al_iniciar/Actualizar(delta)` (impacto alto para scripts por objeto):** la ejecución C++ es secuencial; no tiene host de scripts por objeto/frame comparable al PC Python.

## Qué se hizo en esta pasada

- Añadido resaltado de sintaxis Grafisript al editor principal y al panel de script individual.
- Colores diferenciados para eventos/funciones, movimiento, visuales, física, audio, lógica, variables, strings, números y comentarios.
- Literales hexadecimales `#RRGGBB` reciben el propio color.
- Ajustada la prioridad de tags para que los comandos no queden tapados por el color de variables.
- Añadidos tests de sintaxis y checks de las dos instancias del editor y categorías de color.

## Pendiente

La auditoría enumera hallazgos, no los oculta: el objetivo siguiente es corregirlos con pruebas de regresión y luego acercar los runtimes Python y C++ mediante una suite de comandos compartida/paridad. No se declara corregido ninguno de los 14 problemas solo por documentarlos.
