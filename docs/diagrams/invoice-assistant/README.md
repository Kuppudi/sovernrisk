# Invoice assistant architecture diagrams

Updated December 11, 2026 from implemented shared-app source. Amber cards identify
planned production extensions. These diagrams do not establish that Azure resources
are configured, reachable or deployed. See the [app, services, ML, RAG and resource
maps](../README.md).

| Diagram | PNG preview | Editable SVG |
| --- | --- | --- |
| Shared host, authentication, persistence and four Azure dependencies | [Services](01-services.png) | [SVG](01-services.svg) |
| Two chats, source collection, handoff and browser/Azure state | [Frontend](02-frontend.png) | [SVG](02-frontend.svg) |
| Format routing, synchronous extraction, review and keyword retrieval | [Knowledge flow](03-knowledge-flow.png) | [SVG](03-knowledge-flow.svg) |
| Structured drafting, session approval and browser print-to-PDF | [Generation flow](04-generation-flow.png) | [SVG](04-generation-flow.svg) |

Blob stores originals; Cosmos stores source metadata, text, regions and review
state. Both chats retrieve reviewed records using keyword ranking, selected IDs
and an invoice-number boost. The RAG setup drawer selects sources; it does not
build a vector index.

Chats, collections, drafts and approval live in React state; company templates use
browser storage. Output uses `window.print()`. Durable jobs, saved draft revisions,
version-bound approval, server-rendered PDF/DOCX and vector retrieval remain future
work. The [architecture proposal](../../invoice-assistant/architecture.md) describes
that broader design; the [deployment guide](../../DEPLOYMENT.md) owns current hosting.

Regenerate both formats with Python and Pillow:

```sh
python3 docs/diagrams/invoice-assistant/render_diagrams.py
```

The [renderer](render_diagrams.py) uses the [shared drawing code](../drawing.py),
Arial on macOS/Windows or DejaVu Sans on Linux, and checks text bounds. SVGs include
accessible titles/descriptions; PNGs render at twice their logical resolution.
