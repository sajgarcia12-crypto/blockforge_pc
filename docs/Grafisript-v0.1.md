# El Grafisript — especificación inicial PC (v0.1)

Este documento separa la sintaxis ya reconocida por el runtime C++ del diseño que aún falta implementar. No promete compatibilidad con características futuras.

## Comandos actualmente presentes en el runtime C++ (según código fuente)
- `Crear variable Nombre = valor`
- `Cambiar Nombre = valor`
- `Sumar cantidad a Nombre` / `Restar cantidad a Nombre`
- `Mostrar texto` y `Poner_texto: (texto)`
- `Preguntar texto y guardar en Nombre`
- `Crear lista Nombre = [elementos]`, `Añadir elemento a Lista`, `Quitar elemento de Lista`
- `Si condición entonces`, `Si_no`, `Fin_si`
- `Repetir cantidad veces`, `Fin_repetir`
- `Mientras condición`, `Fin_mientras`
- Interpolación de texto `{Variable}`
- Condiciones con comparaciones y operadores `y`, `o`, `no`
- Matemáticas básicas: suma, resta, multiplicación, división y paréntesis.

## Ejemplo compatible con el runtime actual
```grafiscript
Crear variable Vida = 100
Sumar 25 a Vida
Mostrar "Vida: {Vida}"
Si Vida > 0 entonces
    Mostrar "El jugador sigue vivo"
Si_no
    Mostrar "Fin del juego"
Fin_si
Repetir 3 veces
    Mostrar "Construyendo..."
Fin_repetir
```

## Diseño objetivo (no implementado aún)
- Sintaxis formal, lexer/parser/AST; errores con ubicación y sugerencias.
- Tipos explícitos e inferencia; funciones, retorno, módulos, clases/interfaces, genéricos.
- Concurrencia y gestión segura de memoria.
- IR y backend nativo/bytecode; optimizaciones.
- Bibliotecas para juegos 2D: escenas, sprites, animación, entrada, audio, colisiones, partículas y fluidos.
- Editor, formateador, depurador, pruebas y gestor de paquetes en español.

La especificación debe actualizarse junto al runtime y tests. No introducir comandos nuevos como si fueran compatibles hasta implementarlos y probarlos.


## Studio PC: intérprete experimental de Python (no sustituye el runtime C++)

La interfaz PC incluye un intérprete independiente de pruebas que reconoce un subconjunto: variables, asignación, sumar/restar, Mostrar, Si/Si_no, Repetir, Mientras y expresiones. Tiene límites de repetición y profundidad. Este intérprete no debe confundirse con el runtime C++ compartido ni considerarse compatibilidad oficial del lenguaje. La sintaxis y las pruebas deben converger antes de fusionar runtimes.

## Incremento actual: fundamentos y juego 2D mínimo

La rama experimental de Studio PC implementa en su intérprete Python:
- constantes, declaraciones con tipo básico (numero/texto/booleano/lista/diccionario), variables, asignación y operaciones;
- funciones con parámetros y `Retornar`, entrada con proveedor de entrada, comentarios de línea;
- expresiones, listas/diccionarios, condiciones, bucles con límites;
- estado de juego de prueba: crear objeto/jugador, mover a coordenadas, asignar sprite por nombre, consultar posición y cambiar escena.

Ejemplo de esta versión experimental:
```grafiscript
Crear constante Velocidad = 4
Crear numero Vida = 100
Crear jugador Heroe
Mover Heroe a 20, 40
Cambiar sprite de Heroe a "hero.png"

Funcion Doble(valor)
    Retornar valor * 2
Fin_funcion

Crear variable Puntos = Doble(5)
Mostrar "Puntos: {Puntos}"
Mostrar posición de Heroe
```

No es aún un juego ejecutable/renderizado: estos comandos de juego modifican estado de simulación del intérprete, no mueven un sprite visible en el motor C++/SDL. No hay callbacks/eventos de teclado, colisiones físicas ni audio conectados. Esta implementación es experimental y no es el runtime C++ oficial.


## Incremento del motor 2D conectado a Grafisript C++

El motor `src/core/engine_2d.hpp` añade aceleración, fricción horizontal, estado de suelo, colisiones por eje, visibilidad y cámara con suavizado. Grafisript C++ incluye instrucciones `Aceleracion Objeto = X, Y`, `Friccion Objeto = valor`, `Visible Objeto = Verdadero/Falso` y `Actualizar fisica = segundos`. La simulación por instrucción divide el tiempo en pasos aproximados de 1/60 s y usa el límite interno del motor.

Este incremento no equivale a integración completa de entrada, render de sprites ni juego interactivo. Se agregaron pruebas C++ y pasos CMake/CTest al workflow, pero la ejecución CI para el último cambio de workflow todavía está pendiente de confirmación.
