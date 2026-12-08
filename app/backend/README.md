# SovereignRisk AI backend

FastAPI, optional model inference, ingestion, SQLAlchemy and Alembic.

From the repository root:

```powershell
npm --prefix app run setup
npm --prefix app run prepare
npm --prefix app run train
npm --prefix app start
```

The configured local simulator uses frozen files and requires no database or
Azure connection. API documentation is at <http://127.0.0.1:8000/docs>.
Use `npm --prefix app run dev` for Vite/API reload and `npm --prefix app run check` for isolated checks.
Python is installed under `app/backend/.venv`; ingestion modules are
`backend.ingestion.*`. Use `python -m backend.ingestion.cli --help` from that
Python environment for the separate data-ingestion interface.

Existing stored-data/report routes and `/health` retain their PostgreSQL
requirements. Do not start a database merely to run the local simulator; its
readiness endpoint is `/api/scenarios/status`. Migrations remain an explicit
`python -m alembic -c app/alembic.ini upgrade head` operation in an appropriately configured environment.
Tests use SQLite by default, or isolated schemas when `TEST_DATABASE_URL` is set.

See [the layout/command guide](../../docs/REPOSITORY_LAYOUT.md).
