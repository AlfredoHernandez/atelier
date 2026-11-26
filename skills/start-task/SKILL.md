---
name: start-task
description: Prepara el trabajo en un proyecto del registro de Atelier antes de programar. Elige el proyecto, lee su AGENTS.md, actualiza la rama principal y crea la rama de la tarea. Úsala cuando el usuario quiera empezar una feature, un fix o un ticket.
---

# Start task

Deja el proyecto listo para empezar. Termina con la rama creada: no escribe código, no hace commits y no hace push.

Necesitas saber qué tarea es: una descripción o un ticket. Si falta, pregunta.

Si un paso falla o no puedes continuar, detente y explica por qué. No lo arregles descartando, guardando con `stash` o reescribiendo trabajo.

## 1. Elegir el proyecto

Lee `config/repositories.local.json` en la raíz de Atelier.

- Usa el proyecto que nombró el usuario.
- Si no nombró ninguno y hay más de uno posible, pregunta cuál.
- Si el proyecto no está en el registro, propón `./scripts/add-project.sh <remote>`.
- Si su carpeta no existe o no tiene `.git`, avisa y detente. Sin `.git`, git actuaría sobre el repo de Atelier. No lo clones ni lo quites del registro sin permiso.

Del registro toma `path` (relativa a la raíz de Atelier) y `default_branch`.

## 2. Leer sus instrucciones

Lee completo `<path>/AGENTS.md` con la herramienta de lectura de archivos, antes de cambiar nada.

- Si no existe, propón crearlo y detente.
- Si falta la sección `## Project commands` o un dato que la tarea necesita, pregunta. No inventes comandos.

## 3. Revisar el estado

Todos los comandos de git llevan `git -C <path>`.

```bash
git -C <path> status --short --branch
```

- Si hay cambios sin commit o archivos nuevos, muéstralos y pregunta qué hacer.
- Si dice `HEAD (no branch)`, detente y pregunta. Al cambiar de rama, sus commits podrían quedar fuera de toda rama.
- Si la rama actual no es `default_branch`, dilo y busca sus commits propios con `git -C <path> log --oneline <default_branch>..HEAD`. Si hay alguno, pregunta antes de salir de ella.

## 4. Obtener el ticket (opcional)

Solo si `Tickets` es `linear` y el usuario dio un ticket: léelo con el conector de Linear. No cambies su estado.

Sin ticket, sin conector o con `Tickets: none`, usa la descripción del usuario y continúa.

## 5. Actualizar la rama principal

```bash
git -C <path> switch <default_branch>
git -C <path> pull --ff-only
```

Si `pull --ff-only` falla, detente. No hagas merge, rebase ni reset por tu cuenta.

Después, ejecuta otra vez `git -C <path> status --short --branch`. Si dice `ahead`, detente y pregunta: esos commits sin push entrarían en la nueva rama.

## 6. Crear la rama

En los comandos, `<rama>` es el nombre completo: `<tipo>/<descripcion>`. La descripción va en inglés, en minúsculas y con guiones. Que sea corta.

- Tipo: `feature` para algo nuevo, `fix` para un error, `chore` para mantenimiento y `docs` para documentación.
- Con ticket: `<tipo>/<ID>-<descripcion>`. El ID se escribe como en Linear.

Antes de crearla, comprueba que no exista ni en local ni en el remoto:

```bash
git -C <path> branch --all --list "<rama>" "origin/<rama>"
```

Si ya existe, pregunta si se continúa en ella o se usa otro nombre. Para continuar, usa `switch` sin `-c`. Si solo está en el remoto, git crea la rama local unida a la remota:

```bash
git -C <path> switch <rama>
```

Si la rama local sigue una rama remota, actualízala con `git -C <path> pull --ff-only`.

Si no existe, créala:

```bash
git -C <path> switch -c <rama>
```

## 7. Informar

Di en pocas líneas:

- El proyecto y su carpeta.
- La rama, si es nueva o ya existía, y su último commit.
- La plataforma y los comandos que usarás. Marca los que estén en `none` o falten.
- Cualquier aviso de los pasos anteriores.

Si el usuario ya pidió la implementación, continúa con ella. Si no, espera.
