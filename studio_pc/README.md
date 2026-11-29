# BlockForge Studio PC — prototipo de interfaz 0.1

Interfaz de escritorio en español para iniciar la renovación del editor PC. Es código fuente; todavía no es el editor completo ni sustituye el runtime C++.

## Funciones del prototipo
- Ventanas y pestañas: Escena 2D, Taller de sprites, El Grafisript, Editor de nodos y Recursos.
- Editor pixel-art de 32×32, paleta, pincel, borrador, importar y exportar PNG.
- Timeline de fotogramas: crear, duplicar, eliminar; FPS editable (la reproducción aún no está conectada).
- Importación de imágenes, fondos y sonidos, registro en la lista de recursos.
- Escena visual de maqueta e inspector de propiedades de muestra.
- Nodos visuales que se agregan y arrastran (todavía no ejecutan lógica ni conectan cables).
- Editor de código con snippets y ejecutor de interfaz limitado.
- Guardado local como `Proyecto.blockforge.json` y `main.grafi`.

## Instalar y ejecutar en Windows
1. Instalar Python 3.11+ desde python.org y marcar la opción para agregarlo al PATH.
2. Abrir PowerShell en esta carpeta.
3. Ejecutar:
   `py -m pip install -r requirements.txt`
4. Ejecutar:
   `py studio_pc/blockforge_studio.py`

## Limitaciones visibles
- El runtime C++ completo aún no está conectado a esta interfaz; el botón ejecutar es un demostrador parcial y no debe usarse como validador del lenguaje.
- No hay aún reproducción de animación, conexión de nodos, físicas, sistema de líquidos ni exportación de juego.
- Importar recursos registra rutas; todavía no copia automáticamente los archivos al proyecto ni los empaqueta.
- La escena, inspector y panel de nodos son prototipos de interfaz.
- No se ha probado en Windows ni compilado/paquetado; esta entrega no genera EXE/APK.

## Próxima implementación
1. Integrar el runtime C++ Grafisript a la interfaz (sin duplicar intérpretes).
2. Convertir nodos en lógica ejecutable y conexiones.
3. Añadir importación/copia de assets, atlas de sprites y animación reproducible.
4. Scene editor real con selección, transformaciones y colisiones.
5. Audio, partículas y líquido 2D.
6. Exportación del proyecto/juego a Windows.
