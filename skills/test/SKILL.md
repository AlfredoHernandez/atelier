---
name: test
description: Corre los tests de un proyecto del registro de Atelier con los comandos de su AGENTS.md. Primero los rápidos; los lentos solo antes del PR. Úsala cuando el usuario pida correr tests o comprobar que algo sigue funcionando.
---

# Test

Corre los tests y di con exactitud qué pasó.

## 1. Preparar

Sigue "Trabajar en un proyecto" del `AGENTS.md` de Atelier. Usa `Fast tests` y `Slow tests` de `## Project commands`.

Si el comando que necesitas falta, o `Fast tests` está en `none`, pregunta. No inventes un comando.

Para escribir o cambiar tests, sigue la regla de la plataforma.

## 2. Elegir qué correr

1. Si hay tests nuevos o cambiados, corre primero solo esos. Parte del comando `Fast tests` y limita qué tests ejecuta.
2. Después, corre todos los tests rápidos.
3. Corre `Slow tests` solo antes del PR, cuando la feature esté lista, o si el usuario los pide.

Si `Slow tests` es `none`, dilo cuando tocaría correrlos.

## 3. Ejecutar

Desde la raíz del proyecto, con la salida en un log en la carpeta temporal, fuera de Atelier, por ejemplo `${TMPDIR:-/tmp}/atelier-<proyecto>-test.log`:

```bash
(cd <path> && set -o pipefail && <comando>) > <log> 2>&1; echo "exit $?"
```

Los paréntesis dejan tu terminal en la carpeta donde estaba. `pipefail` conserva el fallo cuando el comando tiene una tubería (`|`). No agregues tuberías después: el código de salida debe ser el del comando.

Un código de salida 0 no basta. Busca en el log cuántos tests se ejecutaron: con un filtro equivocado, un comando puede terminar bien sin correr ninguno. Si no se ejecutó ninguno, no lo des por bueno.

Puede haber un resumen por cada framework de tests. Revisa todos: en `xcodebuild`, "Executed 0 tests" es el de XCTest y no cuenta los de Swift Testing, que aparecen en "Test run with N tests".

## 4. Si algo falla

- Distingue entre un error de compilación y un test que falla. Para el primero, corrige como dice el paso 3 de la skill `build`, pero comprueba con el mismo comando de tests: `Build` puede no compilar los tests.
- Lee el mensaje y el test antes de cambiar código.
- No cambies, desactives ni borres un test solo para que pase. Si crees que el test está mal, explica por qué y pregunta.
- Si un test a veces pasa y a veces falla, dilo. No lo repitas hasta que salga bien.

Corrige el código solo si el usuario pidió que los tests pasen o si el fallo viene de tu cambio. Si no, informa.

## 5. Informar

Di qué comandos corriste, cuántos tests se ejecutaron, cuántos fallaron y por qué, y qué no corriste.
