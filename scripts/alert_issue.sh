#!/usr/bin/env bash
# Open (or comment on) a GitHub issue for a failed scheduled workflow.
# Gmail-independent on purpose: on 12/16 the Gmail token and the SMTP login
# broke together, so the failure email never went out.
#
#   scripts/alert_issue.sh "<title>" "<body>"     # needs GH_TOKEN with issues: write
set -euo pipefail
title=$1
body=$2

gh label create pipeline-failure --color B60205 \
  --description "A scheduled workflow failed" --force >/dev/null

# One open issue per title: repeat failures add a comment instead of a new issue.
number=$(gh issue list --label pipeline-failure --state open --limit 100 \
  --json number,title --jq '.[] | "\(.number)\t\(.title)"' |
  awk -F'\t' -v t="$title" '$2 == t { print $1; exit }')

if [ -n "$number" ]; then
  gh issue comment "$number" --body "$body"
else
  gh issue create --title "$title" --label pipeline-failure \
    --assignee "${GITHUB_REPOSITORY_OWNER:-}" --body "$body"
fi
