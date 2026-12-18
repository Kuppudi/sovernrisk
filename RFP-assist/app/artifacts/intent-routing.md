# RFP Assist intent routing

Use this diagram as the routing contract for the RFP Assist chatbot. It defines
five intents, a clarification loop, and one way to return the final result.

```mermaid
flowchart TD
    A["User prompt"] --> B["Check intent using the prompt and conversation context"]
    B --> C{"Is the intent clear?"}

    C -->|No| D["Ask one targeted clarifying question"]
    D --> E["Wait for the user's reply"]
    E --> B

    C -->|Yes| R{"Route to the matching workflow"}
    R --> T["create_template · Reusable template"]
    R --> F["draft_rfp · Project solicitation draft"]
    R --> V["revision · Update a draft or template"]
    R --> Q["research_question · Answer from sources"]
    R --> G["general_chat · Conversational reply"]

    T --> H{"Does the selected workflow have what it needs?"}
    F --> H
    V --> H
    Q --> H
    G --> H

    H -->|Required user input missing| D
    H -->|Ready| W["Run the selected workflow and validate the result"]
    W --> Z["Final response"]
```

## The five intents

| Intent | When to use it | Expected result |
| --- | --- | --- |
| `create_template` | The user wants a reusable solicitation structure. | An editable template with sections, placeholders, and bidder response forms. |
| `draft_rfp` | The user wants a solicitation for a specific project or lot. | A draft based on the selected template and approved project inputs, with unresolved fields marked. |
| `revision` | The user wants to change an existing template or draft. | A scoped change to the requested version or section, with the changes shown. |
| `research_question` | The user asks about procurement information, requirements, or supporting evidence. | An answer with citations to accessible sources, or an explanation of what could not be confirmed. |
| `general_chat` | The request is clearly conversational. | A conversational reply. |

## Clarifying and rerouting

- Ask one focused question if the goal is unclear or the selected workflow
  needs a specific input from the user.
- Carry the original request and any inputs already provided across replies.
  Check the new reply in context, then route again when the goal and required
  inputs are clear. Ask another focused question if something is still missing.
- Treat the intent as a request to run a workflow. Each workflow checks access
  before it reads documents, templates, drafts, or project data.
- Keep the route names fixed. Start with a simple Python dispatch. The same
  five routes and clarification loop can become LangGraph nodes and conditional
  edges if the product needs to save and resume drafts later.

For example, **“Make me an RFP”** leads to **“Do you want a reusable template or
a draft for a specific project?”** A reply of **“A draft for Northbank Lot 1”**
routes to `draft_rfp`. A reply of **“Something I can reuse across road projects”**
routes to `create_template`. If the user picks a project draft and leaves out
the project or lot needed by that workflow, ask for that detail before drafting.
