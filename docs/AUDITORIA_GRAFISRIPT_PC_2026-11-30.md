# Auditoría de Grafisript PC — 30/11/2026 (revisión integral)

La auditoría inicial registró 14 hallazgos. En esta ronda, **9 se corrigieron completamente en código**, **3 se ampliaron parcialmente** y **2 quedan pendientes por diferencias de arquitectura/paridad**. Las últimas validaciones de CI deben completarse para cerrar la ronda.

## Corregidos (9/14)

1. **Variables inexistentes:** ya no se interpretan como texto literal; se reporta variable no definida. Interpolación `{Nombre}` también se valida.
2. **Presupuesto de instrucciones en funciones:** llamadas anidadas comparten el contador; ejecución externa reinicia su presupuesto.
3. **Repeticiones decimales:** rechazadas, no truncadas.
4. **Repeticiones negativas/fuera de rango:** rechazadas; rango entero 0–10000.
5. **Tipos de variables Python:** reasignación, Sumar/Restar e input respetan tipos y finitud.
6. **Declaraciones tipadas duplicadas:** generan error visible.
7. **Valores no finitos Python:** rechazados en variables iniciales, expresiones, aritmética, coordenadas, tamaños y física.
8. **Comentarios C++ `//` y `/*...*/`:** reconocimiento corregido.
9. **Funciones C++ y Retornar:** añadido registro de funciones, llamadas, argumentos, retorno de valores, variables globales, scope de parámetros/locales y límite de profundidad.

## Parcialmente mejorados (3)

10. **Constantes y variables tipadas C++:** ahora soporta constantes inmutables, numero/texto/booleano y listas tipadas, con validación de asignación; falta tipo diccionario completo.
12. **Listas C++:** parsing de comas dentro de strings y literales numéricos/booleanos mejorado; la lista nativa todavía representa elementos como texto y no iguala la lista mixta recursiva de Python.
13. **Entrada C++:** coerción para número, texto, booleano y lista; faltan tipos/diccionarios equivalentes al runtime Python.

## Pendientes de arquitectura (2)

8. **Paridad completa entre runtimes:** no existe todavía una tabla única de comandos/contratos compartida entre Python PC y C++.
14. **Host C++ de scripts adjuntos por objeto:** el runtime nativo no tiene un host completo equivalente con `Al_iniciar`, `Actualizar(delta)`, cuarentena por objeto y sincronización de escenas. El PC Python sí tiene ese host.

## Anti-fallas / recuperación segura

- Rollback de escena al fallar inicio o actualización de un script.
- Restauración de variables del frame fallido.
- Desactivación y aislamiento del script fallido para evitar crash repetido.
- Los otros scripts continúan.
- Enlaces a scripts inexistentes se desactivan automáticamente.
- Registro de incidente con error, acción y sugerencia.
- Consola independiente restaura la escena ante fallos y muestra mensaje de recuperación.
- Delta inválido del motor se cambia a 0; delta excesivo se limita a 0.25 s.
- Inputs numéricos no finitos se descartan.
- Runtime C++ reinicia el presupuesto de instrucciones en cada ejecución y tiene límites de profundidad.

El motor no reescribe código automáticamente cuando no puede determinar la intención; la recuperación segura restaura estado, aísla y diagnostica. Esto evita “arreglos” que cambien silenciosamente el programa.

## Pruebas añadidas

- Python: 105 pruebas en el último ciclo validado antes de los cambios finales.
- Regresión de variables, tipos, duplicados, finitud, operaciones, repeticiones, argumentos y errores.
- Host: rollback de inicio/frame, scripts fallidos aislados, scripts sanos continúan, delta/input sanitizados.
- C++: comentarios, repeticiones, funciones/retornos, tipos, constantes, listas, input y finitud del motor 2D.

**Estado:** correcciones en la rama `feature/editor-ui-reference`. No declarar cierre final hasta que la última ejecución de CI (validación editor PC + builds Linux/Windows) termine en verde.
