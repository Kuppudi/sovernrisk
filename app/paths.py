"""Shared locations for local orchestration; no data or credentials are loaded."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "app" / "data"


def resolve_run_path(value: str, root: Path = ROOT) -> Path:
    """Resolve a local run and recognize only this checkout's old data location."""
    path = Path(value)
    if not path.is_absolute():
        path = root / path
    try:
        relative = path.relative_to(root / "data")
    except ValueError:
        return path
    return root / "app" / "data" / relative


def manifest_path(path: Path, root: Path = ROOT) -> str:
    """Prefer repository-relative paths; explicit external inputs stay external."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())
