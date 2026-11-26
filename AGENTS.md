# Atelier

Workspace personal para apps iOS, Android y KMP. Aquí solo están las reglas propias del workspace.

## Reglas globales

Las reglas generales (idioma, commits, PRs, releases, simuladores, calidad, TDD y comentarios) viven en `~/.claude/CLAUDE.md`. Si no están ya en tu contexto, lee ese archivo antes de trabajar. No las copies aquí.

## Agentes

Los agentes viven en `~/.claude/agents/`. Si un flujo pide uno y tu herramienta no lo ofrece, lee `~/.claude/agents/<nombre>.md` y sigue sus instrucciones. No los copies aquí.

## Mapa

- `repositories/<nombre>/`: proyectos. Cada uno es un repo de git separado. Atelier los ignora.
- `config/repositories.local.json`: registro de proyectos (`name`, `remote`, `path`, `default_branch`).
- `rules/`: reglas por plataforma.
- `hooks/`: bloquean errores comunes. Si uno bloquea algo, no busques otra forma de hacerlo: sigue su mensaje o pregunta.
- `skills/`: skills propias.
- `memories/knowledge/<proyecto>/`: notas de cada proyecto. Git las ignora.
- `docs/plan.md`: plan de diseño. `docs/adr/`: decisiones.

## Trabajar en un proyecto

1. Busca el proyecto en el registro. Para agregar uno: `./scripts/add-project.sh <remote>`.
2. Antes de editar, lee `repositories/<nombre>/AGENTS.md`. No cuentes con que se cargue solo.
3. Los comandos y la plataforma del proyecto están en ese archivo. Si faltan, pregunta.
4. Antes de editar código, lee la regla de la plataforma si no está en tu contexto: `rules/swift.md` o `rules/kotlin.md`.
5. Las skills, hooks y ajustes propios del proyecto pueden no cargarse en una sesión abierta en la raíz.

## No mezclar repos

- Antes de un comando de git, confirma en qué repo está. Para un proyecto usa `git -C repositories/<nombre>`.
- Un cambio de Atelier y un cambio de un proyecto nunca van en el mismo commit.
- No ejecutes `git clean -fdx` en Atelier: borra proyectos, memoria y configuración local.
- No uses symlinks hacia carpetas fuera de Atelier.

## Memoria

- Una nota que sirve a cualquiera que abra el proyecto va en `docs/` del proyecto.
- El resto va en `memories/knowledge/<proyecto>/`.

## Cambiar Atelier

- Una skill nueva entra solo si la tarea se hizo a mano 2 o 3 veces.
- Sin nombres, URLs, IDs ni datos de empleadores o clientes.
- Las skills y reglas se escriben desde cero. Las de terceros se instalan desde su fuente original, después de revisar la licencia.
- Tests: `python3 -m unittest discover -s tests`
- Revisión del workspace: `./scripts/doctor.sh`
