# 0002. Compartir reglas entre Claude Code y Cursor

Fecha: 2026-11-25. Estado: aceptada. Falta comprobar Cursor.

## Contexto

Cada herramienta lee las reglas en su propio formato. No queremos dos copias editables. Las reglas globales viven en `~/.claude/CLAUDE.md`.

## Decisión

- **Reglas del workspace:** `AGENTS.md`. Cursor lo lee directo. `CLAUDE.md` solo lo importa.
- **Reglas por plataforma:** un archivo en `rules/`, con `paths` (Claude Code) y `globs` (Cursor). Se conecta con symlinks: `.claude/rules/<n>.md` y `.cursor/rules/<n>.mdc`.
- **Reglas globales:** no se copian. `AGENTS.md` pide leer `~/.claude/CLAUDE.md` si no está en el contexto.
- **Comentarios:** no hay `rules/comments.md`. La regla ya está en las reglas globales.
- `AGENTS.md` también pide leer la regla de plataforma, por si la herramienta no la carga sola.

## Consecuencias

- `doctor.sh` revisa los symlinks y que `paths` y `globs` digan lo mismo.
- `globs` es un texto separado por comas, en el mismo orden que `paths`.

## Comprobado

Claude Code 2.1.329:

- Carga `AGENTS.md` al inicio.
- Carga `rules/swift.md` por symlink al leer un `.swift` dentro de `repositories/`, aunque git lo ignore.
- No carga ningún `CLAUDE.md` que esté en la carpeta temporal de una sesión. Las pruebas se hacen fuera de ella.

## Por comprobar en Cursor

La documentación no lo dice:

- Si sigue los symlinks de reglas y skills.
- Si muestra las skills dos veces, porque también lee `.claude/skills`.
- Si lee `~/.claude/CLAUDE.md`.

La documentación dice que el CLI de Cursor no lee agentes de la carpeta de usuario.
