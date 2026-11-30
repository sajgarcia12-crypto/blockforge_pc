# Auditoría de Grafisript PC — 30/11/2026 (revisión y correcciones)

Revisión de los runtimes Python PC y C++. La auditoría inicial registró **14 hallazgos**. Esta ronda implementó correcciones para 8 y mantiene 6 pendientes de paridad/funcionalidad nativa. Los resultados de CI se deben consultar antes de considerar la reparación cerrada.

## Corregidos en código (8/14)

1. **Variables inexistentes ya no se convierten en texto literal:** se reporta variable no definida. También se valida interpolación `{Nombre}`.
2. **Presupuesto de instrucciones compartido por llamadas anidadas:** funciones no reinician el contador interno; cada llamada externa de ciclo de vida recibe presupuesto nuevo.
3. **Repeticiones decimales:** rechazadas, no truncadas.
4. **Repeticiones negativas y fuera de rango:** rechazadas con mensaje que exige entero 0–10000.
5. **Variables tipadas:** reasignaciones y operaciones Sumar/Restar respetan tipo y finitud.
6. **Declaraciones tipadas duplicadas:** ahora producen diagnóstico en lugar de ignorarse.
7. **Valores numéricos no finitos:** rechazados en expresiones, aritmética, coordenadas, tamaños, física, gravedad, aceleración, velocidad y salto; propiedades numéricas iniciales de escena también se validan.
8. **Comentarios C++ `//` y bloques `/*...*/`:** reconocimiento corregido. Conteo de Repetir en C++ también exige entero finito en rango.

## Anti-fallas / recuperación segura

- **Rollback de escena** si un script falla al inicializar o durante un frame.
- **Restauración de variables** al fallar una actualización.
- **Aislamiento (quarantine):** se desactiva y retira el runtime defectuoso para que no se repita el crash cada frame.
- **Scripts de otros objetos continúan** ejecutándose aunque uno falle.
- **Referencias a scripts inexistentes se desactivan** para no generar el mismo error repetidamente.
- **Registro de recuperación:** script, error, acción tomada y sugerencia de reparación.
- **Mensajes de ayuda** para variables, tipos, operaciones, repeticiones y comandos desconocidos.

No se reescribe el código del usuario automáticamente cuando no se conoce su intención. La autocorrección consiste en revertir el estado inestable, aislar el script y dejar diagnóstico; la corrección de código debe ser explícita y segura.

## Pendiente (6/14)

9. Funciones y retorno equivalentes en C++.
10. Constantes y declaraciones tipadas completas en C++.
11. (Corregido arriba) Comentarios de línea C++ — falta que CI confirme pruebas.
12. Listas C++ con tipos/elementos y parsing completo comparable a Python.
13. Coerción y tipos de entrada del usuario consistentes entre runtimes.
14. Host de scripts C++ con ciclo `Al_iniciar/Actualizar(delta)` y scripts adjuntos por objeto.

## Pruebas agregadas

- Variables inexistentes y texto interpolado.
- Tipos, duplicados, finitud y operaciones aritméticas.
- Repeticiones decimales/negativas.
- Presupuesto de instrucciones en llamadas anidadas.
- Argumentos con comas en strings, nesting y delimitadores inválidos.
- Rollback de inicialización y frame, quarantine, y scripts sanos que siguen funcionando.
- C++: comentarios y conteos de repetición.

**Estado de cierre:** correcciones subidas a la rama `feature/editor-ui-reference`; CI de Python, C++, Windows y Linux todavía debe completar con éxito para darlo por verificado.
