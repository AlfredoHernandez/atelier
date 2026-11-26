---
name: build
description: Compila un proyecto del registro de Atelier con el comando de su AGENTS.md y corrige los errores de compilación. Úsala cuando el usuario pida compilar un proyecto o arreglar un build que falla.
---

# Build

Compila el proyecto y corrige los errores hasta que compile.

## 1. Preparar

Sigue "Trabajar en un proyecto" del `AGENTS.md` de Atelier. Usa el comando `Build` de `## Project commands`.

Si falta o está en `none`, pregunta. No inventes un comando.

## 2. Compilar

Ejecuta el comando desde la raíz del proyecto. Guarda la salida en un log en la carpeta temporal, fuera de Atelier, por ejemplo `${TMPDIR:-/tmp}/atelier-<proyecto>-build.log`:

```bash
(cd <path> && set -o pipefail && <comando>) > <log> 2>&1; echo "exit $?"
```

Los paréntesis dejan tu terminal en la carpeta donde estaba. `pipefail` conserva el fallo cuando el comando tiene una tubería (`|`). No agregues tuberías después: el código de salida debe ser el del comando.

El código de salida decide si compiló. `Build` puede no compilar los tests: si el error está en un archivo de tests, compruébalo con el comando de tests.

Si falla, busca los errores en el log. Empieza por el primero: los demás pueden ser su consecuencia.

Si el fallo no viene del código (falta un simulador, un SDK, una herramienta o una firma), explica la causa y pregunta.

## 3. Corregir

- Corrige la causa con el cambio más pequeño.
- No ocultes el error: no borres código ni tests, no desactives avisos o revisiones y no fuerces tipos solo para que compile.
- Pregunta antes de cambiar dependencias, firma, ajustes del proyecto, versiones mínimas o plataformas.
- Vuelve a compilar después de cada corrección.

Si el mismo error sigue después de 3 intentos, detente y explica qué probaste.

## 4. Informar

Di el comando que usaste, si compiló, qué corregiste y qué queda pendiente. Menciona los avisos nuevos que vengan de tus cambios.
