# Security Policy

## Repository classification

**Repository:** petra-applied-ai-hub
**Owning team:** AI
**Classification:** Internal: tooling, demos, or docs with no client or investor data paths

Internal Petra website for all things AI.

This repo follows the PetraFundsGroup Repository Standard in `docs-github-governance`. Anything here that differs from the standard is listed under Exceptions.

## Prohibited content

Don't commit, upload, paste, or store any of the following here:

- Client data or investor data
- Production credentials, passwords, API keys, or OAuth credentials
- Private keys, certificates, or key files
- Access tokens, refresh tokens, or webhook secrets
- Service account or vendor credentials
- Unmasked connection strings
- `.env` files or local config holding sensitive values
- Exports containing sensitive business data
- Secrets in screenshots, logs, comments, issues, or PR descriptions

This covers files, docs, issues, pull requests, comments, commit messages, and Git history.

## Secret handling

Secrets never go in the repo. If a workflow needs one, it goes in an environment secret after Platform-Admins and Security-Reviewers approve it. Prefer OIDC federation over stored credentials.

`.gitignore` isn't a control. A file that was committed once still lives in Git history.

## Access

Access comes from teams only. No individual gets direct access.

| Team | Role |
|---|---|
| Platform-Admins | Admin |
| Security-Reviewers | Maintain |
| Release-Approvers | Read |
| AI | Write |
| Contractors-Le-Marais | Write |

The parent `Contractors` team never gets access. Contractors work through a repo-scoped child team.

## Branch protection

The default branch is protected by the repo ruleset `protect-main` (the org ruleset `protect-default-branch` doesn't exist yet): pull request required, one approval, CODEOWNERS review, conversation resolution, no force pushes, no deletion, no bypass.

## Approval required before adding

- GitHub Actions workflows
- Repository or environment secrets
- Environments or deployment targets
- Webhooks
- GitHub Apps
- Contractor or vendor access
- Production use of this repo

## Webhooks and integrations

| Destination | Purpose | Approved by |
|---|---|---|
| None | | |

## Exceptions

| Standard section | Exception | Reason | Approved by | Date |
|---|---|---|---|---|
| None | | | | |

## Reporting a security issue

Don't open a broad issue with sensitive details. Notify Platform-Admins and Security-Reviewers directly.

Report things like committed secrets, exposed credentials, unexpected access, unauthorized workflows, webhooks, or apps, and client or investor data in the repo.

## If a secret is committed

1. Stop using the credential.
2. Tell Platform-Admins and Security-Reviewers.
3. Rotate it.
4. Find where it was committed and whether it's in history.
5. Remediate per the approved plan. Deleting the file from the latest commit isn't enough.
6. Write down what happened and what was done.
