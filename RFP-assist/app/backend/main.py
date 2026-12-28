"""Serve the RFP Assist demo UI and API from one local origin."""

import argparse
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent import router as agent_router
from azure_adapter import RfpAzureAdapter
from review_api import router as review_router

from schemas import Answer, Bootstrap, Citation, Question, WorkspaceView
from workspace import DemoWorkspace, Grant

DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
workspace = DemoWorkspace()
azure = RfpAzureAdapter()
app = FastAPI(title="RFP Assist · Local demo")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
router = APIRouter(prefix="/api/rfp/projects/{project_id}/procurements/{procurement_id}/lots/{lot_id}")


@app.middleware("http")
async def local_api(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def authorized_grant(
    project_id: str, procurement_id: str, lot_id: str,
    identity: Annotated[str | None, Header(alias="X-RFP-Demo-Persona")] = None,
) -> Grant:
    grant = workspace.grants.get(identity or "")
    if grant is None:
        raise HTTPException(401, "Select a demo persona.")
    # A valid demo persona still needs access to the project and lot in the URL.
    if (project_id, procurement_id, lot_id) != (
        workspace.sample.project.id, workspace.sample.procurement.id, grant.lot_id,
    ):
        raise HTTPException(404, "Workspace unavailable.")
    return grant


Access = Annotated[Grant, Depends(authorized_grant)]


@app.get("/api/rfp/demo")
def demo() -> Bootstrap:
    return Bootstrap(path=workspace.path, personas=tuple(grant.persona for grant in workspace.grants.values()))


@router.get("")
def read_workspace(grant: Access) -> WorkspaceView:
    return workspace.view(grant)


@router.post("/sample")
def import_sample(grant: Access) -> WorkspaceView:
    return workspace.import_sample(grant)


@router.put("/requirements/{requirement_id}/review")
def review(requirement_id: str, grant: Access) -> WorkspaceView:
    return workspace.review(grant, requirement_id)


@router.get("/sources/{citation_id}")
def read_source(citation_id: str, grant: Access) -> Citation:
    return workspace.source(grant, citation_id)


@router.post("/questions")
def ask(question: Question, grant: Access) -> Answer:
    if not question.text.strip():
        raise HTTPException(422, "Enter a question.")
    return workspace.answer(grant, question.text)


@app.get("/api/rfp/azure/status")
def azure_status():
    status = azure.status()
    return {
        "enabled": status.enabled,
        "configured": status.configured,
        "missing": list(status.missing),
        "blob": status.blob,
        "cosmos": status.cosmos,
        "document_intelligence": status.document_intelligence,
        "openai": status.openai,
    }


app.include_router(router)
app.include_router(agent_router)
app.include_router(review_router)
app.mount("/assets", StaticFiles(directory=DIST / "assets", check_dir=False), name="rfp-assets")


@app.get("/", include_in_schema=False)
def index():
    if not (DIST / "index.html").is_file():
        raise HTTPException(503, "Build the frontend first with npm --prefix RFP-assist/app/frontend run build.")
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8020)
    args = parser.parse_args()
    uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False)
