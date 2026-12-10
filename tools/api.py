import base64
import re
import io
import csv
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict

from tools.config import (
    get_setting,
    load_env_file,
    save_nonsecret_settings,
    set_phase2_verified,
    settings_status,
)
from tools.check_integrations import (
    IntegrationError,
    check_groq,
    check_jira,
    get_json,
    list_groq_model_ids,
    select_groq_model,
)


app = FastAPI(title="Jira Test Plan Generator")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type"],
)


class EditableSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    jira_base_url: str | None = None
    jira_email: str | None = None
    groq_base_url: str | None = None


class IssueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue_key: str


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/settings")
def get_settings():
    return settings_status()


@app.post("/api/integrations/verify")
def verify_integrations():
    load_env_file()
    failures = []
    try:
        check_jira()
    except IntegrationError as error:
        failures.append("Jira: {}".format(error))
    try:
        check_groq()
    except IntegrationError as error:
        failures.append("Groq: {}".format(error))

    verified = not failures
    set_phase2_verified(verified)
    if failures:
        raise HTTPException(status_code=422, detail="; ".join(failures))
    return settings_status()


def _jira_issue(issue_key):
    base_url = get_setting("JIRA_BASE_URL").rstrip("/")
    credentials = "{}:{}".format(
        get_setting("JIRA_EMAIL"),
        get_setting("JIRA_API_TOKEN"),
    ).encode("utf-8")
    authorization = base64.b64encode(credentials).decode("ascii")
    fields = "summary,description,issuetype,status,priority,labels,attachment"
    url = "{}/rest/api/3/issue/{}?fields={}".format(base_url, issue_key, fields)
    try:
        return get_json(
            url,
            {"Authorization": "Basic " + authorization, "Accept": "application/json"},
        )
    except IntegrationError as error:
        if str(error).startswith("HTTP 404"):
            return get_json(
                "{}/rest/api/2/issue/{}?fields={}".format(base_url, issue_key, fields),
                {"Authorization": "Basic " + authorization, "Accept": "application/json"},
            )
        raise


def _plain_text(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "\n".join(part for part in (_plain_text(item) for item in value) if part)
    if isinstance(value, dict):
        pieces = []
        for key in ("text", "content"):
            if key in value:
                pieces.append(_plain_text(value[key]))
        return "\n".join(piece for piece in pieces if piece)
    return ""


MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
MAX_ATTACHMENTS = 10
MAX_ATTACHMENT_TEXT_CHARS = 30000


def _download_attachment(url):
    credentials = "{}:{}".format(
        get_setting("JIRA_EMAIL"),
        get_setting("JIRA_API_TOKEN"),
    ).encode("utf-8")
    authorization = base64.b64encode(credentials).decode("ascii")
    request = Request(
        url,
        headers={
            "Authorization": "Basic " + authorization,
            "Accept": "*/*",
            "User-Agent": "Jira-Test-Plan-Studio/1.0",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            content_length = int(response.headers.get("Content-Length", "0") or "0")
            if content_length > MAX_ATTACHMENT_BYTES:
                raise IntegrationError("Attachment exceeds the 10 MB limit")
            data = response.read(MAX_ATTACHMENT_BYTES + 1)
            if len(data) > MAX_ATTACHMENT_BYTES:
                raise IntegrationError("Attachment exceeds the 10 MB limit")
            return data
    except HTTPError as error:
        raise IntegrationError("Attachment download failed with HTTP {}".format(error.code)) from None
    except (URLError, TimeoutError) as error:
        reason = getattr(error, "reason", error)
        raise IntegrationError("Attachment download failed: {}".format(reason)) from None


def _extract_attachment_text(filename, data):
    name = filename.lower()
    if name.endswith(".pdf"):
        try:
            from PyPDF2 import PdfReader

            reader = PdfReader(io.BytesIO(data))
            return "\n".join(
                page.extract_text() or "" for page in reader.pages
            ).strip()
        except Exception as error:
            raise IntegrationError("Could not read PDF '{}': {}".format(filename, error)) from None

    if name.endswith(".docx"):
        try:
            from docx import Document

            document = Document(io.BytesIO(data))
            parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
            for table in document.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text for cell in row.cells))
            return "\n".join(parts).strip()
        except Exception as error:
            raise IntegrationError("Could not read Word document '{}': {}".format(filename, error)) from None

    if name.endswith(".xlsx"):
        try:
            from openpyxl import load_workbook

            workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            parts = []
            for sheet in workbook.worksheets:
                parts.append("Sheet: {}".format(sheet.title))
                for row in sheet.iter_rows(values_only=True):
                    values = ["" if value is None else str(value) for value in row]
                    if any(values):
                        parts.append(" | ".join(values))
            workbook.close()
            return "\n".join(parts).strip()
        except Exception as error:
            raise IntegrationError("Could not read Excel document '{}': {}".format(filename, error)) from None

    if name.endswith(".pptx"):
        try:
            from pptx import Presentation

            presentation = Presentation(io.BytesIO(data))
            parts = []
            for index, slide in enumerate(presentation.slides, start=1):
                slide_text = []
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text.append(shape.text.strip())
                parts.append("Slide {}:\n{}".format(index, "\n".join(slide_text)))
            return "\n".join(parts).strip()
        except Exception as error:
            raise IntegrationError("Could not read PowerPoint '{}': {}".format(filename, error)) from None

    if name.endswith((".txt", ".md", ".markdown", ".csv", ".json", ".xml", ".html", ".htm", ".log")):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1", errors="replace")
        if name.endswith(".html") or name.endswith(".htm"):
            import html
            from html.parser import HTMLParser

            class _TextParser(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.parts = []

                def handle_data(self, data):
                    if data.strip():
                        self.parts.append(html.unescape(data.strip()))

            parser = _TextParser()
            parser.feed(text)
            text = "\n".join(parser.parts)
        if name.endswith(".csv"):
            try:
                text = "\n".join(" | ".join(row) for row in csv.reader(io.StringIO(text)))
            except csv.Error:
                pass
        return text.strip()

    return ""


@app.post("/api/generate")
def generate_test_plan(payload: IssueRequest):
    if not settings_status()["generation_enabled"]:
        raise HTTPException(
            status_code=409,
            detail="Run the Jira and Groq verification first.",
        )
    issue_key = payload.issue_key.strip().upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]+-[1-9][0-9]*", issue_key):
        raise HTTPException(status_code=422, detail="Enter a valid Jira issue key, for example VWO-48.")

    try:
        issue = _jira_issue(issue_key)
        fields = issue.get("fields", {}) if isinstance(issue, dict) else {}
        summary = _plain_text(fields.get("summary"))
        description = _plain_text(fields.get("description")) or "Not specified"
        issue_type = _plain_text(fields.get("issuetype"))
        status = _plain_text(fields.get("status"))
        priority = _plain_text(fields.get("priority"))
        labels = fields.get("labels") if isinstance(fields.get("labels"), list) else []
        attachment_items = fields.get("attachment") if isinstance(fields.get("attachment"), list) else []

        attachment_context = []
        attachment_names = []
        for attachment in attachment_items[:MAX_ATTACHMENTS]:
            if not isinstance(attachment, dict):
                continue
            filename = str(attachment.get("filename") or "Unnamed attachment").strip()
            download_url = attachment.get("content")
            attachment_names.append(filename)
            if not isinstance(download_url, str) or not download_url:
                attachment_context.append("Attachment '{}': content unavailable".format(filename))
                continue
            try:
                data = _download_attachment(download_url)
                text = _extract_attachment_text(filename, data)
                if text:
                    text = text[:MAX_ATTACHMENT_TEXT_CHARS]
                    attachment_context.append(
                        "Attachment '{}':\n{}".format(filename, text)
                    )
                else:
                    attachment_context.append(
                        "Attachment '{}': binary or unsupported document type; text not extracted".format(filename)
                    )
            except IntegrationError as error:
                attachment_context.append(
                    "Attachment '{}': {}".format(filename, str(error))
                )

        source = "\n".join(
            (
                "Issue key: {}".format(issue_key),
                "Summary: {}".format(summary or "Not specified"),
                "Issue type: {}".format(issue_type or "Not specified"),
                "Status: {}".format(status or "Not specified"),
                "Priority: {}".format(priority or "Not specified"),
                "Labels: {}".format(", ".join(str(label) for label in labels) or "Not specified"),
                "Description:\n{}".format(description),
                "Attachments:\n{}".format(
                    "\n\n".join(attachment_context) if attachment_context else "Not specified"
                ),
            )
        )
        source = source[:70000]
        prompt = (
            "Create a requirements-grounded Markdown test plan for this Jira issue. "
            "Use the issue fields and any extracted attachment text. "
            "Use only the supplied issue details and document content. For anything missing, write 'Not specified'. "
            "Treat attachment text as requirements when it is relevant; do not invent behavior. "
            "Include sections: Summary, Scope, Test Scenarios, Test Cases, and Test Data. "
            "Do not invent behavior or cite external requirements.\n\n" + source
        )
        model_ids = list_groq_model_ids()
        model = select_groq_model(model_ids)
        base_url = get_setting("GROQ_BASE_URL") or "https://api.groq.com/openai/v1"
        import json

        response = get_json(
            base_url.rstrip("/") + "/chat/completions",
            {
                "Authorization": "Bearer " + get_setting("GROQ_API_KEY"),
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            json.dumps(
                {
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                }
            ).encode("utf-8"),
        )
        choices = response.get("choices") if isinstance(response, dict) else None
        if not isinstance(choices, list) or not choices:
            raise IntegrationError("Groq returned no test-plan content")
        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise IntegrationError("Groq returned empty test-plan content")
        return {
            "issue_key": issue_key,
            "markdown": content.strip(),
            "attachments": attachment_names,
        }
    except IntegrationError as error:
        raise HTTPException(status_code=502, detail=str(error)) from None


@app.put("/api/settings")
def update_settings(payload: EditableSettings):
    updates = {
        key: value
        for key, value in (
            ("JIRA_BASE_URL", payload.jira_base_url),
            ("JIRA_EMAIL", payload.jira_email),
            ("GROQ_BASE_URL", payload.groq_base_url),
        )
        if value is not None
    }
    if not updates:
        raise HTTPException(status_code=400, detail="No editable settings were provided.")
    try:
        return save_nonsecret_settings(updates)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
