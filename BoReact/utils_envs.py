import os
from pathlib import Path
from BoReact.utils import resource_path
import sys
from shutil import which
import subprocess

IS_WIN = (os.name == "nt")

def _app_local_dir() -> Path:
    base = os.getenv("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "BoReact"

def app_envs_root() -> Path:
    p = _app_local_dir() / "envs"
    p.mkdir(parents=True, exist_ok=True)
    return p

def app_mm_root() -> Path:
    p = _app_local_dir() / "mm_root"
    p.mkdir(parents=True, exist_ok=True)
    return p

def locks_dir() -> Path:
    return resource_path("locks")

def mm_exe() -> Path:
    """
    Locate micromamba:
      1) BoReact_MAMBA_EXE env override (absolute path)
      2) frozen bundle: <_MEIPASS>/bin/micromamba(.exe)
      3) repo copies (dev): <repo>/third_party/micromamba(.exe), <pkg>/bin/micromamba(.exe)
      4) system PATH
    """
    name = "micromamba.exe" if IS_WIN else "micromamba"

    # 1) explicit override
    override = os.getenv("BoReact_MAMBA_EXE")
    if override:
        p = Path(override)
        if p.exists():
            return p

    # 2) frozen layout
    if getattr(sys, "frozen", False):
        p = Path(sys._MEIPASS) / "bin" / name
        if p.exists():
            return p

    # 3) dev layouts (relative to this file)
    here = Path(__file__).resolve()
    pkg_root = here.parent               # .../BoReact
    repo_root = pkg_root.parent          # project root

    candidates = [
        pkg_root / "bin" / name,                 # BoReact/bin/micromamba.exe
        repo_root / "third_party" / name,        # third_party/micromamba.exe
        repo_root / "BoReact" / "bin" / name,    # fallback if running from repo root
    ]
    for c in candidates:
        if c.exists():
            return c

    # 4) system PATH
    found = which(name)
    if found:
        return Path(found)

    raise RuntimeError(
        "micromamba executable not found. "
        "Set BoReact_MAMBA_EXE to its full path, or add it under "
        "`third_party/micromamba(.exe)` or `BoReact/bin/micromamba(.exe)`."
    )

def conda_exe() -> Path:
    """
    Locate conda:
      1) BoReact_CONDA_EXE env override (absolute path)
      2) frozen bundle: <_MEIPASS>/bin/conda(.exe)
      3) repo copies (dev): <pkg>/bin/conda(.exe), <repo>/third_party/conda(.exe)
      4) system PATH
    """
    name = "conda.exe" if IS_WIN else "conda"

    # 1) explicit override
    override = os.getenv("BoReact_CONDA_EXE")
    if override:
        p = Path(override)
        if p.exists():
            return p

    # 2) frozen layout
    if getattr(sys, "frozen", False):
        p = Path(sys._MEIPASS) / "bin" / name
        if p.exists():
            return p

    # 3) dev layouts (relative to this file)
    here = Path(__file__).resolve()
    pkg_root = here.parent
    repo_root = pkg_root.parent
    candidates = [
        pkg_root / "bin" / name,                 # BoReact/bin/conda.exe
        repo_root / "third_party" / name,        # third_party/conda.exe
        repo_root / "BoReact" / "bin" / name,
    ]
    for c in candidates:
        if c.exists():
            return c

    # 4) system PATH
    found = which(name)
    if found:
        return Path(found)

    # as a last resort, permit micromamba fallback if present
    try:
        return mm_exe()
    except Exception:
        pass

    raise RuntimeError(
        "Conda executable not found. "
        "Set BoReact_CONDA_EXE to its full path, or add it under "
        "`third_party/conda(.exe)` or `BoReact/bin/conda(.exe)`."
    )



def windows_child_env(prefix: Path) -> dict:
    import os
    env = os.environ.copy()

    # 1) Strip variables that poison Python imports or inject foreign paths
    for k in list(env):
        ku = k.upper()
        if ku in {"PYTHONHOME", "PYTHONPATH", "PYTHONSTARTUP", "PYTHONBREAKPOINT"}:
            env.pop(k, None)
        if ku.startswith("CONDA_") or ku in {"MAMBA_ROOT_PREFIX", "MAMBA_EXE", "VIRTUAL_ENV"}:
            env.pop(k, None)
        # Qt-related vars can force plugin/DLL paths into the child
        if ku in {"QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH", "QML_IMPORT_PATH"}:
            env.pop(k, None)

    # 2) Build a clean PATH with ONLY the env dirs + Windows system dirs
    head = [
        str(prefix / "Library" / "bin"),
        str(prefix / "Library" / "usr" / "bin"),
        str(prefix / "Library" / "mingw-w64" / "bin"),
        str(prefix / "Scripts"),
        str(prefix),
    ]
    # minimal safe system dirs
    sysroot = os.environ.get("SystemRoot", r"C:\Windows")
    system_dirs = [os.path.join(sysroot, "System32"), sysroot]

    # Do NOT append the parent's PATH tail (this avoids _internal\PyQt6\Qt6\bin leaks)
    full = os.pathsep.join([p for p in head + system_dirs if os.path.isdir(p)])

    env["PATH"] = full
    if os.name == "nt":
        env["Path"] = full  # be explicit for Windows

    # prevent user site-packages from leaking into child
    env["PYTHONNOUSERSITE"] = "1"

    return env

def env_prefix(env_name: str) -> Path:
    return app_envs_root() / env_name

def env_exists(env_name: str) -> bool:
    py = env_prefix(env_name) / ("python.exe" if IS_WIN else "bin/python")
    return py.exists()

def _ensure_env_with_micromamba(env_name: str) -> tuple[str, dict]:
    """
    Create the env from locks on first use, return (python_exe, child_env).
    """
    envs_root = app_envs_root()
    prefix = envs_root / env_name
    py = prefix / ("python.exe" if IS_WIN else "bin/python")

    if not py.exists():
        # 1) conda part (from lock or yml)
        lock = locks_dir() / f"{env_name}-conda-win-64.lock"
        if not lock.exists():
            # also support 'env' kind lock as a fallback name
            lock = locks_dir() / f"{env_name}-env-win-64.yml"
        if not lock.exists():
            raise RuntimeError(f"Missing lockfile for {env_name}: {locks_dir()}")

        # pick installer (prefer conda, fallback already in conda_exe())
        conda = str(conda_exe())

        if lock.suffix == ".lock":
            # explicit specs: conda create --prefix <dir> --file <lock>
            cmd = [conda, "create", "--yes", "--prefix", str(prefix), "--file", str(lock)]
        else:
            # environment YAML: conda env create -p <dir> -f <yml>
            cmd = [conda, "env", "create", "--yes", "--prefix", str(prefix), "-f", str(lock)]

        # strip PYTHON* so conda doesn't inherit caller's interpreter hints
        clean = {k: v for k, v in os.environ.items() if k.upper() not in {"PYTHONHOME", "PYTHONPATH"}}

        print("command:", cmd)
        subprocess.run(cmd, check=True, env=clean)

        # 2) pip part (optional)
        pip_lock = locks_dir() / f"{env_name}-pip-win-64.txt"
        if pip_lock.exists():
            subprocess.run([str(py), "-m", "pip", "install", "--no-input", "-r", str(pip_lock)],
                           check=True, env=windows_child_env(prefix))

    return str(py), windows_child_env(prefix)


def get_env_launcher(env_name: str):
    """
    Return (program, base_args, child_env) for launching model code.

    Behavior:
      - Ensure env exists (create with micromamba on first use).
      - Then launch the env's own python directly with a sanitized environment.
    """
    # Make sure env exists (will create via micromamba if missing)
    py, _ = _ensure_env_with_micromamba(env_name)
    prefix = env_prefix(env_name)

    # Use the env's python directly
    prog = py
    base_args = ["-E", "-s"]

    # Very important on Windows to prevent Qt/PyInstaller leaks into child
    child_env = windows_child_env(prefix)

    return prog, base_args, child_env
