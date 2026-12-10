"""Run the combined release locally, or check its existing Azure storage."""

import argparse
import os
from pathlib import Path
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--check-azure", action="store_true",
                        help="Validate invoice settings and read Blob/Cosmos container metadata.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    source = root / "app" if (root / "app/backend/app/main.py").is_file() else root
    sys.path.insert(0, str(source))
    os.chdir(root)

    if args.check_azure:
        from azure.core.exceptions import AzureError
        from fastapi import HTTPException
        from backend.app.api.invoices import configured

        try:
            configured()
        except HTTPException as error:
            parser.exit(1, f"{error.detail}\n")
        except AzureError:
            parser.exit(1, "Azure storage check failed. Check credentials and network access.\n")
        print("Azure Blob and Cosmos container checks passed. OCR and chat need a sample upload and message.")
        return

    if not (source / "frontend/dist/index.html").is_file():
        parser.error("Frontend build missing. Build React before starting, or extract app-service.zip.")
    import uvicorn

    print(f"VEGA: http://127.0.0.1:{args.port}/", flush=True)
    print(f"Invoice Assistant: http://127.0.0.1:{args.port}/invoices", flush=True)
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=args.port, proxy_headers=False)


if __name__ == "__main__":
    main()
