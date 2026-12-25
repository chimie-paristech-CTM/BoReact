import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict
from uuid import uuid4

from BoReact.utils import file_key


def get_cache_path():
    base = Path(os.getenv("LOCALAPPDATA") or Path.home() / ".local/share")
    appdir = base / "BoReact" / "BayesianOptimization"
    appdir.mkdir(parents=True, exist_ok=True)
    return appdir / "settings_cache.json"


def load_cache():
    path = get_cache_path()
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(cache, dict):
            raise ValueError("Invalid settings cache")
        return cache
    except FileNotFoundError:
        return {}
    except ValueError:
        # Keep the original file for recovery rather than overwriting every dataset.
        backup = path.with_suffix(f".{uuid4().hex}.corrupt")
        path.rename(backup)
        logging.warning("Invalid settings cache moved to %s", backup)
        return {}


def update_cache(filepath: str, cfg: dict):
    try:
        cache = load_cache()
        cache[file_key(filepath)] = cfg
        path = get_cache_path()
        tmp = path.with_suffix(f".{uuid4().hex}.tmp")
        try:
            tmp.write_text(json.dumps(cache, indent=2), encoding="utf-8")
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    except OSError:
        logging.exception("Could not save settings for %s", filepath)


@dataclass
class AcqFuncClass:
    name: str
    param: Dict[str, float] = field(default_factory=dict)

@dataclass
class TransferLearningClass:
    name: str
    param: Dict[str, float] = field(default_factory=dict)
