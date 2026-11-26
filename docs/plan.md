# Plan de diseño: Atelier

Fecha: 2026-11-25. Estado: decisiones aprobadas; en construcción.
Nombre del repo: `atelier`.

## 1. Objetivo

Un repo pequeño que enseña al agente tu forma de trabajar en proyectos personales: iOS, Android y KMP.

Funciona con Claude Code y Cursor.

**No es objetivo:** backend, web ni flujos pensados para equipos grandes.

## 2. Principios

1. **Pequeño.** Una skill nueva entra solo si hiciste esa tarea a mano 2 o 3 veces.
2. **Una sola fuente de verdad.** Cada regla se escribe una vez.
3. **Hooks para lo crítico.** Un hook es un script que se ejecuta solo. Las reglas en texto se pueden olvidar.
4. **Todo lo externo es opcional.** Sin Linear, Figma o Firebase, el flujo sigue funcionando.
5. **Escrito desde cero.** Ver la sección 3.

## 3. Reglas de origen

- Todo se escribe desde cero, a partir de necesidades propias.
- Las skills de terceros se instalan desde su fuente original, después de revisar su licencia.
- El repo no incluye nombres, URLs, IDs ni datos de ningún empleador o cliente.

## 4. Decisión tomada: workspace central (opción B)

Abres el agente en la raíz de Atelier. Tus proyectos viven dentro de `repositories/`, que git ignora. Cada proyecto sigue siendo un repo de git separado.

La otra opción (instalar las skills en tu carpeta de usuario) se descartó el 2026-11-25.

**Ventajas:** todo está aislado. Las skills solo aparecen dentro de Atelier. Hay un solo lugar para reglas, memoria y configuración.

**Costos:** hace falta un registro de proyectos, reglas de rutas y un hook más.

### Cómo entra un proyecto

- Un proyecto nuevo o publicado en GitHub se **clona** en `repositories/<nombre>/`.
- Tu carpeta actual del proyecto **no se mueve ni se borra** de forma automática.
- Antes de clonar, revisa la carpeta actual: lo que no tiene commit y push no llega al clon. Los archivos ignorados por git (por ejemplo claves o configuración local) tampoco.
- Después de migrar, trabaja en una sola copia para no confundirte.
- No usar symlinks hacia carpetas externas en la v1. Pueden confundir a las herramientas y a los hooks.

### Registro de proyectos

`config/repositories.local.json` (ignorado por git) tiene una entrada por proyecto:

- `name`: nombre corto.
- `remote`: dirección en GitHub.
- `path`: carpeta dentro de `repositories/`.
- `default_branch`: rama principal.

La plataforma y los comandos **no** van aquí. Van en el `AGENTS.md` de cada proyecto.

### Reglas para no mezclar repos

- Antes de cualquier comando de git, confirmar en qué repo está. Usar `git -C <ruta>`.
- Un cambio de Atelier y un cambio de un proyecto nunca van en el mismo commit.
- Antes de editar un proyecto, el agente lee su `AGENTS.md`. No contar con que se cargue solo desde la raíz de Atelier.
- Las skills, hooks y ajustes propios de un proyecto pueden no cargarse en una sesión abierta en la raíz. **Por comprobar** en Claude Code y en Cursor.

## 5. No duplicar lo que ya tienes

En esta máquina, Claude Code ya ofrece estos agentes: `code-review`, `git-commit-messages`, `pr-description`, `release-notes`, `design-patterns`, `babysit`, `swift-testing`, `swift-tdd-architect`, `swift-test-doubles-architect`, `swift-docs`, `kotlin-testing`, `kotlin-tdd-architect` y `kotlin-test-doubles-architect`.

También tienes reglas globales en `~/.claude/CLAUDE.md` (commits, PRs, releases, simuladores, calidad y TDD).

Por eso:
- Las skills nuevas **llaman** a esos agentes. No repiten su contenido.
- En la v1, los agentes y las reglas globales **se quedan donde están**. Claude Code los usa dentro de Atelier y fuera de él.
- El `AGENTS.md` de Atelier solo agrega lo propio del workspace. No copia las reglas globales.
- **Por comprobar:** qué agentes y reglas globales ve Cursor. Si le faltan, decidir en la fase 1 cómo compartirlos sin copiarlos.
- Algunas skills visibles hoy vienen de plugins u otros repos. Revisar que las de la sección 7 no repitan nombres.

## 6. Estructura propuesta

```text
atelier/
  README.md
  AGENTS.md            reglas del workspace (fuente única)
  CLAUDE.md            adaptador: solo importa AGENTS.md
  setup.sh             configuración local e instalación de hooks; se puede repetir
  skills/<nombre>/SKILL.md
  .claude/skills  ->   ../skills
  .cursor/skills  ->   ../skills
  rules/               reglas por plataforma: swift, kotlin, comentarios
  hooks/
  config/
    workspace.template.json
    repositories.template.json
    *.local.json       ignorados por git
  templates/           AGENTS.md para un proyecto (ios, android, kmp)
  scripts/doctor.sh    revisa que todo esté bien
  scripts/add-project.sh   clona un proyecto y lo registra
  memories/knowledge/  ignorado por git
  repositories/        tus proyectos, ignorado por git
  tests/               tests de hooks y scripts
  docs/adr/            decisiones (ADR: nota corta con una decisión y su motivo)
```

Cada herramienta lee las reglas por plataforma en su propio formato. En la fase 1 hay que decidir cómo conectar `rules/` con las dos, sin tener dos copias editables.

### El `AGENTS.md` de cada proyecto

Cada proyecto declara sus datos. Así las skills son genéricas.

```markdown
## Project commands
- Platform: ios | android | kmp
- Build: <comando>
- Fast tests: <comando>
- Slow tests: <comando>
- Format: <comando, solo archivos cambiados>
- Tickets: linear | none
- CI: github-actions | xcode-cloud | none
```

## 7. Skills

### Versión 1 (el flujo básico)

| Skill | Qué hace | Usa |
|---|---|---|
| `start-task` | Elige el proyecto del registro, lee su `AGENTS.md` y crea la rama. Con ticket de Linear o solo con una descripción | git, Linear opcional |
| `commit` | Commits atómicos (un cambio lógico por commit) | agente `git-commit-messages` |
| `build` | Compila y corrige errores | `xcodebuild` o Gradle |
| `test` | Tests rápidos primero. Los lentos solo antes del PR | `xcodebuild` o Gradle |
| `format` | Formatea solo los archivos cambiados | swiftformat, ktlint |
| `finish-feature` | Tests, revisión, push con tu permiso y PR | `code-review`, `pr-description`, `gh` |
| `device` | Elige un simulador o emulador ya instalado | `simctl`, `adb`, `android` CLI |

### Versión 2 (cuando la v1 funcione)

| Skill | Qué hace |
|---|---|
| `release` | Rama `release/X.Y.Z`, CHANGELOG, y tag desde el commit subido a la tienda |
| `ci-check` | Lee fallos de GitHub Actions y Xcode Cloud. Falta definir cómo leer Xcode Cloud |
| `record-demo` | Capturas y video con simulador o emulador y ffmpeg |
| `verify-feature` | Recorre una feature y escribe un reporte de aprobado o fallo |
| `figma-screen` | Pantalla en SwiftUI o Compose desde Figma. Opcional |
| `firebase` | Remote config y Crashlytics |

Para limpiar ramas o revisar PRs, usa primero tus reglas y el agente `babysit`. No crees una skill todavía.

Agregar un proyecto es un script (`add-project.sh`), no una skill.

**Meta:** menos de 15 skills propias.

## 8. Hooks

| Hook | Qué hace | Fase |
|---|---|---|
| Git seguro | Bloquea `push --force`, `reset --hard`, `clean -f` y `git add -A` sin permiso | 2 |
| Sin atribución | Rechaza `Co-Authored-By` y textos "Generated with" en commits | 2 |
| Leer `AGENTS.md` primero | Bloquea editar código en `repositories/<nombre>/` si la sesión no leyó el `AGENTS.md` de ese proyecto | 2 |
| Formato | Después de editar, formatea solo ese archivo | Más tarde, y solo si hace falta |

- Los hooks se instalan solo en la configuración local de Atelier. No cambian tu configuración de usuario.
- El hook de `AGENTS.md` solo comprueba que el archivo se leyó. No comprueba que el agente siga las reglas.
- Un hook filtra errores comunes. No es una barrera de seguridad completa.
- Claude Code y Cursor tienen formatos de hooks distintos. Una sola lógica, con un adaptador pequeño para cada uno. Hay que comprobar el formato actual de Cursor antes de escribirlo.
- **Lenguaje:** Python solo para hooks, sin librerías externas. Bash para scripts. Sin Node. El agente puede leer JSON, y con Python es fácil escribir tests.

## 9. Memoria

- **Conocimiento:** en `memories/knowledge/<proyecto>/` de Atelier. Git lo ignora, así que necesita una copia de seguridad aparte. Si una nota sirve a cualquiera que abra el proyecto, va en `docs/` del proyecto.
- **Preferencias tuyas:** las generales siguen en tu configuración global. Las del workspace van en el `AGENTS.md` de Atelier.
- **Notas por ticket y diario:** no en la v1. Se agregan si las echas de menos.
- El inicio de sesión debe ser corto. Meta: `AGENTS.md` de Atelier de menos de 100 líneas.

## 10. Reglas de trabajo

- **Ramas:** por defecto, una rama en la carpeta actual.
- **Worktrees:** solo cuando los pides, por ejemplo para dos tareas en paralelo. Así coincide con tu regla global y los puedes seguir usando.
- **TDD:** tests rápidos en cada paso. Tests lentos antes del PR.
- **Push:** cuando la feature está lista.
- **Comentarios en código:** cero por defecto.
- **Releases:** tus reglas actuales para App Store y Google Play.

## 11. Integraciones opcionales

| Integración | Cómo se usa | Si no está |
|---|---|---|
| Linear | Conector MCP (MCP: forma estándar de conectar herramientas al agente). Lee el ticket y cambia su estado con tus reglas | Rama `feature/<descripcion>` y PR sin ID |
| Figma | Conector MCP | Usa una captura o una descripción |
| CodeGraph | Si existe `.codegraph/` | Búsqueda normal |
| Firebase | Solo en proyectos que lo usan | Se ignora |

## 12. Fases

| Fase | Trabajo | Terminada cuando |
|---|---|---|
| 0 | Crear el repo | Repo nuevo con README, `.gitignore` y la primera ADR (opción B) |
| 1 | `AGENTS.md`, adaptadores, `setup.sh`, registro, `add-project.sh`, `doctor.sh` | Claude Code y Cursor cargan las reglas, y un proyecto de prueba está clonado y registrado |
| 2 | Tres hooks con tests | Los tests pasan y cada hook bloquea un caso real en las dos herramientas |
| 3 | Skills v1 en iOS | Una feature real va desde `start-task` hasta el PR |
| 4 | Soporte Android y KMP | Lo mismo en un proyecto Android y en uno KMP |
| 5 | Skills v2 y opcionales | Cada una se usó en una tarea real |

En las fases 1 a 5 no hace falta migrar todos tus proyectos. Entra cada uno cuando lo vas a usar.

### Cómo probar Atelier

- Tests unitarios para hooks y scripts. Primero el test, después el código.
- Un script que revisa que cada `SKILL.md` tenga `name` y `description`, y que los enlaces existan.
- `setup.sh` y `add-project.sh` se prueban en una carpeta temporal.
- Los dos scripts avisan y no sobrescriben archivos ni carpetas que ya existen.

## 13. Riesgos

| Riesgo | Cómo reducirlo |
|---|---|
| Atelier crece demasiado | Principio 1 y la meta de 15 skills |
| Reglas repetidas o contrarias con tu configuración global | Sección 5 |
| Cursor y Claude Code se comportan distinto | Probar las dos al final de cada fase |
| Un comando se ejecuta en el repo equivocado | Reglas de la sección 4 y `git -C` |
| El `AGENTS.md` de un proyecto no se carga | Lectura obligatoria y hook |
| Se pierde trabajo al migrar un proyecto | Clonar, no mover. Revisar antes lo que no está en GitHub |
| `git clean -fdx` en Atelier borra proyectos, memoria y configuración ignorados | El hook de git seguro lo bloquea. No ejecutarlo a mano en Atelier |

## 14. Decisiones

Todas tomadas el 2026-11-25:
1. Opción B: workspace central.
2. Nombre: `Atelier` (repo `atelier`).
3. Worktrees solo cuando los pides.
4. Hooks en Python, sin librerías externas.
5. El repo empieza como privado.
