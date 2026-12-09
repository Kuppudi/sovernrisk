# Invoice assistant architecture diagrams

Proposed design, December 8, 2026. Read the [architecture and service contracts](../../invoice-assistant/architecture.md) for scope, decisions and implementation status.

| Diagram | PNG preview | Editable SVG |
| --- | --- | --- |
| Services, frontend/API boundary and Azure dependencies | [Services](01-services.png) | [SVG](01-services.svg) |
| Two chat spaces, RAG setup and cross-chat handoff | [Frontend](02-frontend.png) | [SVG](02-frontend.svg) |
| File intake, native/OCR routing, review, indexing and answers | [Knowledge flow](03-knowledge-flow.png) | [SVG](03-knowledge-flow.svg) |
| User-to-service invoice drafting, approval and export sequence | [Generation flow](04-generation-flow.png) | [SVG](04-generation-flow.svg) |

Regenerate both formats with Python and Pillow:

```sh
python3 docs/diagrams/invoice-assistant/render_diagrams.py
```

The [renderer source](render_diagrams.py) defines labels, positions and connections. It uses Arial on macOS/Windows or DejaVu Sans on Linux, and checks text bounds while drawing. SVGs include accessible titles and descriptions; PNGs render at twice their logical resolution.
