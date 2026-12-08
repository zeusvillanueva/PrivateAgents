# Hosted agents

Python hosted agents for Azure AI Foundry, built with Microsoft Agent Framework + `azure-ai-agentserver`.

| Agent | Tooling | Purpose |
|---|---|---|
| `agents/assistant` | File search (vector store) | Grounded Q&A over uploaded docs; falls back to LLM knowledge |
| `agents/analyst` | Code interpreter | Dataset analysis; charts via code interpreter; Word/PowerPoint/PDF/Excel via container-side tools (`shared/documents.py`) |
| `agents/orchestrator` | None (planner only) | Plans tasks over eligible published agents, evaluates results, synthesises the final answer |
| `agents/agent-builder` | None (JSON only) | Interviews the user and emits a prompt-agent definition; the chat app validates and creates it. See [agent-builder](agent-builder.md) |
| `agents/markdown` | None (text only) | Writes Markdown documents (IDEA-030) |
| `agents/diagram-creator` | None (text only) | Creates and fixes Mermaid diagrams (IDEA-030); replies with ```` ```mermaid ```` blocks that need a renderer in the client |
| `agents/image-creator` | `generate_image` (gpt-image-2) | Creates images from text via the platform image Foundry account; returns a blob SAS image link (`shared/images.py`) |
| `agents/translator` | None (text only) | Universal translator: any language to any language, auto-detects the source, keeps formatting and tone; live conversation mode and settings/skills blocks. See [translator-agent](translator-agent.md) |
| `agents/guide` | `search_places`, `where_am_i` (Azure Maps Search, Entra auth) | Local guide: finds the nearest restaurants and other places from the location the chat app shares (`shared/maps.py`) |
| `agents/sharepoint` | `check_site_access`, `search_sharepoint` (Graph + SharePoint REST), code interpreter | Asks for a site URL, checks the user's access/permission level, rewrites the prompt into a keyword query, searches SharePoint (top 10 across site pages, Word, PowerPoint, PDF, Excel, text; Excel previews) and answers from the results (`shared/sharepoint.py`) |

The orchestrator never invokes other agents itself: hosted agents cannot call each other. It replies with JSON plans
(`{"tasks": [{"id","agent","prompt","depends_on","expected_output"}]}`), and the chat app backend validates them against
the published-agent registry and user permissions, runs tasks (parallel/sequential, bounded), and sends results back for
evaluation and synthesis. Calls carry a `<phase>` tag; see [orchestrator](orchestrator.md).

## Attachment contract (chat app -> agent)
The chat app uploads files to Foundry (Files API / vector store) and prepends to the user message:

    <attachments>{"vector_store_ids": ["vs_123"], "file_ids": ["file-abc"]}</attachments>

Assistant uses `vector_store_ids`; Analyst uses `file_ids`. IDs are validated and the block is stripped before the model sees it.
Documents: `create_word`/`create_powerpoint`/`create_pdf`/`create_excel` build files from structured input (python-docx, python-pptx, reportlab, openpyxl), upload them to blob storage and return a markdown link (25 MB cap, correct MIME and Content-Disposition).
Generated files: the hosted agent server drops file annotations, so the analyst's `GeneratedFilesMiddleware`
(`shared/generated_files.py`) downloads each file from the code interpreter container and appends it to the reply as
markdown (`![name](url)` for images, `[Download name](url)` otherwise; 5 MB cap). With `STORAGE_ACCOUNT_URL` set the file is
uploaded to the `agent-files` container and linked with a 7-day user-delegation SAS URL (works in the Foundry playground
and the chat app). Without it, files are embedded as base64 `data:` URIs, which the playground will not render.
Requirements: the agent's instance identity needs Storage Blob Data Contributor on the container and Storage Blob Delegator
on the storage account (platform resources; see [infrastructure](infrastructure.md)).

See [chat-app-integration](chat-app-integration.md) for what the chat app needs to load and use these agents.

## SharePoint auth contract (chat app -> sharepoint-agent)
Full setup, prerequisites and troubleshooting: [sharepoint-agent](sharepoint-agent.md).

The agent acts as the signed-in user, so the chat app must obtain delegated tokens (e.g. on-behalf-of) and prepend:

    <sharepoint_auth>{"graph_token": "...", "sharepoint_token": "..."}</sharepoint_auth>

`graph_token` (audience Graph; `Sites.Read.All`, `Files.Read.All`) is required; `sharepoint_token` (audience
`https://<tenant>.sharepoint.com`, `AllSites.Read`) is optional and only used for the permission level. The block is stripped
before the model sees it and tokens are never logged or returned. Requires an Entra app registration with these delegated scopes (platform/tenant admin consent).

## Location contract (chat app -> guide-agent)
With the user's consent the chat app prepends the position to each message:

    <location>{"lat": -33.8688, "lon": 151.2093, "accuracy_m": 35}</location>

`lat` (-90..90) and `lon` (-180..180) are required numbers; `accuracy_m` is optional. Invalid blocks are ignored. The block is
stripped before the model sees it and coordinates are never logged. Without it the agent asks for an address or suburb.
The chat app must not persist the block and must strip any user-typed `<location>` tags.

## Run locally
    python -m venv .venv && . .venv/bin/activate
    pip install --pre -r requirements.txt pytest
    cp .env.example .env   # then export values; az login
    PYTHONPATH=. python agents/assistant/main.py   # serves on :8088
    PYTHONPATH=. pytest tests

## Deploy
Pushes to `main` deploy all agents; manual runs (workflow_dispatch) offer an `all` checkbox plus one per agent. `.github/workflows/build-agents.yml` runs test, build/push images to ACR, then register a hosted agent
version per image with `python scripts/register_agents.py` (also runnable locally after `az login`, with the `.env.example`
vars plus `ACR_LOGIN_SERVER` and optional `IMAGE_TAG`). Hosted agents are in preview; the project identity needs AcrPull
(granted by the platform) and the runtime identity "Azure AI User" on the project. The script's protocol version
(`responses` / `1.0.0`) and cpu/memory are defaults; confirm against current Foundry docs on first deploy.
See [infrastructure](infrastructure.md) for the shared platform resources this depends on.
