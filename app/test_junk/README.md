# Preserved inactive files

This is an archive, not application source. Nothing here is imported by the
frontend, backend, model pipeline, npm runner or deployment package. Files were
moved rather than deleted. Local datasets/credentials are not published with it.

| Archive | Why it is inactive |
| --- | --- |
| `legacy/docker-compose.yml` | Previous Docker/PostgreSQL setup; native Python/Node is the current local path |
| `legacy/docs/LOCAL_VERIFICATION.md` | Historical standalone PostgreSQL/Compose verification notes, not current local setup |
| `legacy/frontend/pages/` | Comparison, explorer and report pages no longer imported by the current router |
| `legacy/frontend/components/CountryPreview.tsx` | Old preview component with no imports from active frontend code |
| `placeholders/reports/` | Earlier report-output placeholder; active reports use `app/data/reports/` |
| `placeholders/ml/` | Empty evaluation/features/inference/training directory placeholders; actual ML modules remain in `ml/` |
| `generated/` (ignored) | Previous release ZIP, caches and old package metadata |
| `local-data/` (ignored) | Previous screenshots, downloaded development tools and standalone local PostgreSQL files |
| `local-artifacts/` (ignored) | Earlier default-onset research output and backups of relocated run manifests |
| `local-artifacts/root-exports/` (ignored) | Loose prediction JSON, report and Cosmos export files; never substituted for the reviewed deployment predictions |
| `local-data/duplicate-inputs/` (ignored) | Original copies of identical inputs found during safe data-folder consolidation |
| `local-environments/` (ignored) | Previous root `.venv` and `.deployvenv`, preserved only after they are inactive and the new Python environment exists |

Active code was relocated to the retained folders rather than archived:
`ingestion/` → `backend/ingestion/`, `scripts/` → `app/scripts/`,
`notebooks/` → `ml/notebooks/`, `infrastructure/` → `app/infrastructure/`,
`deploy/` → `app/deploy/`, and numerical/report/run data → `app/data/`.

Do not restore archived files into active source without reviewing their imports
and configuration. Old PostgreSQL files and the archived virtual environment have
location-dependent configuration; this archive is preservation, not a runnable
database/environment backup. New setup does not start PostgreSQL.

Run `npm run clean` after pulling to migrate ignored/untracked Windows leftovers.
Deactivate old environments and stop apps/notebook kernels first. Root SQLite
databases are retained under `app/data/databases`, not discarded into this archive.
Existing archive destinations are preserved and subsequent copies get numbered
names. No archived file is automatically loaded as a model or published.
