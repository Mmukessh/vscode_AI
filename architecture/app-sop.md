# Test Plan Generator - Application SOP

## Goal

Provide a local interface for entering a Jira issue key, viewing integration configuration status, and (after the BLAST integration gate is passed) generating a Markdown test plan from that issue.

## Current Build Boundary

The current implementation is a UI/API scaffold only. Generation is disabled until both Jira and Groq pass the Phase 2 handshake. Do not add a mock response or enable generation based only on the presence of configuration values.

## Inputs and Data Flow

1. The browser sends the issue key to the local API only after generation is implemented and Phase 2 is complete.
2. The API reads Jira and Groq credentials from a local `.env`.
3. The API must never return or log credential values.
4. Only the requested Jira issue may be used. Do not fetch comments, attachments, or linked issues.
5. Generated content must use documented issue details only; missing details must be labeled `Not specified`.

## Settings

- Report configured/missing status and non-secret settings only.
- Provide a light/dark appearance control in the frontend.
- Appearance mode is a non-secret UI preference and may be stored client-side; integration credentials must never be stored client-side.
- Do not return secrets, raw authorization values, or credential-bearing URLs.
- Local environment files must remain untracked.
- Support the root `.env` file. For current workspace compatibility, if the root file is absent, configuration may be read from `Templetes/BLAST_Framwork/.env`.

## Error Handling

- Display clear, actionable configuration and service errors.
- Do not fall back to fabricated issue data or a sample plan.
- Sanitize errors so secrets and authorization headers cannot be exposed.

## Phase 2 Handshake

- Verify Jira authorization with the configured Jira account.
- Verify Groq authorization by discovering account-available models and sending a minimal chat-completions request with a selected available model.
- Do not proceed to full generation logic if either check fails.
