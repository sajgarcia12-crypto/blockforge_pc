# BlockForge PC

Proyecto de escritorio independiente de BlockForge Android.

## Componentes
- Aplicación Windows nativa en C++20: `src/main.cpp`.
- Motor 2D y runtime Grafisript: `src/core/`.
- Pruebas: `tests/`.
- Proyectos de ejemplo: `examples/`.
- Prototipo SDL2 independiente: `desktop/` y `BlockForge_Studio.cpp`.

## Compilar en Windows
Requiere CMake 3.24 y Visual Studio 2022 con herramientas C++.

```powershell
cmake -S . -B build -A x64
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
```

El ejecutable principal se genera como `BlockForge_PC.exe`.

## Estado
Esta es una base/prototipo en desarrollo. Algunas funciones documentadas son contratos o planes y no implican que ya estén implementadas. El prototipo SDL2 requiere SDL2 y tiene instrucciones separadas en `desktop/README.md`.

## Separación de plataformas
Este repositorio contiene el trabajo específico de PC. Android conserva su propio proyecto, interfaz, empaquetado y herramientas móviles. El código de Grafisript que sea compartido se sincronizará de forma explícita y compatible, no mediante copias automáticas que sobrescriban una plataforma.
