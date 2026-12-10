"""Prepare disposable reset credentials and obtain the actual worker email."""

import argparse
import base64
import json
import secrets
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

from prepare_activation import (
    BASE_URL, FRONTEND_URL, ROOT, wait_for_activation_email,
)

ENVIRONMENT = ROOT / ".local" / "postman-password-reset.environment.json"


def request_api(route, payload=None):
    """Call the local API and parse the success response."""
    headers = {"Content-Type": "application/json", "Origin": FRONTEND_URL}
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(BASE_URL + route, body, headers)
    with urlopen(request, timeout=15) as result:
        return json.load(result)


def create_test_account():
    """Create and activate one fictitious account for the reset run."""
    email = f"reset-test-{secrets.token_hex(8)}@example.com"
    password = secrets.token_urlsafe(24)
    result = request_api("register/", {
        "email": email, "password": password, "confirmed_password": password,
    })
    identifier = str(result["user"]["id"]).encode()
    uid = base64.urlsafe_b64encode(identifier).decode().rstrip("=")
    request_api(f"activate/{uid}/{result['token']}/")
    return {"reset_email": email, "old_password": password,
            "new_password": secrets.token_urlsafe(24)}


def read_reset_parameters(email):
    """Read the real reset email and extract its frontend link parameters."""
    link = wait_for_activation_email(email, page="confirm_password")
    query = parse_qs(urlparse(link).query)
    return {"reset_uid": query["uid"][0], "reset_token": query["token"][0]}


def write_environment(values):
    """Save short-lived test values in a local Postman environment."""
    data = {"name": "Videoflix local reset", "values": [
        {"key": key, "value": value, "enabled": True, "type": "secret"}
        for key, value in values.items()
    ]}
    ENVIRONMENT.touch(mode=0o600, exist_ok=True)
    ENVIRONMENT.chmod(0o600)
    ENVIRONMENT.write_text(json.dumps(data, indent=2) + "\n")


def main():
    """Create a test account and optionally request its reset by API."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    values = create_test_account()
    if not args.browser:
        request_api("password_reset/", {"email": values["reset_email"]})
        values.update(read_reset_parameters(values["reset_email"]))
    write_environment(values)
    print(f"Private environment: {ENVIRONMENT}")


if __name__ == "__main__":
    main()
