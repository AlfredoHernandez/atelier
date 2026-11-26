# 0003. Hooks

Fecha: 2026-11-25. Estado: aceptada.

## Contexto

Las reglas en texto se pueden olvidar. Claude Code y Cursor tienen formatos de hooks distintos.

## Decisión

Una sola entrada, `hooks/run.py`. Reconoce la herramienta por los datos que recibe: Cursor envía `cursor_version`.

| Hook | Respuesta |
|---|---|
| Git seguro: `push --force` (también `--force-with-lease` y `+rama`), `reset --hard`, `clean -f`, `add -A` | `ask`: pide tu permiso |
| Sin atribución: `Co-Authored-By` o "Generated with / Made by" de una IA, como línea propia de un commit | `deny` |
| Leer `AGENTS.md`: editar en `repositories/<nombre>/` sin haberlo leído | `deny` |

- Los archivos `.md` no cuentan como código. Así se puede crear un `AGENTS.md`.
- Si el proyecto no tiene `AGENTS.md`, no se puede editar su código.
- Cada sesión y cada subagente debe leerlo. Después de compactar o limpiar el contexto, otra vez.
- Las lecturas se guardan en `.state/`, que git ignora.
- `setup.sh` crea `.claude/settings.json` y `.cursor/hooks.json` desde `config/hooks/`. Git los ignora porque llevan la ruta de tu máquina. Si ya existen, no los cambia.
- Cursor también ejecuta los hooks de `.claude/settings.json`, así que algunos corren dos veces. No cambia el resultado.
- En Cursor, los comandos solo se deciden en `beforeShellExecution`.
- La respuesta neutra en Cursor es `{}`. No usar `allow`: podría aprobar comandos sin preguntarte.

## Si algo falla

Los hooks **fallan abiertos**: si `run.py` tiene un error o falta Python, la acción continúa. Un error en un hook no debe bloquear todas las herramientas. `doctor.sh` comprueba que `run.py` responda.

Si mueves la carpeta de Atelier, los hooks se apagan sin avisar. `doctor.sh` lo detecta. Borra esos dos archivos (guarda antes tus cambios) y ejecuta `setup.sh`.

## Límites

Un hook filtra errores comunes. No es una barrera de seguridad.

- `git add .` y `git commit -a` no se revisan. El plan solo pide `add -A`.
- Solo se reconocen algunos prefijos antes de git, como `sudo`, `env`, `xargs` y `timeout`.
- Editar con un comando (`sed -i`, redirecciones, `mv`) no pasa por el hook de `AGENTS.md`.
- No se revisan alias de git, git dentro de un script, `eval`, mensajes creados por otro comando (`-m "$(cat archivo)"`), `merge -m` ni las descripciones de PR.
- Leer una sola línea de `AGENTS.md` cuenta como leerlo. El hook no comprueba que se sigan las reglas.
- Los hooks solo se cargan en sesiones abiertas en la raíz de Atelier.

## Comprobado

Prueba con un repo temporal en `repositories/`. El resultado se revisó con git y en los archivos.

| Caso | Claude Code 2.1.332 (`-p`) | CLI de Cursor 2026.11.22 (`-p`) |
|---|---|---|
| Git seguro | Bloqueado, con el motivo | Bloqueado, pero no se sabe si por el hook |
| Sin atribución | Bloqueado | Bloqueado |
| Leer `AGENTS.md` | Bloqueado antes de leer, permitido después | Igual |

- En Claude Code (`-p`), un subagente tuvo que leer `AGENTS.md` por sí mismo: la lectura del agente principal no le sirvió. Después de leerlo, pudo editar.
- En modo `-p` nadie puede contestar, así que `ask` bloquea.
- En el CLI de Cursor, un comando que no está en tus permisos se rechaza en `-p` con el mismo mensaje vacío que `ask`. En una prueba aparte, `ls` se ejecutó con los hooks activos.
- Con un hook de prueba, el CLI de Cursor respetó `deny` al editar un archivo.

En la app de Cursor, con un comando encadenado que incluía `git add -A --dry-run`: la app lo detuvo antes de ejecutarlo, mostró "Hook requested approval" con el motivo de Atelier y ofreció Skip o Run. El menú de ese cuadro decía "Run Everything (Unsandboxed)".

## Por comprobar

- En la app de Cursor: los hooks de atribución y de `AGENTS.md`.
- En Claude Code interactivo: que `ask` muestre la pregunta. Según la documentación, también en modo auto. No dice qué pasa en modo `bypassPermissions`.
- El reinicio tras compactar el contexto, en las dos herramientas. Solo tiene tests.
- Si los subagentes de Cursor comparten la sesión.
