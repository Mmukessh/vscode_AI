# Project Constitution

Status: Schema and blueprint approved; Phase 2 integrations are incomplete. UI/API scaffold only; generation disabled.

## Objective

Create a lightweight React application that reads Jira and Groq configuration from `.env`, accepts a Jira issue key, and generates a test plan.

## Data Schema (Proposed)

Credentials are server-only configuration and must not appear in client request/response payloads, generated Markdown, browser storage, or logs.

### Environment Configuration

```dotenv
JIRA_BASE_URL=
JIRA_EMAIL=
JIRA_API_TOKEN=
GROQ_API_KEY=
GROQ_BASE_URL=
```

- Jira base URL, email, and API token configure Jira access.
- Groq API key configures plan generation.
- The application discovers models available to the configured account and selects one automatically; no model ID is entered or persisted.
- `GROQ_BASE_URL` is an optional non-secret endpoint override.
- `.env` is local-only and must be excluded from Git. `.env.example` contains placeholders, not credentials.
- Settings may edit `JIRA_BASE_URL`, `JIRA_EMAIL`, and `GROQ_BASE_URL`; those values are sent only to the loopback API and saved to the local `.env`.
- Jira API token and Groq API key are never sent to the browser or exposed by the API.

### Generate Request

```json
{
  "issue_key": "VWO-48",
  "format": "markdown"
}
```

- `issue_key`: required Jira issue key provided by the user.
- No Jira or Groq credentials are accepted from the browser.

### Settings Status Response

```json
{
  "jira_configured": false,
  "jira_missing": ["JIRA_BASE_URL"],
  "groq_configured": false,
  "groq_missing": ["GROQ_API_KEY"],
  "jira_base_url": "",
  "jira_email": "",
  "groq_base_url": "",
  "phase2_verified": false,
  "generation_enabled": false
}
```

- Reports configured/missing status and editable non-secret values only.
- Must not return tokens, API keys, or credential-bearing URLs.
- Configuration presence is not proof of connectivity. Keep generation disabled until the Phase 2 handshake passes.

### Generate Response

```json
{
  "issue_key": "VWO-48",
  "format": "markdown",
  "filename": "test-plan-VWO-48.md",
  "content": "# Test Plan: VWO-48\n..."
}
```

### Error Response

```json
{
  "error": {
    "code": "JIRA_CONFIGURATION_MISSING",
    "message": "Jira is not configured. Check the server environment."
  }
}
```

Do not include secrets or raw authorization headers in errors.

## Approved Scope

- Fetch only the requested Jira issue. Do not fetch linked issues, comments, or attachments.
- Use only documented content returned for that issue as source material.
- Generate a preview and downloadable Markdown named `test-plan-<issue-key>.md`.
- Candidate table columns: Test ID, Description, Pre-conditions, Steps, Expected Result, Priority.
- Mark missing or ambiguous requirements `Not specified`; do not invent requirements or expected behavior.

## Proposed Architecture

- React + TypeScript frontend.
- Lightweight Python API backend; backend owns Jira/Groq requests and `.env` access.
- Browser communicates only with the local backend. Credentials never enter browser JavaScript.
- Keep secrets out of logs, responses, local storage, and generated files.
- Surface missing configuration and integration failures explicitly.
- Follow BLAST phases: approved schema/blueprint first; Phase 2 integration checks before full generation logic.
- Phase 2 handshake checks Jira's current-user endpoint and sends a minimal chat-completions request to the configured Groq model.
- The Groq model is discovered from the account's available models; no model value is hardcoded or shown in Settings.
- UI/API scaffold may be built while integrations are incomplete, but generation must stay disabled and must not use mock or sample Jira data.
- Settings include a light/dark appearance mode. This UI preference is non-secret and separate from integration credentials.
- Settings edits may update only `JIRA_BASE_URL`, `JIRA_EMAIL`, and `GROQ_BASE_URL`. Secret values remain in `.env`.

## Remaining Blockers

- The currently configured Groq client was blocked with Cloudflare error 1010. Do not retry until the provider/admin clears the block.
- Phase 2 must pass before test-plan generation logic is implemented.
