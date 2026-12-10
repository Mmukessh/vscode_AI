# Findings

## Objective

Read `B.L.A.S.T.md` and `objective.md`, then create a lightweight React application that accepts a Jira issue key and generates a test plan using Jira and Groq.

## Confirmed Decisions

- North star: reusable app for configuring integrations, entering a Jira issue key, and generating a requirements-based test plan.
- Source of truth: only the entered Jira issue; do not fetch linked issues, comments, or attachments.
- Delivery: preview in the app and download as `test-plan-<issue-key>.md`.
- Credentials: read from local `.env`; Settings should show configured/missing status and non-secret options.
- Security: server-side proxy; do not expose credentials to browser JavaScript, persist them in browser storage, or log them.
- Content: use documented requirements only and mark gaps as `Not specified`.

## Proposed Technical Shape

- React + TypeScript client.
- Small Python API service in keeping with the BLAST tools guidance.
- Jira and Groq requests are performed by the server, not directly by the browser.
- Environment configuration: `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `GROQ_API_KEY`, and optional `GROQ_BASE_URL`.
- Issue key and selected non-secret model are request data, not credentials.

## Open / Unverified

- Jira environment type and actual base URL are not specified.
- A local `.env` exists under `Templetes/BLAST_Framwork` and is Git-ignored. Its key names include Jira email/token and Groq API key; values were not displayed.
- The malformed Jira base URL entry was normalized to a dotenv `JIRA_BASE_URL=...` assignment without displaying or changing its value.
- Jira base URL is set to the provided Atlassian site root. Current Jira authentication check succeeds.
- Groq returns Cloudflare HTTP 403, error 1010 `browser_signature_banned`; the response says the site owner blocks this client signature and explicitly says not to retry. Do not attempt to evade the block by changing the client signature or routing around it.
- Model auto-selection requires successful access to the Groq models endpoint. The currently observed provider block prevents verification; do not make further calls until it is cleared.
- The React UI and FastAPI settings service are running locally. Generation remains disabled while `phase2_verified` is false.
- User clarified that the requested mode setting is light/dark appearance mode.
- User approved editable non-secret Jira/Groq connection settings, while keeping API tokens in `.env`.
- User requested the model name field be removed and chose automatic selection from models available to the Groq account.
- A custom Groq API endpoint is optional and may be configured with `GROQ_BASE_URL`.
- Full generation implementation is gated on successful Jira/Groq checks.
- No external sources were accessed; external research was previously declined.

## Local Prior Art

- `..\TestCaseGenaration_Prompt.md` has a candidate table format: Test ID, Description, Pre-conditions, Steps, Expected Result, and Priority. The plan proposes using this familiar format unless the issue calls for a different structure.
