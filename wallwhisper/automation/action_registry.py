"""Allowlisted action registry preventing arbitrary code execution from imported profiles."""

from __future__ import annotations

import logging
import subprocess
import sys
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RegisteredAction:
    action_id: str
    label: str
    category: str
    handler: Callable[[dict[str, Any]], bool]


class ActionRegistry:
    """Executes only explicitly registered, user-approved local actions."""

    def __init__(self) -> None:
        self._actions: dict[str, RegisteredAction] = {}
        self.register("app.noop", "No Action", "System", lambda _args: True)
        self.register("url.open", "Open Website", "System", self._open_url)
        self.register("file.open", "Open Selected File", "System", self._open_file)

    def register(
        self,
        action_id: str,
        label: str,
        category: str,
        handler: Callable[[dict[str, Any]], bool],
    ) -> None:
        self._actions[action_id] = RegisteredAction(action_id, label, category, handler)

    def list_actions(self) -> list[RegisteredAction]:
        return list(self._actions.values())

    def execute(self, action_id: str, args: dict[str, Any] | None = None) -> bool:
        action = self._actions.get(action_id)
        if action is None:
            logger.warning("Blocked unknown/unregistered action: %s", action_id)
            return False
        try:
            return bool(action.handler(args or {}))
        except Exception:
            logger.exception("Action %s failed.", action_id)
            return False

    @staticmethod
    def _open_url(args: dict[str, Any]) -> bool:
        url = str(args.get("url", "")).strip()
        if not (url.startswith("https://") or url.startswith("http://")):
            return False
        return webbrowser.open(url)

    @staticmethod
    def _open_file(args: dict[str, Any]) -> bool:
        raw = str(args.get("path", "")).strip()
        if not raw:
            return False
        p = Path(raw).expanduser()
        if not p.exists():
            return False
        if sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        elif sys.platform == "win32":
            subprocess.Popen(["cmd", "/c", "start", "", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
        return True
