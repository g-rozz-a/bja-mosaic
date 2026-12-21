"""Projects saved as JSON files in the data folder. Photos are never stored."""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

from .models import Project

ID_RE = re.compile(r"^[a-f0-9]{32}$")


class NotFound(Exception):
    pass


class ProjectStore:
    def __init__(self, data_dir: Path) -> None:
        self.dir = data_dir / "projects"
        self.dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _path(self, project_id: str) -> Path:
        if not ID_RE.match(project_id):
            raise NotFound(project_id)
        return self.dir / f"{project_id}.json"

    @staticmethod
    def new_id() -> str:
        return secrets.token_hex(16)

    @staticmethod
    def now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def list(self) -> list[Project]:
        out = []
        for p in self.dir.glob("*.json"):
            if ID_RE.match(p.stem):
                try:
                    out.append(Project.model_validate_json(p.read_text(encoding="utf-8")))
                except ValueError:
                    continue  # skip damaged files rather than break the list
        return sorted(out, key=lambda pr: pr.updated, reverse=True)

    def get(self, project_id: str) -> Project:
        path = self._path(project_id)
        if not path.exists():
            raise NotFound(project_id)
        return Project.model_validate_json(path.read_text(encoding="utf-8"))

    def save(self, project: Project) -> Project:
        path = self._path(project.id)
        tmp = path.with_suffix(".tmp")
        with self._lock:
            tmp.write_text(json.dumps(project.model_dump(mode="json"), indent=1), encoding="utf-8")
            os.replace(tmp, path)
        return project

    def delete(self, project_id: str) -> None:
        path = self._path(project_id)
        if not path.exists():
            raise NotFound(project_id)
        path.unlink()
