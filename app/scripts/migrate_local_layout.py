"""Preserve old local files when an existing checkout adopts the clean layout."""

import argparse
from datetime import datetime, UTC
import json
from pathlib import Path
import shutil

from app.paths import ROOT, manifest_path, resolve_run_path


def move_preserving(source: Path, target: Path) -> None:
    if not source.exists():
        return
    if target.exists():
        raise ValueError(f"Both {source} and {target} exist; reconcile them before setup. Neither was overwritten.")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))


def migrate(root: Path = ROOT, *, archive_environment: bool = False) -> list[str]:
    moved = []
    locations = {
        "data": "app/data",
        "dist": "test_junk/generated/dist",
        "build": "test_junk/generated/build",
        ".pytest_cache": "test_junk/generated/pytest-cache",
        ".ruff_cache": "test_junk/generated/ruff-cache",
        "sovereign_risk_platform.egg-info": "test_junk/generated/sovereign_risk_platform.egg-info",
    }
    # Git moves tracked source, but old __pycache__ and notebook checkpoints can
    # leave the former directories behind on a Windows checkout after pulling.
    for directory in ("scripts", "ingestion", "deploy", "notebooks", "infrastructure", "reports"):
        locations[directory] = f"test_junk/generated/legacy-{directory}"
    if archive_environment:
        locations[".venv"] = "test_junk/local-environments/root-venv"
    # Preflight the plan so a conflict does not leave half the top-level moves done.
    for old, new in locations.items():
        if (root / old).exists() and (root / new).exists():
            raise ValueError(f"Both {old} and {new} exist. Neither was overwritten; reconcile before setup.")
    for old, new in locations.items():
        if (root / old).exists():
            move_preserving(root / old, root / new)
            moved.append(f"{old} -> {new}")
    data = root / "app/data"
    if data.exists():
        for source in data.iterdir():
            if source.name in {"dev-tools", "local-postgres-runtime", "postgres-local", "postgres-local.log"} or source.suffix in {".png", ".jpg"}:
                move_preserving(source, root / "test_junk/local-data" / source.name)
                moved.append(f"Archived local leftover: {source.name}")
    for filename in ("local-run.json", "text-run.json"):
        path = root / "ml/artifacts/local-simulator" / filename
        if not path.is_file():
            continue
        configuration = json.loads(path.read_text(encoding="utf-8"))
        updated = dict(configuration)
        for key, value in configuration.items():
            if key.startswith("SCENARIO_") and key.endswith("_FILE"):
                updated[key] = manifest_path(resolve_run_path(value, root), root)
        if updated != configuration:
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
            backup = root / "test_junk/local-artifacts/layout-manifests" / f"{stamp}-{filename}"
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
    except ValueError as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
