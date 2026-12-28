# Local document review workflow

This diagram describes the local workflow for reviewing an edited vendor response against its buyer RFP. It is implemented as the **Response review** page in the local UI (`/api/rfp/review/*`, code in `app/backend/response_review.py`). The page shows a live agent-stage graph (Receive documents → Extract requirements → Deterministic checks → Azure OpenAI review → Validate model output → Your review → Save local outputs) driven by the backend's stage state; each step is tagged Code, Azure OpenAI or You, and a step is shown as Skipped when it did not run (for example the model step when local checks fail).

Outputs are written to `RFP-assist/app/review-output/<run id>/` (git-ignored): `<name>-reviewed.docx` (a copy of the vendor response with open items appended) and `review-record.json` (original findings plus your decisions and reasons). Inputs are never modified. Blob/Cosmos persistence is not implemented.

```mermaid
flowchart TD
    USER[You select buyer RFP and edited vendor response]
    UI[Local RFP Assist UI]
    API[Local FastAPI backend<br/>127.0.0.1:8020]
    READ[Backend reads DOCX files<br/>extracts text and requirements]
    CHECK[Deterministic checks<br/>missing fields, requirement IDs,<br/>source/version references]
    AOAI[Azure OpenAI<br/>reviews supplied text and evidence]
    VALIDATE[Backend validates model output<br/>quotes, schema, allowed sources]
    REVIEW[Review report<br/>findings and missing-field list]
    DECISION{You review findings}
    FIX[Edit locally or ask agent<br/>to address missing details]
    GENERATE[Backend creates a new<br/>editable DOCX and report]
    SAVE[Save outputs on your local machine<br/>original files remain unchanged]
    CLOUD[Optional later phase:<br/>Blob stores files<br/>Cosmos stores versions and metadata]

    USER --> UI --> API --> READ --> CHECK
    CHECK -->|Pass| AOAI
    CHECK -->|Fail| REVIEW
    AOAI --> VALIDATE --> REVIEW
    REVIEW --> DECISION
    DECISION -->|Resolve or revise| FIX
    FIX --> UI
    DECISION -->|Accept for draft| GENERATE --> SAVE
    SAVE -. Optional cloud persistence .-> CLOUD
```

The local backend reads and saves files; Azure OpenAI receives only text and evidence the backend sends it. The model does not access the filesystem or Blob/Cosmos directly. Cloud persistence is optional and outside the current local workflow implementation.
