"""Download the local simulator's numerical inputs and labels without training.

Reuse complete matching files; never overwrite a previous dataset. A download is
staged and validated before it becomes available at the requested destination.
"""

import argparse
import asyncio
from datetime import date, datetime, UTC
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory


def validate_files(snapshot: Path, workbook: Path, start_year: int, end_year: int) -> dict:
    from ml.default_training import read_default_labels
    from ml.scenarios import validate_snapshot

    payload = json.loads(snapshot.read_bytes())
    manifest_hash = validate_snapshot(payload)
    if (payload["manifest"]["start_year"], payload["manifest"]["end_year"]) != (start_year, end_year):
        raise ValueError("Existing snapshot has different years; choose a new --output directory")
    labels = read_default_labels(workbook)
    if labels.empty:
        raise ValueError("The label workbook contains no eligible default-onset observations")
    return {"schema_version": 1, "dataset_version": payload["dataset_version"],
            "snapshot_manifest_sha256": manifest_hash,
            "snapshot_sha256": hashlib.sha256(snapshot.read_bytes()).hexdigest(),
            "workbook_sha256": hashlib.sha256(workbook.read_bytes()).hexdigest(),
            "start_year": start_year, "end_year": end_year}


def prepare_inputs(output: Path, start_year: int, end_year: int) -> dict:
    from ml.azureml_run_default_training import DEFAULT_WORKBOOK_URL, download_inputs

    if not 1960 <= start_year <= end_year <= date.today().year - 1:
        raise ValueError("Choose a year range from 1960 through the last completed calendar year")
    output.mkdir(parents=True, exist_ok=True)
    snapshot = output / "wdi-snapshot.json"
    workbook = output / "BoC-BoE-Database-2026.xlsx"
    if snapshot.exists() != workbook.exists():
        raise ValueError("Only one input file exists. Restore the matching pair or choose a new --output directory; no file was overwritten")
    if not snapshot.exists():
        with TemporaryDirectory(prefix="preparing-", dir=output) as temporary:
            staging = Path(temporary)
            staged_snapshot, staged_workbook = staging / snapshot.name, staging / workbook.name
            asyncio.run(download_inputs(start_year=start_year, end_year=end_year,
                snapshot_path=staged_snapshot, workbook_path=staged_workbook,
                workbook_url=DEFAULT_WORKBOOK_URL))
            validate_files(staged_snapshot, staged_workbook, start_year, end_year)
            staged_snapshot.rename(snapshot)
            staged_workbook.rename(workbook)
    metadata = validate_files(snapshot, workbook, start_year, end_year)
    metadata.update(snapshot_file=str(snapshot.resolve()), workbook_file=str(workbook.resolve()),
                    prepared_at=datetime.now(UTC).isoformat())
    temporary = output / "inputs.tmp"
    temporary.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output / "inputs.json")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("app/backend/data/raw/local-simulator"))
    parser.add_argument("--start-year", type=int, default=1990)
    parser.add_argument("--end-year", type=int, default=date.today().year - 1)
    args = parser.parse_args()
    try:
        metadata = prepare_inputs(args.output, args.start_year, args.end_year)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"WDI snapshot: {metadata['snapshot_file']}")
    print(f"Default-history workbook: {metadata['workbook_file']}")
    print("Inputs ready. No model trained, database written or Azure job started.")


if __name__ == "__main__":
    main()
