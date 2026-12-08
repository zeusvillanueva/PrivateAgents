# Chat app integration

How `../PIAIAgentsChatApp` finds and calls these agents. Follow this whenever an agent is added or changed.

## How the chat app works
- The agent list comes from the chat app's Cosmos DB `agents` container, **not** from Foundry. Registering an agent in Foundry does not make it appear in the app.
- It calls `AZURE_FOUNDRY_PROJ_ENDPOINT` (the platform Foundry project, `.../api/projects/agents`) using the Responses API with `agent: {name, type: 'agent_reference'}`. Hosted agents are detected and called through their agent endpoint, streaming or not.
- It authenticates with its web app managed identity (`USE_MANAGED_IDENTITIES=true`).

## Checklist for every agent
1. **Name:** Foundry agent name is `<folder>-agent` (e.g. `analyst-agent`). Add the agent on the chat app's Agents page (or the Cosmos `agents` container) with `name` set to exactly that. A mismatch gives "agent not found".
2. **Same project:** the chat app's `AZURE_FOUNDRY_PROJ_ENDPOINT` and this repo's `AZURE_AI_PROJECT_ENDPOINT` must be the same project.
3. **Registered and active:** `python scripts/register_agents.py` (or the CI `register` job) created a version with status `active`. Check the Foundry portal or `GET .../agents?api-version=v1`.
4. **Access:** the chat app's managed identity has `Foundry User` on the Foundry account/project (platform `appIdentities` role `foundry`).
5. **Protocol:** hosted `responses` protocol, served on port 8088 by `from_agent_framework(agent).run()`.
6. **No prompt-agent clash:** build the model client with `shared/config.py` (`AzureOpenAIResponsesClient`). Do not use `AzureAIClient(agent_name=...)`: it creates a prompt agent version of the same name and fails with "Agent kind mismatch ... Existing: hosted, New: prompt".
7. **Attachments:** keep the `<attachments>{...}</attachments>` contract in [README](README.md) in sync with the chat app.
8. **Files:** never return `sandbox:/mnt/data/...` links. Use `GeneratedFilesMiddleware` (https SAS links via `STORAGE_ACCOUNT_URL`). The agent's instance identity needs Storage Blob Data Contributor on the `agent-files` container and Storage Blob Delegator on the storage account (platform-owned). The chat app renders markdown images and allows links.
9. **Description:** add a `DESCRIPTIONS` entry in `scripts/register_agents.py`; use the same text as the chat app agent description.
10. **Icon:** each agent ships `agents/<name>/icon.svg` (64x64, rounded square). The chat app should load it for the agent's avatar; keep it in sync when adding agents.

11. **Orchestrator:** `orchestrator-agent` is planner-only; the chat app must run its plans and may select only one active orchestrator. See [orchestrator](orchestrator.md).
12. **Agent builder:** `agent-builder-agent` is JSON-only (no tools); it replies `ask`/`ready` JSON for `<phase>build</phase>` calls. The chat app must validate the definition, ask the user to confirm, and create the prompt agent. See [agent-builder](agent-builder.md).
13. **Markdown and diagram agents:** `markdown-agent` and `diagram-creator-agent` have no tools and return text. Register each in the Cosmos `agents` container with that exact name. Diagrams are ```` ```mermaid ```` fenced blocks; the chat app must render them (e.g. the `mermaid` npm package) or they show as source. It currently has no Mermaid support.
14. **Image creator:** `image-creator-agent` returns a markdown image (`![image.png](https://...blob...?sas)`); the chat app renders it like analyst charts. Register it with that exact name. Needs `IMAGE_PROJECT_ENDPOINT` and role grants (see [infrastructure](infrastructure.md)).
15. **SharePoint:** `sharepoint-agent` needs the user's delegated Graph (and optionally SharePoint) tokens sent in a `<sharepoint_auth>` block (see [README](README.md)). Register it with that exact name. It has no storage or extra Azure resources.
16. **Translator:** `translator-agent` has no tools and returns translated text only. Register it with that exact name.
18. **Guide:** `guide-agent` needs the user's position in a `<location>` block (see [README](README.md#location-contract-chat-app---guide-agent)). Register it with that exact name. The chat app must get explicit consent (browser geolocation or the Teams location capability), validate the coordinates, never persist or log the block, and strip user-typed `<location>` tags. Needs the Azure Maps platform change in [infrastructure](infrastructure.md). Icon: 📍 (`agents/guide/icon.svg`).
17. **Agent settings and skills (IDEA-043):** an agent may ship `agents/<name>/settings.json` (manifest: `key`, `label`, `type` select/text/toggle, `options`, `default`, `required`). The chat app reads it, renders the controls, validates values server-side and prepends them to the message as `<agent_settings>{"key":"value"}</agent_settings>`. Approved skills enabled on the agent are prepended as `<skills>...</skills>`. Agents without a manifest are unchanged. `translator-agent` declares `language_a`, `language_b` (any two supported languages, default Tagalog and Mandarin), `tone` and `emit_language_tag`; see `agents/translator/settings.json`. The chat app sends each message as is (voice transcriptions included) and the agent replies with only the translation into the other language of the pair, never naming the detected language, so it can be read aloud as is. Capturing the voice (speech-to-text) and reading the reply aloud (text-to-speech) are chat-app work, see IDEA-041; the agent only handles text. `scripts/register_agents.py` (via `shared/agent_settings.py`) publishes the manifest on each agent version as compact JSON split across metadata keys `settings.count` and `settings.0..n` (500 chars each; Foundry allows 16 keys of 512 chars, so manifests over about 7,500 chars are rejected). The chat app reads the agent version metadata and concatenates the chunks in order. For `translator-agent`, enable the agent's **Disable voice interruption** setting in the chat app (admin, Agent Builder) so a translation is never cut off; this is configured in the chat app, not in this repo. For voice read-back the chat app must pick the TTS voice from the reply language (it currently hard-codes an English voice) and may enable the translator's `emit_language_tag` toggle to get a `<lang>fil-PH</lang>` prefix per line, which it strips before display and speech. The block names and manifest shape are this repo's proposal; keep them in sync with the chat app.

## Smoke test
    python - <<'PY'
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential
    c = AIProjectClient(endpoint="<AZURE_AI_PROJECT_ENDPOINT>", credential=DefaultAzureCredential())
    print(c.get_openai_client(agent_name="assistant-agent").responses.create(input="Say hello").output_text)
    PY
Then send a message to the agent from the chat app.

## Suggested agent icons
The chat app's `Agent` type has no icon field yet (it shows 🤖 for every agent), so icons must be added there. Suggested set:

| Agent | Icon |
|---|---|
| `assistant-agent` | 💬 |
| `analyst-agent` | 📊 |
| `orchestrator-agent` | 🧭 |
| `agent-builder-agent` | 🛠️ |
| `markdown-agent` | 📝 |
| `diagram-creator-agent` | 🔀 |
| `image-creator-agent` | 🎨 |
| `sharepoint-agent` | 🗂️ |
| `translator-agent` | 🌐 (`agents/translator/icon.svg`) |
| `guide-agent` | 📍 (`agents/guide/icon.svg`) |
