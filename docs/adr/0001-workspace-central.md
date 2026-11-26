# 0001. Usar un workspace central

Fecha: 2026-11-25. Estado: aceptada.

## Contexto

Atelier necesita compartir skills, reglas y hooks entre varios proyectos personales.

## Opciones

- **A. Instalar a nivel de usuario.** Es más simple, pero las skills aparecen en todos los proyectos.
- **B. Workspace central.** El agente se abre en la raíz de Atelier y los proyectos viven en `repositories/`.

## Decisión

Opción B.

## Consecuencias

- Todo queda aislado, con un solo lugar para reglas, memoria y configuración.
- Hace falta un registro de proyectos, reglas de rutas y un hook que obligue a leer el `AGENTS.md` de cada proyecto.
- Los proyectos se clonan en `repositories/`. Las carpetas actuales no se mueven ni se borran.
