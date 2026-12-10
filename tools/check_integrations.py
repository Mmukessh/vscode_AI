import base64
import argparse
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.config import get_setting, load_env_file

DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
TIMEOUT_SECONDS = 15


class IntegrationError(Exception):
    pass


def required_values(names):
    missing = [name for name in names if not get_setting(name)]
    if missing:
        raise IntegrationError("Missing configuration: " + ", ".join(missing))


def sanitized_http_error(error):
    detail = ""
    try:
        payload = json.loads(error.read().decode("utf-8", errors="replace"))
    except (AttributeError, UnicodeDecodeError, json.JSONDecodeError):
        payload = {}

    if isinstance(payload, dict):
        values = []
        for key in ("error_code", "error_name", "title", "detail", "what_you_should_do"):
            value = payload.get(key)
            if isinstance(value, (str, int)):
                values.append(str(value))
        detail = ": ".join(values)

    sensitive_values = (
        get_setting("GROQ_API_KEY"),
        get_setting("JIRA_API_TOKEN"),
        get_setting("JIRA_EMAIL"),
    )
    for sensitive_value in sensitive_values:
        if sensitive_value:
            detail = detail.replace(sensitive_value, "[REDACTED]")

    message = "HTTP {} {}".format(error.code, error.reason)
    if detail:
        message += " - " + detail[:700]
    return message


def get_json(url, headers, body=None):
    headers = dict(headers)
    headers.setdefault("User-Agent", "Jira-Test-Plan-Studio/1.0")
    request = Request(url, data=body, headers=headers)
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise IntegrationError(sanitized_http_error(error)) from None
    except (URLError, TimeoutError) as error:
        reason = getattr(error, "reason", error)
        raise IntegrationError("Connection failed: {}".format(reason)) from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise IntegrationError("Service returned an invalid JSON response") from None


def check_jira():
    required_values(("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN"))
    base_url = get_setting("JIRA_BASE_URL").rstrip("/")
    credentials = "{}:{}".format(
        get_setting("JIRA_EMAIL"),
        get_setting("JIRA_API_TOKEN"),
    ).encode("utf-8")
    authorization = base64.b64encode(credentials).decode("ascii")
    headers = {"Authorization": "Basic " + authorization, "Accept": "application/json"}
    try:
        get_json(base_url + "/rest/api/3/myself", headers)
    except IntegrationError as error:
        if not str(error).startswith("HTTP 404"):
            raise
        get_json(base_url + "/rest/api/2/myself", headers)


def check_groq():
    model_ids = list_groq_model_ids()
    model = select_groq_model(model_ids)
    base_url = get_setting("GROQ_BASE_URL") or DEFAULT_GROQ_BASE_URL
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": "Reply with OK."}],
            "max_completion_tokens": 1,
        }
    ).encode("utf-8")
    response = get_json(
        base_url.rstrip("/") + "/chat/completions",
        {
            "Authorization": "Bearer " + get_setting("GROQ_API_KEY"),
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        body,
    )
    if not isinstance(response, dict) or not isinstance(response.get("choices"), list) or not response["choices"]:
        raise IntegrationError("Chat completion returned no choices")


def select_groq_model(model_ids):
    if not model_ids:
        raise IntegrationError("No models are available to the configured Groq account")
    return model_ids[0]


def list_groq_model_ids():
    required_values(("GROQ_API_KEY",))
    base_url = get_setting("GROQ_BASE_URL") or DEFAULT_GROQ_BASE_URL
    response = get_json(
        base_url.rstrip("/") + "/models",
        {
            "Authorization": "Bearer " + get_setting("GROQ_API_KEY"),
            "Accept": "application/json",
        },
    )
    models = response.get("data") if isinstance(response, dict) else None
    if not isinstance(models, list):
        raise IntegrationError("Model list response has an unexpected format")
    return sorted(
        model["id"]
        for model in models
        if isinstance(model, dict) and isinstance(model.get("id"), str)
    )


def report(service, check):
    try:
        check()
    except IntegrationError as error:
        print("{}: NOT READY - {}".format(service, error))
        return False
    print("{}: CONNECTED".format(service))
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path, help="Path to the local environment file")
    parser.add_argument(
        "--list-groq-models",
        action="store_true",
        help="List model IDs available to the configured Groq account",
    )
    args = parser.parse_args()
    load_env_file(args.env_file)
    if args.list_groq_models:
        try:
            model_ids = list_groq_model_ids()
        except IntegrationError as error:
            print("Groq: NOT READY - {}".format(error))
            return 1
        for model_id in model_ids:
            print(model_id)
        return 0
    jira_ok = report("Jira", check_jira)
    groq_ok = report("Groq", check_groq)
    return 0 if jira_ok and groq_ok else 1


if __name__ == "__main__":
    sys.exit(main())
