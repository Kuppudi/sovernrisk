"""Local API for the staged vendor-response review."""

import base64
import binascii
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from draft_chat import DraftChatService, DraftError
from foundry_model import FoundryChatModel
from response_review import (
    MAX_DOCX_BYTES, Document, ReviewError, ReviewService, demo_pairs, library_document,
)

router = APIRouter(prefix="/api/rfp/review")
service = ReviewService()
drafts = DraftChatService(service.model, service)
ProjectId = Annotated[str, Field(pattern=r"^P\d{6}$")]
Base64Docx = Annotated[str, Field(min_length=1, max_length=7_000_000)]


class StartReview(BaseModel):
    """Each document comes from the local library (project ID) or is uploaded as base64."""
    model_config = ConfigDict(extra="forbid")
    buyer_project_id: ProjectId | None = None
    buyer_filename: Annotated[str, Field(max_length=200)] = "buyer-rfp.docx"
    buyer_docx_base64: Base64Docx | None = None
    vendor_project_id: ProjectId | None = None
    vendor_example_id: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,80}$")] | None = None
    vendor_filename: Annotated[str, Field(max_length=200)] = "vendor-response.docx"
    vendor_docx_base64: Base64Docx | None = None
    use_model: bool = True


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["accepted", "needs_revision"]
    reason: Annotated[str, Field(min_length=3, max_length=1000)]


class StartDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: ProjectId


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Annotated[str, Field(min_length=1, max_length=4000)]


class CheckDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    use_model: bool = True


def _document(role: str, project_id: str | None, filename: str, encoded: str | None,
              example_id: str | None = None) -> tuple[Document, str]:
    sources = sum(value is not None for value in (project_id, encoded, example_id))
    if sources != 1:
        raise HTTPException(422, f"Provide exactly one library project, synthetic example, or uploaded file for the {role}.")
    if example_id is not None:
        try:
            document, example = drafts.example_document(example_id)
        except DraftError as error:
            raise HTTPException(error.status_code, error.message) from None
        return document, f"synthetic example {example['id']}"
    if project_id is not None:
        return _guard(lambda: library_document(project_id, "buyer-rfp" if role == "buyer RFP" else "vendor-response")), f"library {project_id}"
    try:
        content = base64.b64decode(encoded or "", validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(422, f"The {role} upload is not valid.") from None
    if not content.startswith(b"PK") or len(content) > MAX_DOCX_BYTES:
        raise HTTPException(422, f"The {role} must be a Word .docx file of at most 5 MB.")
    return Document(filename.replace("\\", "/").rsplit("/", 1)[-1] or "document.docx", content), "upload"


def _guard(call):
    try:
        return call()
    except ReviewError as error:
        raise HTTPException(error.status_code, error.message) from None


@router.get("/library")
def library() -> list[dict[str, str]]:
    return _guard(demo_pairs)


@router.get("/status")
def model_status() -> dict[str, Any]:
    status = FoundryChatModel().status()
    return {"enabled": status["enabled"], "configured": status["configured"],
            "deployment": status["deployment"], "endpoint_configured": status["endpoint_configured"],
            "api_key_present": status["api_key_present"]}


@router.get("/examples")
def examples() -> list[dict[str, Any]]:
    return drafts.examples()


@router.get("/examples/{example_id}/file")
def download_example(example_id: str) -> Response:
    try:
        document, _ = drafts.example_document(example_id)
    except DraftError as error:
        raise HTTPException(error.status_code, error.message) from None
    return Response(document.content, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{document.name}"'})


@router.post("/drafts", status_code=201)
def start_draft(body: StartDraft) -> dict[str, Any]:
    try:
        return drafts.start(body.project_id).view()
    except (DraftError, ReviewError) as error:
        raise HTTPException(error.status_code, error.message) from None


@router.get("/drafts/{draft_id}")
def read_draft(draft_id: str) -> dict[str, Any]:
    try:
        return drafts.get(draft_id).view()
    except DraftError as error:
        raise HTTPException(error.status_code, error.message) from None


@router.post("/drafts/{draft_id}/messages")
async def chat(draft_id: str, body: ChatMessage) -> dict[str, Any]:
    try:
        return (await drafts.message(draft_id, body.text)).view()
    except DraftError as error:
        raise HTTPException(error.status_code, error.message) from None


@router.post("/drafts/{draft_id}/check", status_code=202)
async def check_draft(draft_id: str, body: CheckDraft) -> dict[str, Any]:
    try:
        run = drafts.check(draft_id, use_model=body.use_model)
        return {"draft": drafts.get(draft_id).view(), "review": run.view()}
    except (DraftError, ReviewError) as error:
        raise HTTPException(error.status_code, error.message) from None


@router.post("/drafts/{draft_id}/save")
async def save_draft(draft_id: str) -> dict[str, Any]:
    try:
        return (await drafts.save(draft_id)).view()
    except DraftError as error:
        raise HTTPException(error.status_code, error.message) from None


@router.get("/drafts/{draft_id}/files/{kind}")
def download_draft(draft_id: str, kind: Literal["draft", "conversation"]) -> FileResponse:
    try:
        path = drafts.get(draft_id).saved.get(kind)
        if path is None or not path.is_file():
            raise DraftError(404, "Save the draft before downloading it.")
    except DraftError as error:
        raise HTTPException(error.status_code, error.message) from None
    return FileResponse(path, filename=path.name)


@router.post("/runs", status_code=202)
async def start(body: StartReview) -> dict[str, Any]:
    buyer, buyer_source = _document("buyer RFP", body.buyer_project_id, body.buyer_filename, body.buyer_docx_base64)
    vendor, vendor_source = _document("vendor response", body.vendor_project_id, body.vendor_filename,
                                      body.vendor_docx_base64, body.vendor_example_id)
    return _guard(lambda: service.start(buyer, vendor, f"buyer: {buyer_source}; vendor: {vendor_source}", body.use_model)).view()


@router.get("/runs/{run_id}")
def read(run_id: str) -> dict[str, Any]:
    return _guard(lambda: service.get(run_id)).view()


@router.put("/runs/{run_id}/findings/{finding_id}/decision")
def decide(run_id: str, finding_id: str, body: Decision) -> dict[str, Any]:
    return _guard(lambda: service.decide(run_id, finding_id, body.decision, body.reason)).view()


@router.post("/runs/{run_id}/save")
async def save(run_id: str) -> dict[str, Any]:
    try:
        return (await service.finalize(run_id)).view()
    except ReviewError as error:
        raise HTTPException(error.status_code, error.message) from None


@router.get("/runs/{run_id}/files/{kind}")
def download(run_id: str, kind: Literal["reviewed-docx", "record"]) -> FileResponse:
    run = _guard(lambda: service.get(run_id))
    path = run.outputs.get(kind)
    if path is None or not path.is_file():
        raise HTTPException(404, "That output has not been saved.")
    return FileResponse(path, filename=path.name)
