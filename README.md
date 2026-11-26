# Atelier

Workspace personal para desarrollar apps iOS, Android y KMP (Kotlin Multiplatform) con agentes de IA: Claude Code y Cursor.

Estado: fase 1. Hay reglas y scripts. Todavía no hay skills ni hooks.

## Empezar

Necesitas `git`, `jq` y `python3`.

```bash
./setup.sh
```

```bash
./scripts/add-project.sh <remote> [--name <nombre>]
```

El proyecto se clona en `repositories/`. Lo que no tiene commit y push no llega al clon. Los archivos ignorados por git tampoco.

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
