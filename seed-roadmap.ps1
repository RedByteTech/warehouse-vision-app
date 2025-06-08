# seed-roadmap.ps1 - create draft issues for the v1.0 roadmap
# Prereqs: gh CLI 2.46+ and gh auth login --scopes "project,repo"

$ORG = "RedByteTech"
$PROJECT_NUMBER = 1
$REPO = "RedByteTech/warehouse-vision-app"

# Roadmap titles
$ITEMS = @(
    'Kick-off and backlog grooming - convert this playbook to GitHub tickets',
    'CI pipeline (lint, type, tests) running green',
    'Driver boundary refactor (plus unit tests)',
    'Pydantic config schema and validation CLI',
    'Deterministic sync test harness (PTP plus ONVIF sim)',
    'Workflow DSL v2 spec plus parser prototype',
    'Structured logging and Kibana dashboard starter',
    'Docs site MVP (MkDocs plus tutorial notebooks)',
    'Beta packaging: PyPI wheel, Win/Mac EXE, Homebrew tap',
    'Release candidate freeze; CHANGELOG and migration guide',
    'Hardening phase and pilot installs',
    'v 1.0 GA release'
)

Write-Host "Seeding $($ITEMS.Count) draft issues into Project #$PROJECT_NUMBER ..."

foreach ($title in $ITEMS) {
    Write-Host "Creating: $title"
    & "${env:ProgramFiles}\GitHub CLI\gh.exe" project item-create $PROJECT_NUMBER --owner $ORG --title "$title" --body "Auto-generated from the v1.0 roadmap. Edit me for details."
}

Write-Host "Done! Go back to the Project view to convert draft issues to real issues when ready." 