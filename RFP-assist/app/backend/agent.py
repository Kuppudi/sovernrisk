"""Loopback API for exercising the five RFP routes with fictional data."""

import asyncio
import re
from dataclasses import dataclass, field
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from agent_catalog import SAMPLE_DIR, TEMPLATES, Category, Template, read_sections
from foundry_model import FoundryConfigurationError, FoundryInvocationError
from rfp_agents import AgentContextTooLarge, InvalidDraftOutput, template_filler, template_finder

Intent = Literal["create_template", "draft_rfp", "revision", "research_question", "general_chat"]
Section = Literal["project", "scope", "schedule", "bidder_instructions", "evaluation", "pricing", "billing"]
DraftSection = Literal["schedule", "bidder_instructions", "evaluation", "pricing", "billing"]
router = APIRouter(prefix="/api/rfp/agent", tags=["RFP agent demo"])
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
CATEGORIES = {
    "civil_works": r"\b(civil works|road(?:work|s)?|highway|drainage|pavement)\b",
    "building_renovation": r"\b(building renovation|civic cent(?:er|re)|renovation|refurbishment)\b",
    "electrical_works": r"\b(electrical works|electrical|generator|standby power|power upgrade)\b",
}
BLUEPRINT = {
    "project": "[Enter the buyer, project and lot reference.]",
    "scope": "[Describe the work, deliverables, and acceptance evidence.]",
    "schedule": "[Enter the issue date, proposal deadline, and completion period.]",
    "bidder_instructions": "[List the response files and required bidder evidence.]",
    "evaluation": "[Set qualification checks, scoring weights, and opening rules.]",
    "pricing": "[Specify the pricing form, units, quantities, or milestones.]",
    "billing": "[Specify the supporting records, certification, and payment terms.]",
}


class AgentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None
    intent: Intent | None = None
    country_code: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    category: Category | None = None
    template_id: str | None = Field(default=None, max_length=64)
    agent_context: list[dict[str, object]] = Field(default_factory=list, max_length=10)
    project_name: str | None = Field(default=None, min_length=1, max_length=200)
    project_description: str | None = Field(default=None, min_length=1, max_length=4000)
    draft_sections: dict[DraftSection, Annotated[str, Field(min_length=1, max_length=4000)]] = Field(default_factory=dict)
    section: Section | None = None
    replacement_text: str | None = Field(default=None, min_length=1, max_length=4000)


class TemplateReference(BaseModel):
    template_id: str
    version: int
    country_code: str
    category: Category
    title: str
    download_path: str
    fictional: bool = True


class Artifact(BaseModel):
    artifact_id: UUID
    version: int
    kind: Literal["template", "draft"]
    template: TemplateReference
    section_titles: list[str]
    sections: dict[Section, str]
    unresolved_sections: list[Section]
    section_sources: dict[Section, list[str]] = Field(default_factory=dict)


class Citation(BaseModel):
    template_id: str
    version: int
    section: str
    excerpt: str


class RevisionChange(BaseModel):
    section: Section
    previous: str
    updated: str


class AgentResponse(BaseModel):
    conversation_id: UUID
    status: Literal["completed", "needs_clarification", "template_unavailable"]
    intent: Intent | None = None
    message: str
    template: TemplateReference | None = None
    template_options: list[TemplateReference] = Field(default_factory=list)
    artifact: Artifact | None = None
    change: RevisionChange | None = None
    citations: list[Citation] = Field(default_factory=list)
    waiting_for: str | None = None


@dataclass
class Conversation:
    intent: Intent | None = None
    inputs: dict[str, str] = field(default_factory=dict)
    draft_sections: dict[DraftSection, str] = field(default_factory=dict)
    waiting_for: str | None = None
    question: str = ""
    artifact: Artifact | None = None
    agent_context: list[dict[str, object]] = field(default_factory=list)
    turn_lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)


conversations: dict[UUID, Conversation] = {}
conversations_lock = asyncio.Lock()


def detect_intent(message: str) -> Intent | None:
    # These patterns keep the sample runnable without a model or Azure credentials.
    text = message.casefold()
    if re.match(
        r"^(?:please )?(?:can you |please )?(?:revise|update|replace|edit|change)\b.*"
        r"\b(draft|rfp|template|section|scope|schedule|evaluation|pricing|billing|it)\b",
        text,
    ):
        return "revision"
    if re.search(r"\b(reusable|blank)\b", text) or re.search(r"\b(create|make|build|give me|show me|find)\b.*\btemplate\b", text):
        return "create_template"
    if re.match(r"^(?:a |please |can you |can you please |i need a )?draft\b", text):
        return "draft_rfp"
    if re.match(r"^(what|which|when|where|how|does|do|is|are)\b", text):
        if re.search(
            r"\b(rfp|bid|bids|proposal|proposals|tender|procurement|template|experience|qualifications?|"
            r"scope|deadline|payment|invoice|retainage|retention|criteria|score|technical|milestones?|contract|works)\b",
            text,
        ):
            return "research_question"
        return "general_chat"
    if re.fullmatch(r"(hi|hello|hey|thanks|thank you|good morning|good afternoon)[!. ]*", text):
        return "general_chat"
    return None


def research(template: Template, question: str) -> list[Citation]:
    sections = read_sections(template)
    topics = (
        (r"retainage|retention", r"retainage"),
        (r"invoice.*(?:due|paid|payment)|(?:due|paid|payment).*invoice", r"^owner review and payment\."),
        (r"due|deadline", r"proposals due"),
        (r"minimum.*(?:technical|scor)|(?:technical|scor).*threshold", r"at least \d+ technical points"),
        (r"experience|qualif", r"technical.*(?:completed|replacements)"),
        (r"price.*(?:points|weight)|(?:points|weight).*price", r"^evaluated price \|"),
        (r"scor|evaluation|weight", r"at least \d+ technical points|^evaluated price \|"),
        (r"milestone", r"\d{2} .*\|.*\| \d+%"),
        (r"payment|billing|invoice", r"^contractor submission\.|^owner review and payment\."),
    )
    for topic, pattern in topics:
        if re.search(topic, question, re.IGNORECASE):
            return [
                Citation(template_id=template.template_id, version=template.version, section=heading, excerpt=line)
                for heading, lines in sections.items()
                for line in lines
                if re.search(pattern, line, re.IGNORECASE)
            ][:3]
    return []


@router.get("/templates/{template_id}/versions/{version}", response_class=FileResponse)
def download_template(template_id: str, version: int):
    for template in TEMPLATES:
        if (template.template_id, template.version) == (template_id, version):
            return FileResponse(SAMPLE_DIR / template.file, media_type=DOCX_TYPE, filename=template.file)
    raise HTTPException(404, "Sample template version unavailable.")


@router.get("/status")
def agent_status() -> dict[str, object]:
    return {
        "agents": {
            "template_finder": {"available": True, "mode": "local_fixture", "uses_model": False},
            "template_filler": {
                "available": template_filler.model.enabled and template_filler.model.status()["configured"],
                "mode": "foundry" if template_filler.model.enabled else "fixture_only",
                "uses_model": template_filler.model.enabled,
            },
        },
        "foundry": template_filler.model.status(),
    }


@router.post("/turn")
async def agent_turn(request: AgentRequest) -> AgentResponse:
    async with conversations_lock:
        conversation_id = request.conversation_id or uuid4()
        if request.conversation_id and conversation_id not in conversations:
            raise HTTPException(404, "Conversation unavailable. Start a new turn without its ID.")
        # Keep the local store bounded and retain the conversations used most recently.
        state = conversations.pop(conversation_id, Conversation())
        if len(conversations) >= 128:
            conversations.pop(next(iter(conversations)))
        conversations[conversation_id] = state
    async with state.turn_lock:
        return await run_turn(request, conversation_id, state)


async def run_turn(request: AgentRequest, conversation_id: UUID, state: Conversation) -> AgentResponse:
    message = request.message
    detected = request.intent or detect_intent(message)
    awaiting = state.waiting_for
    # A short reply to a required field can look like a new question or greeting.
    if awaiting and awaiting != "intent" and detected in ("research_question", "general_chat") and not request.intent:
        detected = None
    if detected and state.intent and detected != state.intent:
        state.inputs.clear()
        state.draft_sections.clear()
        state.question = ""
        state.agent_context.clear()
        awaiting = None
    intent: Intent | None = detected or state.intent
    if not intent and request.project_description:
        intent = "draft_rfp"
    state.intent = intent
    response = AgentResponse(conversation_id=conversation_id, status="completed", intent=intent, message="")
    fields = request.model_dump(
        exclude={"message", "conversation_id", "intent", "draft_sections", "agent_context"},
        exclude_none=True,
    )
    state.agent_context.extend(request.agent_context)
    if intent in (None, "draft_rfp"):
        state.draft_sections.update(request.draft_sections)
    if "country_code" in fields:
        fields["country_code"] = fields["country_code"].upper()
    if intent in ("create_template", "draft_rfp", "research_question", None) and awaiting in (None, "intent", "country_code", "category"):
        countries = {
            row.country_code for row in TEMPLATES
            if re.search(rf"\b(?:{re.escape(row.country_name)}|{row.country_code})\b", message, re.IGNORECASE)
        }
        if re.search(r"\bviet nam\b", message, re.IGNORECASE):
            countries.add("VNM")
        categories = [category for category, pattern in CATEGORIES.items() if re.search(pattern, message, re.IGNORECASE)]
        if len(countries) == 1:
            fields.setdefault("country_code", countries.pop())
        if len(categories) == 1:
            fields.setdefault("category", categories[0])
    if awaiting and not detected:
        if awaiting == "country_code" and re.fullmatch(r"[A-Z]{3}", message):
            fields.setdefault("country_code", message)
        if awaiting in ("project_name", "project_description", "replacement_text"):
            if awaiting != "project_name" or len(message) <= 200:
                fields.setdefault(awaiting, message)
        if awaiting == "section" and message.casefold() in BLUEPRINT:
            fields.setdefault("section", message.casefold())
        if awaiting == "template_id":
            fields.setdefault("template_id", message.strip())
    if intent == "research_question" and state.artifact and not awaiting and not {"country_code", "category"} & fields.keys():
        # Follow-up questions can reuse the sample selected for the current artifact.
        for key in ("country_code", "category"):
            fields.setdefault(key, getattr(state.artifact.template, key))
    state.inputs.update(fields)
    inputs = state.inputs

    if intent == "research_question" and (detected or not state.question):
        state.question = message

    waiting_for, reply = None, ""
    if intent is None:
        waiting_for = "intent"
        reply = "Do you want a reusable template, a project RFP draft, a revision, or an answer to a question?"
    elif intent == "general_chat":
        reply = "I can help with RFP templates, project drafts, revisions, and questions about procurement."
    elif intent == "revision":
        if state.artifact is None:
            reply = "Create a template or draft in this conversation first, then tell me what to revise."
        elif "section" not in inputs:
            waiting_for, reply = "section", "Which section should I revise? For example, scope, schedule, or billing."
        elif "replacement_text" not in inputs:
            waiting_for, reply = "replacement_text", "What wording should the section use?"
        else:
            artifact = state.artifact
            section, replacement = inputs["section"], inputs["replacement_text"]
            revised = artifact.sections | {section: replacement}
            response.change = RevisionChange(section=section, previous=artifact.sections[section], updated=replacement)
            artifact = Artifact(
                artifact_id=artifact.artifact_id, version=artifact.version + 1, kind=artifact.kind,
                template=artifact.template, section_titles=artifact.section_titles, sections=revised,
                unresolved_sections=[key for key in artifact.unresolved_sections if key != section],
            )
            state.artifact = response.artifact = artifact
            response.template = artifact.template
            reply = f"Updated {section} in version {artifact.version}."
    elif "country_code" not in inputs:
        waiting_for, reply = "country_code", "Which country's RFP should I use? Give the country or its three-letter code."
    elif "category" not in inputs:
        waiting_for, reply = "category", "What kind of work is this: civil works, building renovation, or electrical works?"
    else:
        matches = template_finder.find(inputs["country_code"], inputs["category"], inputs.get("template_id"))
        references = {
            row.template_id: TemplateReference(
                **row.model_dump(exclude={"file", "country_name"}), download_path=row.download_path,
            )
            for row in matches
        }
        if not matches:
            response.status = "template_unavailable"
            reply = f"No sample template matches {inputs['country_code']} and {inputs['category']}. Check the country and work category."
        elif len(matches) > 1:
            response.template_options = list(references.values())
            waiting_for, reply = "template_id", "Which of these template IDs should I use?"
        else:
            template = matches[0]
            reference = references[template.template_id]
            response.template = reference
            if intent == "research_question":
                response.citations = research(template, state.question)
                reply = "\n".join(item.excerpt for item in response.citations)
                if not reply:
                    reply = "I couldn't confirm that from the selected fictional sample."
                else:
                    reply = "The selected fictional sample says:\n" + reply
            elif intent == "draft_rfp" and "project_name" not in inputs:
                waiting_for, reply = "project_name", "What is the project name?"
            elif intent == "draft_rfp" and "project_description" not in inputs:
                waiting_for, reply = "project_description", "What work should the draft cover?"
            else:
                sections = BLUEPRINT.copy()
                project_facts = {}
                section_sources: dict[str, list[str]] = {}
                if intent == "draft_rfp":
                    project_facts = {
                        "project_name": inputs["project_name"],
                        "project_description": inputs["project_description"],
                    }
                    sections.update(project=inputs["project_name"], scope=inputs["project_description"])
                    sections.update(state.draft_sections)
                    try:
                        sections, section_sources = await template_filler.fill(
                            sections=sections,
                            placeholders=BLUEPRINT,
                            project_facts=project_facts | {"provided_sections": state.draft_sections},
                            tool_context=state.agent_context,
                        )
                    except AgentContextTooLarge as error:
                        raise HTTPException(413, str(error)) from error
                    except (FoundryConfigurationError, FoundryInvocationError, InvalidDraftOutput) as error:
                        status = 503 if isinstance(error, FoundryConfigurationError) else 502
                        raise HTTPException(status, str(error)) from error
                artifact = Artifact(
                    artifact_id=uuid4(), version=1, kind="draft" if intent == "draft_rfp" else "template",
                    template=reference, section_titles=list(read_sections(template)), sections=sections,
                    unresolved_sections=[
                        key for key, value in sections.items()
                        if value == BLUEPRINT[key] or "[NEEDS INPUT:" in value
                    ],
                    section_sources=section_sources,
                )
                state.artifact = response.artifact = artifact
                reply = f"Selected {template.title}, version {template.version}. Open fields are marked in the {artifact.kind}."

    response.message = reply
    response.waiting_for = state.waiting_for = waiting_for
    if waiting_for:
        response.status = "needs_clarification"
    elif response.status == "template_unavailable":
        state.waiting_for = "country_code"
        state.inputs.pop("template_id", None)
    else:
        state.intent = None
        state.inputs.clear()
        state.draft_sections.clear()
        state.agent_context.clear()
        state.question = ""
    return response
