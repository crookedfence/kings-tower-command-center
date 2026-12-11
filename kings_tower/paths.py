"""Where King's Call lives on this computer.

The strategy package is vendored in this repo. On the laptop it also
lives at ~/kings-call-python, with the real .env and SQLite notebook.
An explicit path always wins, so a wrong path is reported instead of
quietly swapped for the built-in copy.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


def package_root() -> Path:
    return Path(__file__).resolve().parent.parent


def vendored_home() -> Path:
    return package_root() / "vendor" / "kings-call-python"


def valid_home(path: Path) -> bool:
    return (path / "kings_call" / "engine.py").is_file()


def config_path() -> Path:
    override = os.environ.get("KINGS_TOWER_CONFIG")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config" / "kings-tower" / "config.json"


def write_config(data: dict) -> None:
    """Write config.json and keep it private. The phone PIN lives here."""
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    os.chmod(path, 0o600)


def read_config() -> dict:
    path = config_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _clean(value: str | Path) -> Path:
    return Path(value).expanduser().absolute()


def resolve_home(cli: str | None = None) -> tuple[Path, str]:
    """Return (folder, reason).

    reason is one of: cli, env, config, home, vendored.
    """
    if cli:
        return _clean(cli), "cli"
    env = os.environ.get("KINGS_CALL_HOME")
    if env:
        return _clean(env), "env"
    configured = read_config().get("kings_call_home")
    if configured:
        return _clean(str(configured)), "config"
    default = Path.home() / "kings-call-python"
    if valid_home(default):
        return default.absolute(), "home"
    return vendored_home().absolute(), "vendored"
