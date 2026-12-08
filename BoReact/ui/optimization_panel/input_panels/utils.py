import os, json
from pathlib import Path
from BoReact.utils import file_key

from dataclasses import dataclass, field
from typing import Dict

def get_cache_path():
    base = Path(os.getenv("LOCALAPPDATA") or Path.home() / ".local/share")
    appdir = base / "BoReact" / "BayesianOptimization"
    appdir.mkdir(parents=True, exist_ok=True)
    return appdir / "settings_cache.json"

def load_cache():
    cache_file = get_cache_path()
    if cache_file.exists():
        try:
            return json.loads(cache_file.read_text())
        except Exception:
            return {}
    return {}

def save_cache(cache):
    cache_file = get_cache_path()
    cache_file.write_text(json.dumps(cache, indent=2))


def update_cache(filepath: str, cfg: dict):
    """
    Update the persistent cache for a given Excel file.

    - If the cache file does not exist, it is created.
    - If the file key is not yet in the cache, a new entry is added.
    - If the file key exists and the settings changed, the entry is updated.
    - Other entries remain untouched.
    """
    cache = load_cache()
    key = file_key(filepath)
    print("CACHE SAVE NOW")
    print(cache)
    print(key)
    print(cfg)
    if key not in cache:
        # brand new entry
        cache[key] = cfg
        save_cache(cache)
    elif cache[key] != cfg:
        # update existing entry with new settings
        cache[key] = cfg
        save_cache(cache)

@dataclass
class AcqFuncClass:
    name: str
    param: Dict[str, float] = field(default_factory=dict)

@dataclass
class TransferLearningClass:
    name: str
    param: Dict[str, float] = field(default_factory=dict)
