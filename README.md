# Atelier

Workspace personal para desarrollar apps iOS, Android y KMP (Kotlin Multiplatform) con agentes de IA: Claude Code y Cursor.

Estado: fase 3 en construcción. Hay reglas, scripts, hooks y las primeras skills.

## Skills

- `start-task`: elige un proyecto del registro, lee su `AGENTS.md`, actualiza la rama principal y crea la rama de la tarea.
- `build`: compila un proyecto y corrige los errores de compilación.
- `test`: corre primero los tests rápidos. Los lentos, solo antes del PR.
- `format`: da formato solo a los archivos cambiados.

Los comandos de cada proyecto salen de su `AGENTS.md`.

## Empezar

Necesitas `git`, `jq` y `python3`.

```bash
./setup.sh
```

```bash
./scripts/add-project.sh <remote> [--name <nombre>]
```

El proyecto se clona en `repositories/`. Lo que no tiene commit y push no llega al clon. Los archivos ignorados por git tampoco.

## Hooks

Un hook es un script que se ejecuta solo. `setup.sh` los instala en Atelier, sin tocar tu configuración de usuario.

- Pide permiso antes de `git push --force`, `reset --hard`, `clean -f` y `add -A`.
- Rechaza commits con textos de atribución.
- No deja editar un proyecto sin leer antes su `AGENTS.md`.

Los detalles y límites están en la [ADR 0003](docs/adr/0003-hooks.md).

## Revisar

```bash
./scripts/doctor.sh
```

```bash
python3 -m unittest discover -s tests
```

## Documentos

- [Plan de diseño](docs/plan.md)
- [Decisiones](docs/adr/)
