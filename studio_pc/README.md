# BlockForge Studio PC

Aplicación de escritorio de creación de juegos 2D en desarrollo.

## Ejecutable de Windows (sin instalar Python)
1. Abre la pestaña **Actions** del repositorio.
2. Ejecuta el flujo **Construir BlockForge Studio para Windows**.
3. Al terminar correctamente, descarga el artefacto **BlockForge-Studio-Windows**.
4. Extrae el ZIP y abre `BlockForge-Studio.exe`.

El ejecutable incluye el entorno necesario para iniciar la aplicación. El usuario final no necesita instalar Python.

## Ejecutar desde el código fuente
Para desarrollo, se puede ejecutar con Python 3.11+:
```powershell
py -m pip install -r requirements.txt
py studio_pc/blockforge_studio.py
```

## Recursos predeterminados
Los recursos incluidos en `studio_pc/recursos_predeterminados` se empaquetan dentro del ejecutable. Los proyectos guardan sus propios recursos dentro de su carpeta.

## Estado del proyecto
BlockForge Studio PC continúa en desarrollo. La creación del ejecutable no significa que todas las herramientas del motor estén completas ni que se haya validado en todos los equipos. Cada compilación debe probarse en Windows antes de distribuirla.

## Ejecutable de Linux (sin instalar Python)
1. Abre la pestaña **Actions** del repositorio.
2. Ejecuta o espera el flujo **Construir BlockForge Studio para Linux**.
3. Cuando termine correctamente, descarga el artefacto **BlockForge-Studio-Linux**.
4. Extrae el ejecutable, dale permiso de ejecución si el sistema lo solicita y ejecútalo.

La compilación Linux empaqueta el programa con PyInstaller en un ejecutable independiente. El usuario no necesita instalar Python, aunque Tkinter/GUI del sistema y compatibilidad de distribución de Linux pueden variar según la versión.
