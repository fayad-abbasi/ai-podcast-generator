"""Every scheduled workflow must alert through a channel that does not depend on
Gmail. On 12/16 the Gmail token and the SMTP login broke together, so the
failure email could not be sent and the Slack secret was never set."""

from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
SCHEDULED = sorted(p for p in WORKFLOWS.glob("*.yml") if "schedule:" in p.read_text())


def test_there_are_scheduled_workflows():
    names = {p.name for p in SCHEDULED}
    assert {"substack-pm-weekly.yml", "ai-industry-weekly.yml", "credentials-check.yml"} <= names


@pytest.mark.parametrize("path", SCHEDULED, ids=lambda p: p.name)
def test_failure_opens_a_github_issue(path):
    text = path.read_text()
    assert "issues: write" in text, f"{path.name} needs issues: write to open a failure issue"
    assert "scripts/alert_issue.sh" in text, f"{path.name} must call scripts/alert_issue.sh on failure"


def test_alert_script_is_executable():
    script = WORKFLOWS.parent.parent / "scripts" / "alert_issue.sh"
    assert script.exists()
    assert script.stat().st_mode & 0o111, "alert_issue.sh must be executable"
