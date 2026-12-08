"""Shared locations for local orchestration; no data or credentials are loaded."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "app" / "data"


def resolve_run_path(value: str, root: Path = ROOT) -> Path:
    """Resolve saved paths from before the application folders moved."""
    path = Path(value)
    if not path.is_absolute():
        path = root / path
    for previous in ("data", "ml/artifacts"):
        if path.is_relative_to(root / previous):
            return root / "app" / previous / path.relative_to(root / previous)
    return path


def manifest_path(path: Path, root: Path = ROOT) -> str:
    """Prefer repository-relative paths; explicit external inputs stay external."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())
