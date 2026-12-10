"""Prepare a real local activation email for the Postman email collection."""

import json
import re
import secrets
import time
from email import policy
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "http://127.0.0.1:8000/api/"
FRONTEND_URL = "http://127.0.0.1:5500"
ENVIRONMENT_PATH = ROOT / ".local" / "postman-email.environment.json"


def register_test_account(email):
    """Use the real API to create one fictitious, inactive account."""
    password = secrets.token_urlsafe(24)
    data = {
        "email": email, "password": password, "confirmed_password": password,
    }
    request = Request(
        BASE_URL + "register/", json.dumps(data).encode(),
        {"Content-Type": "application/json", "Origin": FRONTEND_URL},
    )
    with urlopen(request, timeout=15) as response:
        if response.status != 201:
            raise RuntimeError("Registration did not return 201.")


def read_activation_link(path, email, page="activate"):
    """Extract the link from the recipient's actual local text email."""
    message = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
    if message["To"] != email:
        return None
    part = message.get_body(preferencelist=("plain",))
    if part is None:
        return None
    prefix = f"{FRONTEND_URL}/pages/auth/{page}.html?"
    match = re.search(re.escape(prefix) + r"\S+", part.get_content())
    return match.group() if match else None


def wait_for_activation_email(email, page="activate"):
    """Wait up to fifteen seconds for the real worker's file-backend mail."""
    for _ in range(60):
        for path in (ROOT / ".local" / "emails").glob("*.log"):
            link = read_activation_link(path, email, page)
            if link:
                return link
        time.sleep(0.25)
    raise RuntimeError("No account mail found; check backend/worker logs.")


def write_environment(email, link):
    """Keep the email token in an ignored, private runtime environment."""
    params = parse_qs(urlparse(link).query)
    values = {"base_url": BASE_URL, "frontend_url": FRONTEND_URL,
              "activation_uid": params["uid"][0],
              "activation_token": params["token"][0], "run_email": email}
    data = {"name": "Videoflix local email", "values": [
        {"key": key, "value": value, "enabled": True,
         "type": "secret" if "token" in key else "default"}
        for key, value in values.items()
    ]}
    ENVIRONMENT_PATH.touch(mode=0o600, exist_ok=True)
    ENVIRONMENT_PATH.chmod(0o600)
    ENVIRONMENT_PATH.write_text(json.dumps(data, indent=2) + "\n")


def main():
    """Register a runtime account and prepare its real email link."""
    email = f"mail-test-{secrets.token_hex(8)}@example.com"
    register_test_account(email)
    link = wait_for_activation_email(email)
    write_environment(email, link)
    print("Real registration and worker email completed.")
    print(f"Private Postman environment: {ENVIRONMENT_PATH}")


if __name__ == "__main__":
    main()
