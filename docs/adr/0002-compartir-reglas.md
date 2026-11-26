# 0002. Compartir reglas entre Claude Code y Cursor

Fecha: 2026-11-25. Estado: aceptada. Comprobada en Claude Code y en el CLI de Cursor. La app de Cursor, solo en parte.

## Contexto

Cada herramienta lee las reglas en su propio formato. No queremos dos copias editables. Las reglas globales viven en `~/.claude/CLAUDE.md`.

## Decisión

- **Reglas del workspace:** `AGENTS.md`. Cursor lo lee directo. `CLAUDE.md` solo lo importa.
- **Reglas por plataforma:** un archivo en `rules/`, con `paths` (Claude Code) y `globs` (Cursor). Se conecta con symlinks: `.claude/rules/<n>.md` y `.cursor/rules/<n>.mdc`.
- **Reglas globales:** no se copian. `AGENTS.md` pide leer `~/.claude/CLAUDE.md` si no está en el contexto.
- **Agentes:** no se copian ni se enlazan. `AGENTS.md` pide leer `~/.claude/agents/<nombre>.md` si la herramienta no ofrece el agente.
- **Comentarios:** no hay `rules/comments.md`. La regla ya está en las reglas globales.
- `AGENTS.md` también pide leer la regla de plataforma, por si la herramienta no la carga sola.

## Consecuencias

- `doctor.sh` revisa los symlinks y que `paths` y `globs` digan lo mismo.
- `globs` es un texto separado por comas, en el mismo orden que `paths`.

## Comprobado

Claude Code 2.1.329:

- Carga `AGENTS.md` al inicio.
- Carga `rules/swift.md` por symlink al leer un `.swift` dentro de `repositories/`, aunque git lo ignore.
- Ofrece una skill que está en `skills/`, por el symlink `.claude/skills`.
- No carga ningún `CLAUDE.md` que esté en la carpeta temporal de una sesión. Las pruebas se hacen fuera de ella.

CLI de Cursor 2026.11.22:

- Carga `AGENTS.md` al inicio.
- Sigue los symlinks de `.cursor/rules/`.
- Carga la regla de Swift al leer un `.swift`, también dentro de `repositories/`.
- Sigue el symlink `.cursor/skills` y muestra cada skill una sola vez.
- No carga solo `~/.claude/CLAUDE.md` ni los agentes de `~/.claude/agents/`.
- Con la indicación de `AGENTS.md`, leyó los dos cuando una tarea los necesitaba.
- Pide marcar la carpeta como de confianza antes de trabajar.

En Cursor, las reglas globales y los agentes dependen de que el agente siga `AGENTS.md`. No está garantizado.

App de Cursor:

- Carga `AGENTS.md`: en un chat nuevo respondió el comando de los tests sin mostrar lecturas ni búsquedas.

## Por comprobar

- En la app de Cursor: reglas por plataforma, skills, reglas globales y agentes. Según la documentación, el editor sí lee `~/.claude/agents/`.
