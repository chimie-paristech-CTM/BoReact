import logging
import os
import numpy as np
import yaml
import json
import platform
from pathlib import Path
import hashlib
import time
import sys
import requests
from urllib.parse import quote
from functools import lru_cache
import shutil
import appdirs

import pubchempy as pcp

def setup_logging(log_dir: str = "logs", log_file: str = "app.log"):
    os.makedirs(log_dir, exist_ok=True)
    full_path = os.path.join(log_dir, log_file)

    logging.basicConfig(
        filename=full_path,
        filemode='w',         # ← add this
        level=logging.INFO,
        format="%(asctime)s %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True             # ← ensure this config actually takes effect
    )


def load_yaml(path):
    with open(path, 'r', encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _make_serializable(obj):
    """Recursively convert numpy arrays & scalars to Python lists & ints/floats."""
    if isinstance(obj, dict):
        return {k: _make_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [ _make_serializable(v) for v in obj ]
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, (np.generic,)):
        return obj.item()
    else:
        return obj



def detect_nist_path() -> Path:
    """
    Locate the NISTDEMO root directory by probing OS‐specific default locations only.
    Raises FileNotFoundError if none of the standard paths exist.
    """
    system = platform.system()
    if system == "Windows":
        # Most common Windows install drives
        candidates = [
            Path(r"C:\NIST14"),
            Path(r"D:\NIST14"),
            Path(r"E:\NIST14"),
        ]
    elif system == "Darwin":
        # macOS typical install locations
        candidates = [
            Path("/Applications/NIST14"),
            Path.home() / "NIST14",
        ]
    else:
        # Linux / Unix
        candidates = [
            Path("/opt/NIST14"),
            Path("/usr/local/NIST14"),
            Path.home() / "NIST14",
        ]

    for p in candidates:
        if p.is_dir():
            return p

    raise FileNotFoundError(
        "Could not locate NIST14 in any of the standard install paths:\n"
        + "\n".join(f"  • {str(p)}" for p in candidates)
        + "\n\nPlease install NIST14 in one of these locations."
    )

def file_key(path: str) -> str:
    return hashlib.sha1(Path(path).resolve().as_posix().encode()).hexdigest()

def cleanup_cache_dir(cache_dir: Path, ttl_seconds: float):
    """Delete any file in cache_dir older than ttl_seconds."""
    now = time.time()
    for fp in cache_dir.iterdir():
        # skip non-files
        if not fp.is_file():
            continue
        age = now - fp.stat().st_mtime
        if age > ttl_seconds:
            try:
                fp.unlink()
            except Exception:
                pass  # maybe log warning


def get_app_base() -> Path:
    """
    Return the absolute path to the root of application data.
    • In a one-file PyInstaller bundle: sys._MEIPASS
    • In a one-dir PyInstaller bundle: '<exe_dir>/_internal'
    • In development: the repo root (two levels up from this file)
    """
    # One-file bundle (sys._MEIPASS exists)
    if getattr(sys, "_MEIPASS", False):
        return Path(sys._MEIPASS)

    # One-dir bundle (frozen but no _MEIPASS)
    if getattr(sys, 'frozen', False):
        exe_dir = Path(sys.executable).parent
        internal = exe_dir / '_internal'
        if internal.exists():
            return internal
        return exe_dir

    # Development mode: assume this file is at <repo_root>/BoReact/ui or subfolder
    # so go two levels up to reach the project root
    
    return Path(__file__).resolve().parent.parent


def resource_path(*relative_parts) -> Path:
    """
    Build an absolute path to a resource under the application base.
    Pass subpath elements as separate arguments, e.g.
      resource_path('BoReact', 'ui', 'icons', 'run.svg')
    """
    base = get_app_base()
    print("RESOURCE CALLED")
    print(*relative_parts)
    print(base)
    print(base.joinpath(*relative_parts))
    return base.joinpath(*relative_parts)


# shared session for keep-alive
_session = requests.Session()

@lru_cache(maxsize=256)
def get_smiles_from_iupac(iupac_name: str) -> str:
    """
    Fetch the canonical SMILES string for a compound given its IUPAC name,
    via PubChem PUG-REST property endpoint.
    """
    encoded_name = quote(iupac_name)
    url = (
        "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/"
        f"name/{encoded_name}/property/CanonicalSMILES/TXT"
    )
    try:
        resp = _session.get(url, timeout=5)
        resp.raise_for_status()
        return resp.text.strip()
    except requests.RequestException as e:
        raise ValueError(f"Failed to fetch SMILES for “{iupac_name}”: {e}")


def get_iupac_from_smiles(smiles_name: str) -> str:
    encoded_name = quote(smiles_name)
    url = (
        "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/"
        f"smiles/{encoded_name}/property/IUPACName/TXT"
    )
    try:
        resp = _session.get(url, timeout=5)
        resp.raise_for_status()
        return resp.text.strip()
    except requests.RequestException as e:
        raise ValueError(f"Failed to fetch SMILES for “{smiles_name}”: {e}")

def get_cas_from_smiles(smiles):
    compounds = pcp.get_compounds(smiles, namespace='smiles')
    if not compounds:
        return None
    
    for c in compounds:
        if c.synonyms:
            for synonym in c.synonyms:
                if '-' in synonym and synonym.count('-') == 2 and synonym.replace('-', '').isdigit():
                    return synonym  # likely CAS number
    return None