"""The bootstrap must deliver the refresh token somewhere usable without
printing it. In May a code-scanning fix redacted the printout, which left the
script unable to hand over the token at all (found 12/16)."""

import importlib.util
from pathlib import Path
from unittest.mock import MagicMock, patch

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "gmail_oauth_bootstrap.py"
spec = importlib.util.spec_from_file_location("gmail_oauth_bootstrap", SCRIPT)
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


def test_sets_each_secret_via_stdin_not_argv():
    ok = MagicMock(returncode=0, stderr="")
    with patch.object(bootstrap.subprocess, "run", return_value=ok) as run:
        failed = bootstrap.set_github_secrets({"A": "secret-a", "B": "secret-b"}, repo="o/r")
    assert failed == []
    assert run.call_count == 2
    for call, (name, value) in zip(run.call_args_list, [("A", "secret-a"), ("B", "secret-b")]):
        assert call.args[0] == ["gh", "secret", "set", name, "-R", "o/r"]
        assert call.kwargs["input"] == value
        assert value not in " ".join(call.args[0])


def test_reports_failures():
    bad = MagicMock(returncode=1, stderr="HTTP 403")
    with patch.object(bootstrap.subprocess, "run", return_value=bad):
        assert bootstrap.set_github_secrets({"A": "x"}, repo="o/r") == ["A"]


def test_never_prints_secret_values(capsys):
    ok = MagicMock(returncode=0, stderr="")
    with patch.object(bootstrap.subprocess, "run", return_value=ok):
        bootstrap.set_github_secrets({"GMAIL_OAUTH_REFRESH_TOKEN": "1//super-secret"}, repo="o/r")
    out = capsys.readouterr()
    assert "1//super-secret" not in out.out + out.err


def test_main_hands_refresh_token_to_github(tmp_path, monkeypatch):
    secret_file = tmp_path / "client_secret.json"
    secret_file.write_text('{"installed": {"client_id": "cid", "client_secret": "csec"}}')
    monkeypatch.setattr(bootstrap, "CLIENT_SECRET_PATH", secret_file)
    flow = MagicMock()
    flow.run_local_server.return_value = MagicMock(refresh_token="rtok")
    with patch.object(bootstrap.InstalledAppFlow, "from_client_secrets_file", return_value=flow), \
         patch.object(bootstrap, "set_github_secrets", return_value=[]) as setter:
        bootstrap.main()
    setter.assert_called_once_with({
        "GMAIL_OAUTH_CLIENT_ID": "cid",
        "GMAIL_OAUTH_CLIENT_SECRET": "csec",
        "GMAIL_OAUTH_REFRESH_TOKEN": "rtok",
    })
