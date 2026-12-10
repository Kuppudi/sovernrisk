"""Preserve old local files when an existing checkout adopts the clean layout."""

import argparse
from datetime import datetime, UTC
import json
from itertools import combinations
import os
from pathlib import Path
import shutil
import sys

from app.paths import LOCAL_PATHS, ROOT, manifest_path, resolve_run_path


def unique_archive(target: Path) -> Path:
    """Repeated cleanup keeps previous archives rather than overwriting them."""
    candidate = target
    number = 2
    while candidate.exists() or candidate.is_symlink():
        candidate = target.with_name(f"{target.name}.{number}")
        number += 1
    return candidate


def same_contents(first: Path, second: Path) -> bool:
    if first.stat().st_size != second.stat().st_size:
        return False
    with first.open("rb") as left, second.open("rb") as right:
        while chunk := left.read(1024 * 1024):
            if chunk != right.read(len(chunk)):
                return False
    return True


def plan_data_moves(source: Path, target: Path) -> list[tuple[Path, Path, bool]]:
    """Preflight disjoint/identical inputs; differing files block all moves."""
    if not source.exists():
        return []
    if not target.exists():
        return [(source, target, False)]
    if source.is_symlink() or target.is_symlink():
        raise ValueError(f"Cannot merge linked data paths: {source} and {target}. Neither was overwritten.")
    if source.is_dir() and target.is_dir():
        return [move for child in sorted(source.iterdir()) for move in plan_data_moves(child, target / child.name)]
    if source.is_file() and target.is_file() and same_contents(source, target):
        return [(source, target, True)]
    raise ValueError(f"Conflicting data: {source} and {target}. Neither was overwritten; choose the correct version before cleanup.")


def require_inactive_environment(root: Path) -> None:
    legacy = {os.path.normcase(str((root / name).resolve())) for name in (".venv", ".deployvenv", "backend/.venv")}
    for value in (os.environ.get("VIRTUAL_ENV", ""), sys.prefix):
        if value and os.path.normcase(str(Path(value).resolve())) in legacy:
            raise ValueError("An old root virtual environment is active. Run deactivate in PowerShell, stop local apps/notebook kernels, then retry npm run clean or npm run setup.")


def move_preserving(source: Path, target: Path) -> None:
    if not source.exists():
        return
    if target.exists():
        raise ValueError(f"Both {source} and {target} exist; reconcile them before setup. Neither was overwritten.")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))


def migrate(root: Path = ROOT, *, archive_environment: bool = False) -> list[str]:
    moved = []
    if archive_environment:
        require_inactive_environment(root)
    # Check each previous location against the others and the current layout
    # before moving files from checkouts that skipped one of the reorganizations.
    for current, previous in LOCAL_PATHS.items():
        for left, right in combinations((*previous, current), 2):
            plan_data_moves(root / left, root / right)
    databases = [p for p in root.iterdir() if p.is_file() and p.suffix.lower() in {".db", ".sqlite", ".sqlite3"}]
    database_plan = []
    for source in databases:
        if any(Path(str(source) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
            raise ValueError(f"Database sidecars exist for {source.name}. Stop/checkpoint the local database before cleanup; no files were moved.")
        target = root / "app/backend/data/databases" / source.name
        # A target can also be about to arrive from the old data directory.
        existing = next((candidate for candidate in (
            target, root / "app/data/databases" / source.name, root / "data/databases" / source.name,
        ) if candidate.exists()), None)
        if existing is not None:
            if not existing.is_file() or not same_contents(source, existing):
                raise ValueError(f"Conflicting database: {source.name}. Neither version was overwritten.")
            database_plan.append((source, target, True))
        else:
            database_plan.append((source, target, False))
    locations = {
        "dist": "app/backend/.local-archive/generated/dist",
        "build": "app/backend/.local-archive/generated/build",
        ".pytest_cache": "app/backend/.local-archive/generated/pytest-cache",
        ".ruff_cache": "app/backend/.local-archive/generated/ruff-cache",
        "sovereign_risk_platform.egg-info": "app/backend/.local-archive/generated/sovereign_risk_platform.egg-info",
    }
    # Git moves tracked source, but old __pycache__ and notebook checkpoints can
    # leave the former directories behind on a Windows checkout after pulling.
    for directory in ("scripts", "ingestion", "deploy", "notebooks", "infrastructure", "reports", "test_junk", "VEGA"):
        locations[directory] = f"app/backend/.local-archive/generated/legacy-{directory}"
    for directory in ("scripts", "deploy", "tests", "infrastructure", "test_junk", "dist", "ml"):
        locations[f"app/{directory}"] = f"app/backend/.local-archive/generated/previous-app-{directory}"
    if archive_environment:
        locations[".venv"] = "app/backend/.local-archive/local-environments/root-venv"
        locations[".deployvenv"] = "app/backend/.local-archive/local-environments/deploy-venv"
        locations["backend/.venv"] = "app/backend/.local-archive/local-environments/backend-venv"
    for current, previous in LOCAL_PATHS.items():
        for name in previous:
            old_data = root / name
            for source, target, duplicate in plan_data_moves(old_data, root / current):
                if duplicate:
                    target = unique_archive(root / "app/backend/.local-archive/local-data/duplicate-inputs" / source.relative_to(root))
                move_preserving(source, target)
                moved.append(f"{source.relative_to(root)} -> {target.relative_to(root)}")
            if old_data.is_dir():
                for directory in sorted((p for p in old_data.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
                    directory.rmdir()
                old_data.rmdir()
    for source, target, duplicate in database_plan:
        if duplicate:
            target = unique_archive(root / "app/backend/.local-archive/local-data/duplicate-inputs" / source.relative_to(root))
        move_preserving(source, target)
        moved.append(f"{source.relative_to(root)} -> {target.relative_to(root)}")
    for old, new in locations.items():
        if (root / old).exists():
            target = unique_archive(root / new)
            move_preserving(root / old, target)
            moved.append(f"{old} -> {target.relative_to(root)}")
    exports = {p for pattern in ("frontend_prediction*.json", "reports-from-*.txt", "wbgpoc-cosmosdb_*") for p in root.glob(pattern) if p.is_file()}
    for source in sorted(exports):
        target = unique_archive(root / "app/backend/.local-archive/local-artifacts/root-exports" / source.name)
        move_preserving(source, target)
        moved.append(f"{source.name} -> {target.relative_to(root)} (deployment predictions unchanged)")
    data = root / "app/backend/data"
    if data.exists():
        for source in data.iterdir():
            if source.name in {"dev-tools", "local-postgres-runtime", "postgres-local", "postgres-local.log"} or source.suffix in {".png", ".jpg"}:
                move_preserving(source, unique_archive(root / "app/backend/.local-archive/local-data" / source.name))
                moved.append(f"Archived local leftover: {source.name}")
    for filename in ("local-run.json", "text-run.json"):
        path = root / "app/backend/ml/artifacts/local-simulator" / filename
        if not path.is_file():
            continue
        configuration = json.loads(path.read_text(encoding="utf-8"))
        updated = dict(configuration)
        for key, value in configuration.items():
            if key.startswith("SCENARIO_") and key.endswith("_FILE"):
                updated[key] = manifest_path(resolve_run_path(value, root), root)
        if updated != configuration:
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
            backup = root / "app/backend/.local-archive/local-artifacts/layout-manifests" / f"{stamp}-{filename}"
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
            temporary.replace(path)
            moved.append(f"Updated paths in {filename}; original manifest archived")
    return moved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-environment", action="store_true")
    args = parser.parse_args()
    try:
        for result in migrate(archive_environment=args.archive_environment):
            print(result)
        print("Local data layout is ready.")
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
