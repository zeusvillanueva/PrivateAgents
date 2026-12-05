# AGENTS.md

Guidance for AI coding agents working in this repo.

## Purpose
Hosted Foundry agents (Microsoft Agent Framework, Python) for Teams/Copilot, loaded by `../PIAIAgentsChatApp`. See [README.md](README.md) and [docs/](docs/README.md).

## Principles
- **No infra here.** Shared Azure resources (Foundry project, model, ACR, RBAC) are owned by `../AIAgentsPlatformInfra`. Only app-specific pieces live here: agent code, Dockerfiles, `.github/workflows/build-agents.yml`. See [docs/infrastructure.md](docs/infrastructure.md).
- **Reuse platform resources; never create new ones.** Use the Foundry account/project, model deployment, code interpreter, ACR and storage account from `AIAgentsPlatformInfra`. Don't spin up new Azure OpenAI/Foundry accounts, model deployments, search/storage/other services for a feature. If something is missing (container, role, service), document it in `docs/infrastructure.md` as a platform change to make in `../AIAgentsPlatformInfra`, rather than provisioning it from this repo.
- **Identity over keys.** Use `DefaultAzureCredential`; never commit secrets. CI uses GitHub OIDC.
- **Config via env** (`.env.example`); values come from platform outputs (`foundryProjectEndpoint`, `acrName`). Don't hard-code endpoints or deployment names.
- Keep the attachment contract (`docs/README.md`) in sync with the chat app.
- **The chat app must be able to load every agent.** See the checklist in [docs/chat-app-integration.md](docs/chat-app-integration.md). Key rules: Foundry agent name == `<name>-agent` == the chat app's Cosmos agent `name`; hosted `responses` protocol only; never use `AzureAIClient(agent_name=...)` (it creates a conflicting prompt agent); return files as https links, not `sandbox:` paths.

- **Orchestrator is planner-only.** `agents/orchestrator` has no tools and never invokes other agents (hosted agents can't call each other). It returns JSON plans/evaluations and a final synthesis; plan validation, authorization, execution and limits belong to the chat app backend (see [docs/orchestrator.md](docs/orchestrator.md)). Keep the plan JSON contract in sync with the chat app, and don't let it invent agent names.
- **Agent builder is JSON-only.** `agents/agent-builder` has no tools and creates nothing; it emits `ask`/`ready` JSON for `<phase>build</phase>` calls and the chat app validates and creates the agent (see [docs/agent-builder.md](docs/agent-builder.md)). Keep the contract in sync with the chat app.

## Conventions
- New agent: `agents/<name>/{main.py,Dockerfile,requirements.txt}`, add to the workflow matrix (`select` job in `build-agents.yml`, plus a `workflow_dispatch` checkbox input), `AGENTS` in `scripts/register_agents.py` (with a description) and docs, then follow the chat app checklist.
- Run `PYTHONPATH=. pytest tests` before committing.
- **Deploy only the agent being developed** (use the `build-agents` `workflow_dispatch` with just that agent ticked, and `scripts/register_agents.py <name>`), unless the user specifies otherwise. Don't redeploy all agents: set `all` to false and tick only the agent in `workflow_dispatch` (its default is `all: true`), and avoid merging to `main` just to deploy since a push deploys every agent. See [docs/infrastructure.md](docs/infrastructure.md#deploying-agents).
- Update docs when agents, env vars or platform dependencies change.

## Related repos
- `../AIAgentsPlatformInfra` – shared infra (change roles/resources there).
- `../PIAIAgentsChatApp` – consumer chat app. Its Ideas Register (`docs/11. Ideas Register.md`, entries `IDEA-nnn`) holds the product ideas and designs that new agents here implement (e.g. IDEA-030 markdown, IDEA-042 translator, IDEA-043 agent settings and skills). Check it before building an agent. Some ideas live only on unmerged branches there.
