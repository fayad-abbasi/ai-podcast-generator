"""One-time bootstrap: open a browser, sign in to Gmail, capture a refresh token.

Run this from the repo root with `client_secret.json` (downloaded from GCP)
in the same directory:

    python scripts/gmail_oauth_bootstrap.py

The script writes three GitHub repository secrets with `gh secret set`
(stdin, never printed), so `gh` must be logged in with access to this repo:
  - GMAIL_OAUTH_CLIENT_ID
  - GMAIL_OAUTH_CLIENT_SECRET
  - GMAIL_OAUTH_REFRESH_TOKEN

After the secrets are set, delete the local `client_secret.json` (it contains
the same client_id + client_secret values, and is gitignored anyway):

    rm client_secret.json

Re-run this script if the refresh token ever stops working — Google revokes
refresh tokens on a Google password change, after 6+ months unused, or if the
OAuth consent screen flips back to Testing mode.
"""

import json
import subprocess
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
CLIENT_SECRET_PATH = Path(__file__).resolve().parent.parent / "client_secret.json"
REPO = "fayad-abbasi/ai-podcast-generator"


def set_github_secrets(values: dict[str, str], repo: str = REPO) -> list[str]:
    """Write each secret via `gh secret set`, value on stdin. Returns names that failed."""
    failed = []
    for name, value in values.items():
        result = subprocess.run(
            ["gh", "secret", "set", name, "-R", repo],
            input=value, text=True, capture_output=True,
        )
        if result.returncode != 0:
            failed.append(name)
            print(f"ERROR setting {name}: {result.stderr.strip()}", file=sys.stderr)
        else:
            print(f"Set {name}")
    return failed


def main() -> None:
    if not CLIENT_SECRET_PATH.exists():
        print(
            f"ERROR: expected {CLIENT_SECRET_PATH} to exist.\n"
            f"Download the OAuth 2.0 client JSON from GCP Console → APIs & "
            f"Services → Credentials → your OAuth client → Download JSON, then "
            f"save it as `client_secret.json` in the repo root.",
            file=sys.stderr,
        )
        sys.exit(1)

    with CLIENT_SECRET_PATH.open() as f:
        client_data = json.load(f).get("installed", {})
    client_id = client_data.get("client_id", "")
    client_secret = client_data.get("client_secret", "")

    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET_PATH), SCOPES)
    print("\nOpening your browser for Google sign-in...")
    print("Sign in as fayadabbasi3@gmail.com and approve readonly Gmail access.\n")

    creds = flow.run_local_server(
        port=0,
        prompt="consent",          # forces refresh_token even on re-runs
        access_type="offline",     # ensures refresh_token is returned
    )

    if not creds.refresh_token:
        print(
            "ERROR: no refresh token returned. Most likely cause: this Gmail "
            "account has previously authorized this OAuth client and Google "
            "skipped consent. Revoke the existing grant at "
            "https://myaccount.google.com/permissions and re-run.",
            file=sys.stderr,
        )
        sys.exit(1)

    failed = set_github_secrets({
        "GMAIL_OAUTH_CLIENT_ID": client_id,
        "GMAIL_OAUTH_CLIENT_SECRET": client_secret,
        "GMAIL_OAUTH_REFRESH_TOKEN": creds.refresh_token,
    })
    if failed:
        print("\nSome secrets were not set (errors above). Fix gh auth and re-run.", file=sys.stderr)
        sys.exit(1)
    print("\nAll three secrets set. Now delete the local file:\n    rm client_secret.json")


if __name__ == "__main__":
    main()
