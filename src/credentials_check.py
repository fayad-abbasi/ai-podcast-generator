"""Check the Gmail credentials the pipelines depend on, without doing any work.

Runs daily from .github/workflows/credentials-check.yml so a revoked OAuth
refresh token or Gmail app password surfaces before a scheduled run fails.

    python -m src.credentials_check
"""

import smtplib
import sys

from src.email_publish import SMTP_HOST, SMTP_PORT, smtp_creds_from_env
from src.sources._gmail_client import _build_service


def check_gmail() -> str | None:
    """Refresh the OAuth token and make one cheap read. None means healthy."""
    try:
        _build_service().users().getProfile(userId="me").execute()
    except Exception as e:
        return f"Gmail OAuth (newsletter ingest): {type(e).__name__}: {e}"
    return None


def check_smtp() -> str | None:
    """Log in to Gmail SMTP without sending anything. None means healthy."""
    try:
        creds = smtp_creds_from_env()
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as server:
            server.starttls()
            server.login(creds["sender"], creds["password"])
    except smtplib.SMTPAuthenticationError as e:
        return (
            f"Gmail SMTP (digest email): login rejected ({e.smtp_code}). "
            "Create a new app password and update the GMAIL_APP_PASSWORD secret."
        )
    except Exception as e:
        return f"Gmail SMTP (digest email): {type(e).__name__}: {e}"
    return None


def main() -> int:
    problems = [p for p in (check_gmail(), check_smtp()) if p]
    if not problems:
        print("All credentials OK")
        return 0
    for p in problems:
        print(p)
    return 1


if __name__ == "__main__":
    sys.exit(main())
