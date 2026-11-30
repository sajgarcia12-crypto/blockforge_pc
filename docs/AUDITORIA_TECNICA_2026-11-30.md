# Auditoría técnica de BlockForge Studio PC
Fecha: 30 de noviembre de 2026
Rama revisada: `feature/editor-ui-reference`

## Objetivo

Dejar de sumar funciones aisladas y conseguir un flujo verificable para crear, guardar, ejecutar y probar un juego 2D. Esta auditoría distingue entre código presente, integración real y comportamiento probado.

## Referencias técnicas consultadas

- Unity — tutorial de introducción de Imphenzia: interfaz, Scene/Game, Hierarchy, Inspector, GameObjects, Transform, Components, colliders, Play, Update y FixedUpdate.
  https://www.youtube.com/watch?v=pwZpJzpE2lQ
- Codingbutter — construcción de un motor 2D con Entity Component System: entidades, componentes, consultas, sistemas, actualización y renderizado.
  https://www.youtube.com/watch?v=n4ewWlgmNd8
- Game Engine Series — añadir/quitar escenas y sistema Undo/Redo:
  https://www.youtube.com/watch?v=JkzkayZ6_o0
- jdh — recorrido de un motor C++ propio: managers, componentes, eventos, datos de nivel, renderer y gestión de recursos:
  https://www.youtube.com/watch?v=u8wrPlpeO5A
- Godot — nodos, escenas reutilizables y árbol de escena:
  https://docs.godotengine.org/en/stable/getting_started/step_by_step/nodes_and_scenes.html
- Godot — Inspector sincronizado con el elemento seleccionado:
  https://docs.godotengine.org/en/stable/tutorials/editor/inspector_dock.html
- Godot — física a frecuencia fija:
  https://docs.godotengine.org/en/stable/tutorials/physics/physics_introduction.html
- Unity — FixedUpdate para operaciones físicas:
  https://docs.unity3d.com/2023.1/Documentation/ScriptReference/MonoBehaviour.FixedUpdate.html

Nota de verificación: se pudieron consultar los metadatos, descripciones y capítulos indexados de los vídeos y contrastarlos con documentación oficial. La reproducción directa de YouTube no estuvo disponible en este entorno.

## Arquitectura real encontrada

1. `studio_pc/blockforge_studio.py` es el editor de escritorio Tkinter.
2. `studio_pc/core/grafisript_runtime.py` es un intérprete Python experimental que el editor utiliza para scripts y vista previa.
3. `src/core/grafisript.hpp` es otro intérprete, escrito en C++.
4. `src/core/engine_2d.hpp` contiene un modelo 2D C++ propio.
5. `src/main.cpp` contiene una interfaz Win32 para Windows; en Linux, el mismo ejecutable raíz es una aplicación de consola.
6. `BlockForge_Studio.cpp` y `desktop/CMakeLists.txt` corresponden a un prototipo SDL2 independiente, no al mismo editor Grafisript.

**Conclusión:** hay varias aplicaciones y dos runtimes de Grafisript. No existe todavía una única ruta de ejecución compartida por todas las plataformas.

## Hallazgos prioritarios

### P0 — Dos runtimes que no garantizan el mismo comportamiento

El editor Python ejecuta `studio_pc/core/grafisript_runtime.py`, mientras que la aplicación C++ ejecuta `src/core/grafisript.hpp`. Las implementaciones tienen comandos, tipos y capacidades diferentes. Un script que funciona en una no queda automáticamente validado en la otra.

**Solución necesaria:** definir un contrato único de Grafisript, compartir pruebas de compatibilidad y escoger un único runtime de producción. El otro debe convertirse en herramienta de pruebas o eliminarse de la ruta de usuario.

### P0 — Las compilaciones no representan la misma aplicación

La ruta CMake raíz produce una interfaz Win32 muy básica en Windows y una CLI en Linux. El editor visual completo se empaqueta desde Python con PyInstaller. El prototipo SDL2 es otro programa separado.

**Solución necesaria:** declarar cuál es la aplicación oficial de PC y crear un único flujo de empaquetado para Windows y Linux. No publicar los prototipos como si fueran el mismo producto.

### P1 — Sprite aceptado por Grafisript, pero no dibujado por el preview C++

El runtime C++ guarda la ruta en `Objeto::sprite`, pero el dibujo de la ventana Win32 pinta rectángulos de color y no carga esa imagen. Por tanto, asignar un sprite en ese camino no lo muestra.

**Solución necesaria:** implementar un gestor de recursos y un SpriteRenderer real, con carga, caché, validación de rutas y liberación de texturas. La vista Python ya tiene una ruta de dibujo de imágenes, pero no sustituye la integración C++.

### P1 — Los scripts adjuntos se recrean y ejecutan desde cero en cada tick

En `start_scene_preview()`, el bucle crea un nuevo `Runtime` por script y por fotograma. Eso reinicia las variables del script y vuelve a ejecutar todas sus instrucciones, incluso comandos con efectos secundarios.

**Solución necesaria:** instancias persistentes de script por objeto, estado de variables por instancia y eventos de ciclo de vida separados. No ejecutar todo el archivo como si fuera un evento de actualización.

### P1 — Física duplicada

Hay una física AABB en `studio_pc/core/physics2d.py` y otra implementación diferente en `src/core/engine_2d.hpp`. Sus propiedades, hitboxes y reglas no son equivalentes.

**Solución necesaria:** una sola implementación de física para el juego publicado. El editor debe visualizar y editar esa misma simulación, no una aproximación diferente.

### P1 — Modelo de escena plano

El mundo C++ mantiene una lista plana de objetos. El modelo Python `scene_model.py` tampoco implementa un árbol de nodos con relaciones padre/hijo. Esto limita composición, jerarquía y reutilización de escenas.

**Solución necesaria:** nodos con ID estable, padre e hijos, y componentes separados.

### P2 — Falta un sistema general de eventos

El preview C++ reconoce por nombre al objeto `Jugador` y aplica controles especiales. No existe un sistema general de entrada/eventos conectado a todos los objetos y scripts.

**Solución necesaria:** InputMap configurable y eventos como inicio, actualización, física, colisión, entrada de tecla y cambio de escena.

## Arquitectura objetivo

- **Escena:** árbol serializable de nodos con ID estable, nombre, padre e hijos.
- **Componentes:** Transform2D, SpriteRenderer, PhysicsBody2D, Collider2D, Script, AudioSource, Camera2D y ParticleEmitter.
- **Grafisript:** API de alto nivel en español que opera sobre nodos y componentes mediante el runtime único.
- **Ciclo de vida:** `Al iniciar`, `Cada fotograma`, `Cada paso de física`, `Al colisionar` y eventos de entrada.
- **Bucle:** entrada y lógica de juego por fotograma; física con acumulador fijo (por ejemplo, 60 pasos por segundo); renderizado independiente e interpolado.
- **Recursos:** rutas relativas al proyecto, importación validada, caché y recursos compartidos.
- **Persistencia:** un formato versionado para proyecto, escenas, nodos, componentes, scripts y recursos.
- **Pruebas:** ejecutar el mismo conjunto de ejemplos Grafisript en todos los builds y probar un proyecto completo de extremo a extremo.

## Orden de reconstrucción

1. Congelar nuevas funciones y fijar el contrato del runtime y de las escenas.
2. Unificar la ejecución de Grafisript y la física.
3. Conectar el renderizador con los recursos reales: sprites, animaciones y partículas.
4. Añadir jerarquía, componentes y eventos persistentes.
5. Asegurar guardado, carga y recuperación de escenas y proyectos.
6. Crear un juego 2D pequeño desde proyecto vacío y comprobar todo el recorrido.
7. Publicar builds solo después de superar las pruebas de Windows y Linux.

## Criterio para declarar una función terminada

Una función solo se considera terminada cuando:
- existe en el runtime oficial;
- está conectada al editor y al juego en ejecución;
- tiene una prueba automática;
- se ha probado en un proyecto real;
- guarda y vuelve a cargar correctamente cuando corresponda;
- funciona en los builds de Windows y Linux.
