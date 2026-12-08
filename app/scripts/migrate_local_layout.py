"""Preserve old local files when an existing checkout adopts the clean layout."""

import argparse
from datetime import datetime, UTC
import json
import os
from pathlib import Path
import shutil
import sys

from app.paths import ROOT, manifest_path, resolve_run_path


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
    old_locations = ("data", "ml/artifacts")
    data_plan = [
        move for directory in old_locations
        for move in plan_data_moves(root / directory, root / "app" / directory)
    ]
    databases = [p for p in root.iterdir() if p.is_file() and p.suffix.lower() in {".db", ".sqlite", ".sqlite3"}]
    database_plan = []
    for source in databases:
        if any(Path(str(source) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
            raise ValueError(f"Database sidecars exist for {source.name}. Stop/checkpoint the local database before cleanup; no files were moved.")
        target = root / "app/data/databases" / source.name
        # A target can also be about to arrive from the old data directory.
        existing = target if target.exists() else root / "data/databases" / source.name
        if existing.exists():
            if not existing.is_file() or not same_contents(source, existing):
                raise ValueError(f"Conflicting database: {source.name}. Neither version was overwritten.")
            database_plan.append((source, target, True))
        else:
            database_plan.append((source, target, False))
    locations = {
        "dist": "app/test_junk/generated/dist",
        "build": "app/test_junk/generated/build",
        ".pytest_cache": "app/test_junk/generated/pytest-cache",
        ".ruff_cache": "app/test_junk/generated/ruff-cache",
        "sovereign_risk_platform.egg-info": "app/test_junk/generated/sovereign_risk_platform.egg-info",
    }
    # Git moves tracked source, but old __pycache__ and notebook checkpoints can
    # leave the former directories behind on a Windows checkout after pulling.
    for directory in ("scripts", "ingestion", "deploy", "notebooks", "infrastructure", "reports", "test_junk"):
        locations[directory] = f"app/test_junk/generated/legacy-{directory}"
    if archive_environment:
        locations[".venv"] = "app/test_junk/local-environments/root-venv"
        locations[".deployvenv"] = "app/test_junk/local-environments/deploy-venv"
        locations["backend/.venv"] = "app/test_junk/local-environments/backend-venv"
    for source, target, duplicate in [*data_plan, *database_plan]:
        if duplicate:
            archive = unique_archive(root / "app/test_junk/local-data/duplicate-inputs" / source.relative_to(root))
            move_preserving(source, archive)
            moved.append(f"Preserved duplicate {source.relative_to(root)} -> {archive.relative_to(root)}")
        else:
            move_preserving(source, target)
            moved.append(f"{source.relative_to(root)} -> {target.relative_to(root)}")
    for previous in old_locations:
        old_data = root / previous
        if old_data.is_dir():
            for directory in sorted((p for p in old_data.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
                directory.rmdir()
            old_data.rmdir()
    for old, new in locations.items():
        if (root / old).exists():
            target = unique_archive(root / new)
            move_preserving(root / old, target)
            moved.append(f"{old} -> {target.relative_to(root)}")
    exports = {p for pattern in ("frontend_prediction*.json", "reports-from-*.txt", "wbgpoc-cosmosdb_*") for p in root.glob(pattern) if p.is_file()}
    for source in sorted(exports):
        target = unique_archive(root / "app/test_junk/local-artifacts/root-exports" / source.name)
        move_preserving(source, target)
        moved.append(f"{source.name} -> {target.relative_to(root)} (deployment predictions unchanged)")
    data = root / "app/data"
    if data.exists():
        for source in data.iterdir():
            if source.name in {"dev-tools", "local-postgres-runtime", "postgres-local", "postgres-local.log"} or source.suffix in {".png", ".jpg"}:
                move_preserving(source, unique_archive(root / "app/test_junk/local-data" / source.name))
                moved.append(f"Archived local leftover: {source.name}")
    for filename in ("local-run.json", "text-run.json"):
        path = root / "app/ml/artifacts/local-simulator" / filename
        if not path.is_file():
            continue
        configuration = json.loads(path.read_text(encoding="utf-8"))
        updated = dict(configuration)
        for key, value in configuration.items():
            if key.startswith("SCENARIO_") and key.endswith("_FILE"):
                updated[key] = manifest_path(resolve_run_path(value, root), root)
        if updated != configuration:
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
            backup = root / "app/test_junk/local-artifacts/layout-manifests" / f"{stamp}-{filename}"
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
