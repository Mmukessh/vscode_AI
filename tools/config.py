import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values


ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_ENV = ROOT / "Templetes" / "BLAST_Framwork" / ".env"
ALIASES = {
    "JIRA_EMAILID": "JIRA_EMAIL",
}
_PHASE2_VERIFIED = False


def default_env_file():
    root_env = ROOT / ".env"
    if root_env.is_file():
        return root_env
    return FRAMEWORK_ENV


def load_env_file(env_path=None):
    path = Path(env_path) if env_path else default_env_file()
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_file():
        return path

    for name, value in dotenv_values(path).items():
        if value is None:
            continue
        key = name.strip().upper()
        key = ALIASES.get(key, key)
        if key:
            os.environ.setdefault(key, value.strip())
    return path


def get_setting(key):
    return os.environ.get(key, "").strip()


def set_phase2_verified(verified):
    global _PHASE2_VERIFIED
    _PHASE2_VERIFIED = bool(verified)


def _safe_url(value):
    if not value:
        return ""
    try:
        parsed = urlsplit(value)
    except ValueError:
        return ""
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.netloc
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        return ""
    return value.rstrip("/")


def settings_status():
    load_env_file()
    jira_required = ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN")
    groq_required = ("GROQ_API_KEY",)
    jira_missing = [key for key in jira_required if not get_setting(key)]
    groq_missing = [key for key in groq_required if not get_setting(key)]
    return {
        "jira_configured": not jira_missing,
        "jira_missing": jira_missing,
        "groq_configured": not groq_missing,
        "groq_missing": groq_missing,
        "jira_base_url": _safe_url(get_setting("JIRA_BASE_URL")),
        "jira_email": get_setting("JIRA_EMAIL"),
        "groq_base_url": _safe_url(get_setting("GROQ_BASE_URL")),
        "phase2_verified": _PHASE2_VERIFIED,
        "generation_enabled": _PHASE2_VERIFIED and not jira_missing and not groq_missing,
    }


def _validate_base_url(name, value, required):
    normalized = value.strip().rstrip("/")
    if not normalized:
        if required:
            raise ValueError("{} is required.".format(name))
        return ""
    try:
        parsed = urlsplit(normalized)
        valid = (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
            and parsed.username is None
            and parsed.password is None
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("{} must be an HTTP(S) base URL without credentials, query, or fragment.".format(name))
    return normalized


def save_nonsecret_settings(updates):
    global _PHASE2_VERIFIED
    _PHASE2_VERIFIED = False
    allowed = {"JIRA_BASE_URL", "JIRA_EMAIL", "GROQ_BASE_URL"}
    if not updates or not set(updates).issubset(allowed):
        raise ValueError("Only Jira/Groq base URLs and Jira email may be updated here.")

    normalized = {}
    if "JIRA_BASE_URL" in updates:
        normalized["JIRA_BASE_URL"] = _validate_base_url(
            "JIRA_BASE_URL", updates["JIRA_BASE_URL"], required=True
        )
    if "GROQ_BASE_URL" in updates:
        normalized["GROQ_BASE_URL"] = _validate_base_url(
            "GROQ_BASE_URL", updates["GROQ_BASE_URL"], required=False
        )
    if "JIRA_EMAIL" in updates:
        email = updates["JIRA_EMAIL"].strip()
        if not email or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("JIRA_EMAIL must be a valid email address.")
        normalized["JIRA_EMAIL"] = email

    env_path = default_env_file()
    if not env_path.is_absolute():
        env_path = ROOT / env_path
    env_path.parent.mkdir(parents=True, exist_ok=True)

    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.is_file() else []
    seen = set()
    output = []
    for line in lines:
        match = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        key = match.group(1).upper() if match else ""
        key = ALIASES.get(key, key)
        if key not in normalized:
            output.append(line)
            continue
        if key not in seen:
            output.append("{}={}".format(key, _quote_env_value(normalized[key])))
            seen.add(key)

    for key, value in normalized.items():
        if key not in seen:
            output.append("{}={}".format(key, _quote_env_value(value)))

    temp_dir = ROOT / ".tmp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=temp_dir,
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write("\n".join(output) + "\n")
        os.replace(temp_path, env_path)
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()

    os.environ.update(normalized)
    return settings_status()


def _quote_env_value(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return '"{}"'.format(escaped)
