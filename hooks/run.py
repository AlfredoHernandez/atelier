"""Entrada única de los hooks de Claude Code y Cursor.

Nunca sale con el código 2: un fallo interno no debe bloquear la herramienta.
"""

import json
import os
import sys

from atelier_hooks.events import adapter_for
from atelier_hooks.policies import evaluate


def main():
    payload = json.load(sys.stdin)
    adapter = adapter_for(payload)
    event = adapter.parse(payload)
    root = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    output = adapter.render(evaluate(event, root) if event else None)
    if output:
        print(output)


if __name__ == "__main__":
    main()
