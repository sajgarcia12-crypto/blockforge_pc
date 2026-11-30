# Contrato del lenguaje Grafisript (base de compatibilidad)

Este documento reúne las construcciones definidas en la guía de Grafisript. Especifica el comportamiento esperado; **no significa que todas estén implementadas todavía**.

## 1. Categorías / bloques de datos
Conservar las barras y el bloque único de llaves. Los nombres dentro son elementos de la categoría.

```grafisript
/Enemigo/
{
    Guardia
    Jefe
}

/Dinero/
{
    Monedas
    Gemas
}

/Interfas/
{
    Texto_puntuacion
    Boton_inicio
}
```
Aceptar `/Interfaz/` como alias opcional, pero preservar `/Interfas/` al guardar archivos antiguos.

## 2. Texto
```grafisript
Poner_texto: ("¡Hola, mundo!")
Poner_texto: ("Vida: {Vida}")
```
Las comillas no ejecutan por sí solas. La interpolación `{NombreVariable}` se resuelve en tiempo de ejecución.

## 3. Variables y tipos
```grafisript
Crear variable Vida = 100
Cambiar Vida = 80
Sumar 10 a Vida
Restar 5 a Vida
```
Tipos mínimos: texto, entero, decimal, booleano (Verdadero/Falso), lista y vacío. Detectar errores de tipo con número de línea.

## 4. Entrada, salida y listas
```grafisript
Preguntar "¿Cómo te llamas?" y guardar en Nombre
Mostrar Nombre
Crear lista Inventario = ["Llave", "Mapa", "Poción"]
Añadir "Moneda" a Inventario
Quitar "Mapa" de Inventario
```
La entrada debe usar un adaptador de interfaz; nunca bloquear el hilo de renderizado.

## 5. Condiciones y bucles
```grafisript
Si Vida > 0 entonces
    Poner_texto: ("Sigues con vida")
Si_no
    Poner_texto: ("Fin")
Fin_si

Repetir 5 veces
    Sumar 1 a Vida
Fin_repetir

Mientras Vida > 0
    Restar 1 a Vida
Fin_mientras
```
Soportar comparaciones =, >, <, >=, <= y operadores lógicos y, o, no. Añadir límite configurable de iteraciones/tiempo para evitar bloqueos.

## 6. Grupos de objetos
Inspirado en el sistema de grupos de Godot, los objetos pueden pertenecer a grupos con nombre para organizarlos y consultarlos sin depender de nombres individuales.

```grafisript
Crear objeto Jugador
Crear objeto Guardia
Añadir Jugador al grupo "Personajes"
Añadir Guardia al grupo "Personajes"
Mostrar grupo "Personajes"
Quitar Guardia del grupo "Personajes"
```

Añadir un objeto que ya pertenece al grupo no duplica su entrada. Quitar un miembro inexistente no produce error. Consultar un grupo vacío devuelve una salida vacía. Los grupos son etiquetas de organización; no crean todavía señales, jerarquías ni componentes.

## 7. Funciones
```grafisript
Funcion Duplicar Numero
    Devolver Numero * 2
Fin_funcion
```
Soportar parámetros, ámbito local y Devolver. Informar de funciones inexistentes y argumentos incorrectos.

## 8. Eventos
Eventos documentados: `Al_iniciar`, `Al_pulsar`, `Al_cambiar`, `Al_recibir_dato`, `Al_terminar`, `Al_ocurrir_error`, `Al_matar_enemigos`.
También conservar compatibilidad con los nombres históricos `Poner_texto_al_matar_enemigos` y `Poner_texto_al_conseguir_cosas_del_enemigo` si aparecen en proyectos.
Los eventos se registran como manejadores y los dispara el motor; no se ejecutan inmediatamente al cargar el script.

## 9. Archivos, módulos y datos
```grafisript
Guardar Nombre en "usuario.txt"
Leer "usuario.txt" y guardar en Nombre
Crear carpeta "Datos"
Usar modulo Matematicas
Sumar_todo(Ventas)
```
Restringir rutas al directorio del proyecto (bloquear .., rutas absolutas no autorizadas y enlaces fuera del proyecto). Los módulos Archivos, Ventanas, Internet, Sonido, Imágenes, Datos y Juegos requieren APIs reales; declarar explícitamente cualquier módulo aún no disponible.

## 10. Matemáticas y comentarios
Operadores: +, -, *, /. Funciones previstas: raíz cuadrada y redondear. Comentarios con #. Cierres de bloques: Fin_si, Fin_repetir, Fin_mientras, Fin_funcion, Fin_evento y Fin_para.

## 11. Automatización
```grafisript
Para cada Archivo en Carpeta "Informes"
    Mostrar Archivo
Fin_para
```

## 12. Errores
Cada error debe indicar archivo y línea, describir el problema en español y sugerir una corrección cuando sea posible. No continuar ejecutando tras un error fatal.


## 13. Ciclo de vida de scripts en el juego (Studio PC)

Los scripts asignados a objetos ya no se deben ejecutar desde cero en cada fotograma. En la prueba de escena de Studio PC, cada script asignado se inicializa una vez y conserva sus variables durante la partida.

- El código de nivel superior se ejecuta una vez al iniciar la prueba.
- `Al_iniciar()` es opcional y se llama una vez después de la inicialización.
- `Actualizar(delta)` es opcional y se llama en cada fotograma. Puede recibir cero parámetros o uno (el tiempo transcurrido en segundos).
- Las variables globales conservan sus cambios entre llamadas a `Actualizar`; los parámetros y variables locales no se filtran al ámbito global.
- Las variables de entrada disponibles en `Actualizar` son `Delta`, `Tiempo`, `Tecla_Izquierda`, `Tecla_Derecha` y `Tecla_Saltar`.
- Los cambios que haga el intérprete sobre los objetos se sincronizan con la escena que se está ejecutando. Los cambios de física se devuelven al intérprete antes del siguiente fotograma.

Ejemplo de movimiento horizontal:

```grafisript
Funcion Al_iniciar()
    Velocidad Jugador = 0, 0
Fin_funcion

Funcion Actualizar(delta)
    Si Tecla_Derecha entonces
        Velocidad Jugador = 220, 0
    Si_no
        Si Tecla_Izquierda entonces
            Velocidad Jugador = -220, 0
        Si_no
            Velocidad Jugador = 0, 0
        Fin_si
    Fin_si
Fin_funcion
```

El objeto llamado `Jugador` debe existir en la escena y tener este script asignado. La integración descrita corresponde a la prueba de escena del editor PC; no implica que el runtime C++ independiente ya tenga el mismo ciclo de vida.
