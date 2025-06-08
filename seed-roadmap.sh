#!/usr/bin/env bash
#
# seed‑roadmap.sh — create draft issues for the v1.0 roadmap
# Prereqs:  gh CLI 2.46+  •  `gh auth login --scopes "project,repo"`  •
#           you know the *project number* (see step 2)

ORG="RedByteTech"                 # change if the project sits under a user
PROJECT_NUMBER=1                 # CHANGE ME → find in the URL  .../projects/<number>
REPO="RedByteTech/warehouse-vision-app"  # where the real code lives

# Roadmap titles & (optional) bodies
readarray -t ITEMS <<'EOF'
Kick‑off & backlog grooming — convert this playbook to GitHub tickets
CI pipeline (lint, type, tests) running green
Driver boundary refactor (+ unit tests)
Pydantic config schema & validation CLI
Deterministic sync test harness (PTP + ONVIF sim)
Workflow DSL v2 spec + parser prototype
Structured logging & Kibana dashboard starter
Docs site MVP (MkDocs + tutorial notebooks)
Beta packaging: PyPI wheel, Win/Mac EXE, Homebrew tap
Release candidate freeze; CHANGELOG & migration guide
Hardening phase & pilot installs
v 1.0 GA release 🎉
EOF

echo "Seeding ${#ITEMS[@]} draft issues into Project #$PROJECT_NUMBER …"
for title in "${ITEMS[@]}"; do
  gh project item-create "$PROJECT_NUMBER" \
       --owner "$ORG" \
       --title "$title" \
       --body "Auto‑generated from the v1.0 roadmap. Edit me for details." \
       --format none
done
echo "✅  Done!  Go back to the Project view → convert draft issues to real issues when ready." 