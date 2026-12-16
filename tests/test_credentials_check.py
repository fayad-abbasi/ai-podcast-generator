"""The credentials check runs daily so a revoked Gmail token or app password
shows up before the Tuesday/Friday pipeline run, not during it (12/16 failure)."""

import smtplib
from unittest.mock import MagicMock, patch

from src import credentials_check
from src.sources._gmail_client import GmailAuthError

SMTP_ENV = {"GMAIL_SENDER": "me@example.com", "GMAIL_APP_PASSWORD": "pw", "NOTIFY_EMAIL": "me@example.com"}


def _set_smtp_env(monkeypatch):
    for k, v in SMTP_ENV.items():
        monkeypatch.setenv(k, v)


class TestCheckGmail:
    def test_ok_when_profile_call_succeeds(self):
        svc = MagicMock()
        svc.users.return_value.getProfile.return_value.execute.return_value = {"emailAddress": "me@example.com"}
        with patch.object(credentials_check, "_build_service", return_value=svc):
            assert credentials_check.check_gmail() is None

    def test_reports_revoked_token(self):
        with patch.object(credentials_check, "_build_service", side_effect=GmailAuthError("Gmail refresh token expired or revoked")):
            problem = credentials_check.check_gmail()
        assert problem is not None
        assert problem.startswith("Gmail OAuth")
        assert "expired or revoked" in problem


class TestCheckSmtp:
    def test_ok_when_login_succeeds(self, monkeypatch):
        _set_smtp_env(monkeypatch)
        server = MagicMock()
        with patch.object(credentials_check.smtplib, "SMTP") as smtp:
            smtp.return_value.__enter__.return_value = server
            assert credentials_check.check_smtp() is None
        server.login.assert_called_once_with("me@example.com", "pw")
        server.send_message.assert_not_called()

    def test_reports_rejected_app_password(self, monkeypatch):
        _set_smtp_env(monkeypatch)
        server = MagicMock()
        server.login.side_effect = smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")
        with patch.object(credentials_check.smtplib, "SMTP") as smtp:
            smtp.return_value.__enter__.return_value = server
            problem = credentials_check.check_smtp()
        assert problem.startswith("Gmail SMTP")
        assert "GMAIL_APP_PASSWORD" in problem

    def test_reports_dropped_connection(self, monkeypatch):
        _set_smtp_env(monkeypatch)
        with patch.object(credentials_check.smtplib, "SMTP", side_effect=smtplib.SMTPServerDisconnected("Connection unexpectedly closed")):
            problem = credentials_check.check_smtp()
        assert problem.startswith("Gmail SMTP")
        assert "Connection unexpectedly closed" in problem

    def test_reports_missing_env(self, monkeypatch):
        for k in SMTP_ENV:
            monkeypatch.delenv(k, raising=False)
        assert "Missing SMTP env vars" in credentials_check.check_smtp()


class TestMain:
    def test_exit_zero_when_all_ok(self, capsys):
        with patch.object(credentials_check, "check_gmail", return_value=None), \
             patch.object(credentials_check, "check_smtp", return_value=None):
            assert credentials_check.main() == 0

    def test_exit_one_and_lists_every_problem(self, capsys):
        with patch.object(credentials_check, "check_gmail", return_value="Gmail OAuth: revoked"), \
             patch.object(credentials_check, "check_smtp", return_value="Gmail SMTP: rejected"):
            assert credentials_check.main() == 1
        out = capsys.readouterr().out
        assert "Gmail OAuth: revoked" in out and "Gmail SMTP: rejected" in out
