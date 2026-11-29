# BlockForge Studio PC — actualización experimental

## Ejecutar en Windows
Requiere Python 3.11+. En PowerShell, desde la raíz del repositorio:
```powershell
py -m pip install -r requirements.txt
py studio_pc/blockforge_studio.py
```

## Componentes ordenados
- `studio_pc/blockforge_studio.py`: interfaz principal en español.
- `studio_pc/core/grafisript_runtime.py`: intérprete experimental con variables, Mostrar, Cambiar, Sumar/Restar, Si/Si_no, Repetir, Mientras, expresiones y límites de seguridad.
- `studio_pc/core/scene_model.py`: modelos base de escena/objeto serializable.
- `studio_pc/core/sprite_animation.py`: modelo de fotogramas.
- `studio_pc/core/audio_assets.py`: validación de formatos.
- `docs/Grafisript-v0.1.md`: sintaxis/estado del lenguaje.
- `tests/test_grafiscript_runtime.py`: pruebas unitarias de base.

## Funciones presentes (experimentales)
Escena visual de muestra, taller de sprites 32×32, importación/exportación PNG, fotogramas y reproducción simple, importación de recursos y copia al proyecto cuando está abierto, editor de Grafisript conectado al intérprete experimental, nodos arrastrables con enlaces visuales, guardado JSON.

## No terminado
No es todavía un motor de juegos completo ni equivalente a motores comerciales: escenas/inspector son demostrativos; nodos no producen código ni comportamiento; el runtime no está conectado al C++ previo ni tiene compatibilidad completa; audio no reproduce; líquido no se simula; física, colisiones reales, partículas, atlas y exportación de juegos faltan. No se ha compilado ni probado en Windows. No se ha creado EXE.
