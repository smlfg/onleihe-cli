"""Lokale Konfiguration, Zustand und Cache mit privaten Rechten."""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any


def _xdg(env_name: str, fallback: str) -> Path:
    value = os.environ.get(env_name)
    if value:
        return Path(value).expanduser()
    return Path.home() / fallback


def config_dir() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / "onleihe-cli"


def state_dir() -> Path:
    return _xdg("XDG_STATE_HOME", ".local/state") / "onleihe-cli"


def cache_dir() -> Path:
    return _xdg("XDG_CACHE_HOME", ".cache") / "onleihe-cli"


def config_path() -> Path:
    return config_dir() / "config"


def state_path() -> Path:
    return state_dir() / "state.json"


def ensure_private_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass
    return path


def _load(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(path: Path, data: dict[str, Any]) -> None:
    ensure_private_dir(path.parent)
    fd, temporary = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temporary, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def load_config() -> dict[str, Any]:
    return _load(config_path())


def save_config(data: dict[str, Any]) -> None:
    _save(config_path(), data)


@contextmanager
def config_lock():
    path = ensure_private_dir(config_dir()) / ".config.lock"
    with path.open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def load_state() -> dict[str, Any]:
    state = _load(state_path())
    if not isinstance(state.get("watch"), list):
        state["watch"] = []
    return state


def save_state(data: dict[str, Any]) -> None:
    _save(state_path(), data)


def load_cache(name: str) -> dict[str, Any]:
    return _load(cache_dir() / name)


def save_cache(name: str, data: dict[str, Any]) -> None:
    _save(cache_dir() / name, data)


def clear_auth(config: dict[str, Any]) -> dict[str, Any]:
    for key in (
        "access_token",
        "refresh_token",
        "username",
        "uid",
        "pid",
        "email",
    ):
        config.pop(key, None)
    return config
