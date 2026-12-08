#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# The source checkout nests the app, while the release ZIP keeps its existing root layout.
source_dir="."
if [ -f app/backend/app/main.py ]; then
  source_dir="app"
fi

# A production deployment must include the React build.
if [ ! -f "$source_dir/frontend/dist/index.html" ]; then
  echo "Frontend build missing. Run npm ci and npm run build in $source_dir/frontend/ first." >&2
  exit 1
fi

# Run migrations separately, not on every restart.
exec python -m uvicorn --app-dir "$source_dir" backend.app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1
