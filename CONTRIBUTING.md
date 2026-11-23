# Contributing

## How work gets in

Everything goes through a branch and a pull request. Direct pushes to `main` are blocked.

1. Branch from `main`.
2. Make the change.
3. Check that no secrets, credentials, client data, or investor data are included.
4. Open a PR into `main` and fill out the template.
5. Get approval from CODEOWNERS.
6. Resolve every review conversation.
7. Merge with a merge commit or squash. Rebase merging is off.

The head branch is deleted automatically after merge.

## Branch names

Use a prefix and a clear name.

| Prefix | Use for |
|---|---|
| `feature/` | New functionality |
| `fix/` | Bug fixes |
| `docs/` | Documentation only |
| `chore/` | Config, dependencies, cleanup |
| `ci/` | Workflow and automation changes |
| `migration/` | Imports from outside the enterprise |

Examples: `feature/add-investor-activity-model`, `fix/correct-fee-rounding`, `docs/add-runbook`.

Don't use vague names like `updates`, `changes`, `test`, or `misc`.

## Reviews

CODEOWNERS sets who must approve. One approval is required. Security-sensitive paths also pull in Security-Reviewers or Platform-Admins automatically.

## Before you add automation

Workflows, secrets, environments, webhooks, and GitHub Apps all need approval first. See `SECURITY.md`.

## Owning team

AI owns this repo. Questions about scope or direction go to them.
