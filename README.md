# Jira Test Plan Studio

A lightweight React and Python application for generating test plans from a single Jira issue.

## Current status

The interface and local settings API are scaffolded. Test-plan generation remains disabled until Jira and Groq connections pass the BLAST Phase 2 checks. No sample or mock issue data is used.

## Configuration

1. Copy `.env.example` to `.env` in the workspace root.
2. Set `JIRA_API_TOKEN` and `GROQ_API_KEY` in `.env`. Jira base URL, Jira email, and optional `GROQ_BASE_URL` can also be edited in the app's Settings.
3. The app selects a model from the models available to the configured Groq account; no model ID setting is required.
4. Keep `.env` local; it is excluded from Git.

The app also reads `Templetes/BLAST_Framwork/.env` when no root `.env` is present, for compatibility with the current workspace setup. Settings edits only non-secret fields and writes them to the selected local `.env`; secret values remain server-side.

## Run locally

Install the backend dependencies:

```powershell
python -m pip install -r requirements.txt
```

Start the API in one terminal:

```powershell
python -m uvicorn tools.api:app --reload --host 127.0.0.1 --port 8000
```

Install and start the frontend in another terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open the local URL printed by Vite. The frontend proxies `/api` requests to the local API.

## Verify integrations

After local configuration is complete, run:

```powershell
python tools/check_integrations.py
```

To check a specific local environment file without copying it:

```powershell
python tools/check_integrations.py --env-file Templetes/BLAST_Framwork/.env
```

The checker verifies Jira authorization, discovers models available to the Groq account, and sends a minimal one-token chat request using an available model. It reports service status and missing setting names only; it does not print credentials.
