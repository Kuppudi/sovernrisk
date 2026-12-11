# VEGA and Invoice Assistant on one Azure App Service

One Linux Python App Service serves the React frontend and FastAPI backend.
Use the existing `sovernriskAI` App Service for both features, with one deployment
ZIP and one startup command:

```sh
bash startup.sh
```

| Path | Feature |
| --- | --- |
| `/` | VEGA dashboard |
| `/simulator` | VEGA country assessment |
| `/vega/risk.json` | Notebook-exported World Bank assessment snapshot |
| `/invoices` | Invoice Assistant |
| `/api/invoices/*` | Invoice upload, evidence, review and both chats |
| `/api/invoices/status` | Invoice configuration check; does not call Azure |
| `/api/scenarios/status` | Separate legacy scenario model readiness |

The main server registers the same invoice router used by the standalone local
launcher. It does not start a second server or use port 8010 in Azure. Both
features use relative URLs on the same hostname. VEGA's bundled assessment does
not require PostgreSQL; legacy stored-data/report endpoints and `/health` still
do. This change does not migrate those endpoints or provision databases.

## Build and verify

From the repository root with the Python environment active:

```sh
npm --prefix app/frontend ci
npm --prefix app/frontend run build
python -m pip install -r app/requirements.lock
python -m pytest -q app/backend/tests/test_frontend.py app/backend/tests/test_app_service_package.py app/backend/tests/test_invoice_local.py app/backend/tests/test_invoice_hosting.py
python -m app.backend.scripts.package_app_service
bash startup.sh
```

For combined local testing from the source checkout, use
`npm --prefix app run serve`. It builds and serves both features without
requiring the legacy model-training workflow. You can also run
`python run_app.py` with the installed app environment.

Open `http://127.0.0.1:8000/` and `/invoices`. The package builder requires the
notebook export at `app/frontend/public/vega/risk.json` to be copied into the
frontend build. Keep that reviewed export with the source used for deployment;
an absent built export blocks packaging. Notebooks and training run separately
from App Service startup.

`app/backend/dist/app-service.zip` contains the frontend build, both APIs, startup script
and pinned runtime dependencies, including Cosmos, Pillow and PDFium. It excludes
`.env`, local environments, raw invoice originals and local model binaries.
Azure stores uploaded invoice originals in Blob Storage and metadata in Cosmos.
Tests use synthetic storage/model adapters; they do not prove cloud connectivity.

## Test the exact ZIP locally with Azure services

Extract `app-service.zip` into a new folder. The ZIP contains `run_app.py`,
`.env.example` and this guide as `DEPLOYMENT.md`. Node, notebooks and training are
not required to test the extracted release. Use Python 3.13 to match Azure/CI.

On Windows PowerShell, from the extracted folder:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env with the existing Azure service settings listed below.
.\.venv\Scripts\python.exe run_app.py --check-azure
.\.venv\Scripts\python.exe run_app.py
```

On macOS/Linux, from the extracted folder:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env with the existing Azure service settings listed below.
.venv/bin/python run_app.py --check-azure
.venv/bin/python run_app.py
```

Create `.env` only if one does not already exist; preserve working settings.
Never upload or commit the filled file. Environment variables take precedence
over `.env`. The Azure checks read existing Blob/Cosmos container metadata;
they do not upload documents or call OCR/chat. The UI's status check validates
configuration syntax only. Do not set `WEBSITE_*` variables for local testing.

Visit `http://127.0.0.1:8000/` and `/invoices` in the same browser. Add
`--port 8001` if needed. The launcher binds to loopback and supports the real
Azure services through backend credentials. Upload a fictional sample invoice,
review its evidence and try both chats to test live OCR, persistence and chat.
These actions write test data to the configured workspace and can incur Azure
usage charges. Bring a fictional test document separately; source originals are
not included in the release ZIP. Keep test data in an intended test workspace.

The notebook-exported VEGA dashboard works without a local database. The optional
legacy SQL and local-model endpoints keep their existing separate prerequisites.

## Existing App Service configuration

Use a supported Linux Python runtime (the workflows select Python 3.13). Set
`SCM_DO_BUILD_DURING_DEPLOYMENT=true` so ZIP deployment installs the root
`requirements.txt`. Keep `FRONTEND_DIR` unset to discover the packaged frontend.
Do not enable `WEBSITE_RUN_FROM_PACKAGE` for this Python source/build workflow.
Node is needed during the React build, not while serving requests.

Set these invoice settings under **Settings → Environment variables**, using
Key Vault references for secrets where available. Use existing authorized
resources; the app checks containers and does not provision them.

| Setting | Purpose |
| --- | --- |
| `AZURE_STORAGE_CONNECTION_STRING` | Key-based access to the invoice storage account |
| `BLOB_INVOICES_CONTAINER` | Existing private Blob container |
| `COSMOS_ENDPOINT` | Cosmos account HTTPS endpoint |
| `COSMOS_KEY` | Cosmos access key |
| `COSMOS_DATABASE` | Existing database name |
| `COSMOS_INVOICES_CONTAINER` | Existing container with partition key `/tenant_id` |
| `INVOICE_WORKSPACE_ID` | Shared workspace partition, 1–64 letters/digits/underscores/hyphens |
| `AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT` | Document Intelligence HTTPS endpoint |
| `AZURE_DOCUMENT_INTELLIGENCE_API_KEY` | OCR access key |
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI HTTPS endpoint |
| `AZURE_OPENAI_API_KEY` | Azure OpenAI access key |
| `AZURE_OPENAI_DEPLOYMENT` | Existing chat model deployment name |

The OpenAI settings are shared with any existing VEGA feature using those same
environment variables. Do not replace working values with another model's
settings without checking both features. The hosted app needs network access to
all four Azure services; a laptop firewall allowlist entry does not grant App
Service access. Use the resources' existing private endpoint/VNet configuration
or approved outbound network rules.

For same-origin hosting, `CORS_ORIGINS=[]` is sufficient. Local development may
retain its explicitly configured development origins. `DATABASE_URL` and legacy
model settings apply only to features that use those existing services.

## Sign-in and shared workspace

Enable **App Service → Authentication** with Microsoft Entra ID and restrict
access to the users intended to share invoice documents. Requiring sign-in for
the entire site is the simplest configuration. Azure injects
`WEBSITE_AUTH_ENABLED` and authenticated identity headers; do not manually set
these as a substitute for enabling authentication. Hosted invoice data routes
return 401 unless Azure authentication is enabled and supplies a principal ID.
The status endpoint contains configuration names only. The local launcher keeps
its loopback and trusted-host restrictions. Both modes reject cross-site invoice
requests and use no-store responses.

All permitted app users share `INVOICE_WORKSPACE_ID`. This is one shared workspace,
not per-user or per-department authorization. Keep the sign-in audience limited
to that workspace's users. Drafts remain provisional; sending and payments are
not implemented.

## Deployment and checks

A push builds CI artifacts and does not deploy automatically. For the existing
publish-profile path, manually run **Build and deploy Python app to Azure Web App
- sovernriskAI** on `main`. Alternatively, use the **App Service** workflow and
its configured `azure-app-service` GitHub environment/OIDC identity, entering the
existing App Service name. Both build the same combined ZIP; deploy it once.
Do not deploy a separate invoice ZIP over the VEGA files.

After deployment, check `/`, refresh `/simulator` and `/invoices`, fetch
`/vega/risk.json`, and check `/api/invoices/status`. Sign in, upload a fictional
sample invoice, review its evidence, then exercise Knowledge and Generation.
Also verify an anonymous caller cannot list or download invoices. `/health`
continues to test the legacy database; it is not a database-free readiness check
for the VEGA snapshot or invoice services.

Local test success does not verify hosted authentication, resource settings,
network access, OCR/chat calls or an Azure deployment. Verify these on the
existing App Service before reporting both features live.

## Copilot handoff

1. Read this guide and preserve existing local work and working Azure settings.
2. Build from the reviewed source including the VEGA export; run the focused
   shared-hosting tests above and create `app/backend/dist/app-service.zip`.
3. Extract that ZIP separately and test both screens locally with the existing
   Azure services, using the local steps above. Check storage, a sample upload,
   evidence review and both chats. Record failures without printing secrets.
4. Configure the existing `sovernriskAI` App Service settings, authentication and
   network access. Use `bash startup.sh`. Do not provision a second app or restore
   PostgreSQL just to serve VEGA's snapshot and invoices.
5. Deploy the combined ZIP once when the user authorizes deployment, then perform
   the hosted checks above. Report local and hosted verification separately.

References: [Python App Service configuration](https://learn.microsoft.com/en-us/azure/app-service/configure-language-python),
[App Service identities](https://learn.microsoft.com/en-us/azure/app-service/configure-authentication-user-identities),
[App Service environment variables](https://learn.microsoft.com/en-us/azure/app-service/reference-app-settings).
