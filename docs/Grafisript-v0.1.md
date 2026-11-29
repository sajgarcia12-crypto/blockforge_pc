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
