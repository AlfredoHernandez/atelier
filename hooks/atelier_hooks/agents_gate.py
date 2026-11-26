import hashlib
import os
import shutil

from .decision import deny

PROJECTS = "repositories"


def _digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


class AgentsGate:
    """Cada sesión, y cada subagente, tiene su propio contexto y debe leer por sí mismo."""

    def __init__(self, root):
        self._root = os.path.realpath(root)
        self._state = os.path.join(self._root, ".state", "agents-read")

    def record_read(self, path, session, agent):
        target = os.path.realpath(path)
        for project in self._projects():
            if os.path.realpath(self._agents_file(project)) == target:
                marker = self._marker(project, session, agent)
                os.makedirs(os.path.dirname(marker), exist_ok=True)
                open(marker, "w").close()

    def check_edit(self, path, session, agent):
        project = self._project_of(path)
        if project is None or path.lower().endswith(".md"):
            return None
        name = "{}/{}/AGENTS.md".format(PROJECTS, project)
        if not os.path.isfile(self._agents_file(project)):
            return deny(
                "Atelier: el proyecto no tiene AGENTS.md. Antes de editar código, "
                "propón al usuario crear {} y léelo.".format(name)
            )
        if os.path.exists(self._marker(project, session, agent)):
            return None
        return deny("Atelier: lee primero {} con la herramienta de lectura y repite la edición.".format(name))

    def reset(self, session):
        shutil.rmtree(self._session_folder(session), ignore_errors=True)

    def _projects(self):
        try:
            return os.listdir(os.path.join(self._root, PROJECTS))
        except FileNotFoundError:
            return []

    def _project_of(self, path):
        parts = os.path.relpath(os.path.realpath(path), self._root).split(os.sep)
        # macOS no distingue mayúsculas en las rutas.
        if len(parts) < 3 or parts[0].lower() != PROJECTS:
            return None
        return parts[1]

    def _agents_file(self, project):
        return os.path.join(self._root, PROJECTS, project, "AGENTS.md")

    def _session_folder(self, session):
        return os.path.join(self._state, _digest(session))

    def _marker(self, project, session, agent):
        return os.path.join(self._session_folder(session), _digest(agent), project)
