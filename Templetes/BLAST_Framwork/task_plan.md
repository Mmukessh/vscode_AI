# Task Plan

Status: UI/API scaffold is running locally; Phase 2 integration gate remains blocked.

## Phase 0: Initialization

- [x] Initialize `task_plan.md`, `findings.md`, `progress.md`, and `gemini.md`.
- [x] Read the current BLAST framework and objective.
- [x] Capture discovery answers and constraints.
- [x] Obtain approval of the proposed schema and blueprint.

## Phase 1: Blueprint

- [x] Define the north star: a reusable Jira-to-test-plan React application.
- [x] Define source scope: only the entered Jira issue; no linked issues, comments, or attachments.
- [x] Define delivery: preview in the app and download `test-plan-<issue-key>.md`.
- [x] Define configuration approach: secrets are read from local `.env`; Settings shows readiness and non-secret options.
- [x] Define behavior: use documented issue details only; mark missing details `Not specified`.
- [x] Draft JSON input/output schemas and the implementation blueprint.
- [x] User approval of schema and blueprint.

## Phase 2: Link

- [x] Add an integration checker and secret-free environment template.
- [x] Populate the Jira base URL and Groq model in the local environment.
- [ ] Pass Jira and Groq connection checks.

## Scaffold Work (Limited While Phase 2 Is Blocked)

- [x] Record the Phase 3 architecture SOP.
- [x] Build only the frontend and settings-status API scaffold.
- [x] Keep test-plan generation disabled until both integrations pass.
- [x] Add the requested light/dark appearance control to Settings.
- [x] Add Settings inputs for non-secret connection values; keep tokens in `.env`.
- [x] Remove model configuration field and implement dynamic available-model selection for use after provider access is restored.
- [ ] Complete full generation implementation after Phase 2 passes.

## Proposed Blueprint

1. Build a lightweight React + TypeScript frontend and a small Python API service.
2. Keep Jira and Groq credentials server-side in `.env`; never return them to the browser or log them.
3. Implement a Settings view showing status, editing non-secret connection settings, and never exposing credentials.
4. Accept a Jira issue key, fetch that issue only, and use only its documented fields as source material.
5. Generate a test plan with Groq, preview it in the UI, and permit Markdown download.
6. Clearly report configuration, Jira, and Groq errors. Do not fabricate issue data or undocumented requirements.
7. Discover available Groq models dynamically and choose from the account's returned models; do not hardcode a model ID.
8. Follow BLAST phases: after approval, verify configured integrations in Phase 2 before building full generation logic.

## Gates / Blockers

- [x] User approved schema and blueprint; model is required from configuration, not assumed.
- [x] Added `.env.example`, `.gitignore`, and a minimal integration handshake script.
- [ ] Run Jira and Groq handshake after the user configures required values; no secrets should be sent in chat.
- [ ] Proceed to full app logic only after both integrations pass Phase 2.
- The previous request to access external research was declined; no external research is planned without renewed permission.
