"""Loopback-only launcher for the shared Azure-backed invoice API."""

import argparse
from pathlib import Path

import uvicorn
from azure.core.exceptions import AzureError
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.app.api.invoices import add_invoice_routes, configured
from backend.app.frontend import add_frontend_routes

FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "dist"
app = FastAPI(title="Invoice Assistant (local)", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
add_invoice_routes(app, local_only=True)


@app.exception_handler(HTTPException)
async def invoice_error(_request, error: HTTPException):
    return JSONResponse({"error": {"message": error.detail}}, status_code=error.status_code)


@app.get("/")
def open_workspace():
    return RedirectResponse("/invoices")


add_frontend_routes(app, FRONTEND)


def main():
    parser = argparse.ArgumentParser(description="Run the local Azure-backed Invoice Assistant.")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--check", action="store_true", help="Check Azure settings and read storage metadata.")
    args = parser.parse_args()
    if args.check:
        try:
            configured()
            print("Azure Blob and Cosmos checks passed. Run the sample upload in /invoices to verify Azure OCR and chat.")
        except HTTPException as error:
            parser.exit(1, f"{error.detail}\n")
        except AzureError as error:
            status_code = getattr(error, "status_code", None)
            parser.exit(1, f"Azure storage check failed (HTTP {status_code or 'unavailable'}). Check credentials and network access.\n")
        return
    if not (FRONTEND / "index.html").exists():
        parser.error("Build the frontend with npm --prefix app run build first.")
    print(f"Invoice Assistant: http://127.0.0.1:{args.port}/invoices")
    uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False)


if __name__ == "__main__":
    main()
