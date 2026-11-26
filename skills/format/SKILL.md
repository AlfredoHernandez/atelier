---
name: format
description: Da formato solo a los archivos cambiados de un proyecto del registro de Atelier, con el comando de su AGENTS.md. Úsala cuando el usuario pida formatear el código.
---

# Format

Da formato a los archivos que cambiaste, y a ningún otro.

## 1. Preparar

Sigue "Trabajar en un proyecto" del `AGENTS.md` de Atelier. Usa el comando `Format` de `## Project commands`.

Si falta, pregunta. Si es `none`, dilo y termina. No uses otro formateador ni formatees todo el proyecto.

Si la carpeta del proyecto no tiene `.git`, detente: git actuaría sobre el repo de Atelier.

## 2. Guardar el estado

Todos los comandos de git llevan `git -C <path>`.

```bash
git -C <path> status --short --untracked-files=all
```

Esa lista son los archivos cambiados sin commit. Los cambios ya guardados en la rama también cuentan:

```bash
git -C <path> diff --name-only <default_branch>...HEAD
```

`default_branch` está en el registro. Si las dos listas están vacías, no hay nada que formatear.

Copia los archivos de las dos listas que existan, con sus carpetas, a una carpeta temporal nueva fuera de Atelier. Así podrás ver solo lo que cambió el formateador.

## 3. Formatear

Antes de ejecutar nada, comprueba que el comando `Format` solo elige archivos de esas listas. Si elegiría otros o todo el proyecto, no lo ejecutes y avisa.

Un error común es comparar contra `<default_branch>`. Si esa rama avanzó, el comando también elige archivos que solo cambiaron allí. Hay que comparar desde `git merge-base <default_branch> HEAD`, el punto donde nació la rama.

Después, ejecútalo sin cambiarlo, desde la raíz del proyecto, con el log en la carpeta temporal, fuera de Atelier:

```bash
(cd <path> && set -o pipefail && <comando>) > <log> 2>&1; echo "exit $?"
```

Si el código de salida no es 0, detente y muestra el error del log. Que no cambie ningún archivo no demuestra que el formato esté bien.

## 4. Comprobar

Repite `git -C <path> status --short --untracked-files=all`.

Si aparece un archivo que no estaba en ninguna de las dos listas, detente y muéstralo. No lo deshagas sin permiso.

Compara cada archivo con su copia:

```bash
git diff --no-index -- <copia> <archivo>
```

No uses `git diff` sin `--no-index` para esto: mezcla los cambios que ya había y no muestra los archivos nuevos. Si el formateador cambió código y no solo el formato, compila y corre los tests rápidos.

## 5. Informar

Di qué archivos cambió el formato. Si el formateador usa una configuración de fuera del repo, dilo: en otra máquina el resultado puede ser distinto.
