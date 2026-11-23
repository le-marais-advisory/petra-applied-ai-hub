# petra-applied-ai-hub

Internal Petra website for all things AI.

**Owning team:** AI

The Applied AI Hub is where Petra staff find AI workflows and tools, learn, track pilot results, send requests and get help. It started as a Claude artifact. This repo is its home as it moves to a firm-hosted app.

## Getting started

The hub is one self-contained page: HTML, CSS and JavaScript in `site/index.html`. There's no build step and no dependencies apart from Google Fonts, and it falls back to system fonts if those are blocked.

It's served by a small FastAPI app in `app/`, which also answers the page's Ask box. The two ship as one container image for Azure Container Apps.

To run it locally:

```
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
ANTHROPIC_API_KEY=... .venv/bin/uvicorn app.main:app --reload --port 8080
```

Then go to http://localhost:8080. You can also just open `site/index.html` in a browser. Either way, the footer shows **Built-in content (not connected to live data)**. That's expected.

## How the page finds its data

At start-up the page picks a host, in this order:

1. `window.PETRA_HOST`, if a hosting page defines one. This is the hook for the firm-hosted app. It provides `list(name)`, `init()`, `saveMine(name, data)` and, optionally, `ask(prompt, onText)`.
2. SharePoint lists, when the page runs on a SharePoint site. Set `CONFIG.spSite` near the top of the script, or leave it blank and the page works it out.
3. The Claude artifact runtime, when the page runs as a claude.ai artifact.
4. Built-in content, when none of the above is available.

Two settings sit at the top of the script in `const CONFIG = {...}`:

- `spSite`: the SharePoint site URL. Blank by default.
- `askEndpoint`: the URL of the Ask route below. Blank by default, in which case the Ask box opens the question in the Claude app.

The page loads `config.js` from its own folder before its script runs. The app serves it and sets `askEndpoint` to `/api/ask` there, so the page file never needs editing per environment. Anywhere else, `config.js` is missing and the defaults apply.

## The app

| Route | What it does |
|---|---|
| `GET /` | The hub page |
| `GET /config.js` | Page settings (`window.PETRA_CONFIG`) |
| `POST /api/ask` | `{"prompt": "..."}` → `{"text": "..."}`, answered through the Claude API |
| `GET /api/me` | Who the app thinks you are; for checking sign-in after a deploy |
| `GET /healthz` | Health probe |
| `GET /api/docs` | API docs |

- The API key never goes in the page or the repo. The app reads `ANTHROPIC_API_KEY`, which in Azure is a Container Apps secret backed by Key Vault.
- Container Apps built-in authentication (Entra ID) sits in front of every route. The app refuses any request without a signed-in user, rather than run open if sign-in is misconfigured.
- Ask limits each person to 30 questions an hour by default and logs who asked and token counts, never the question or the answer.

Settings: `HUB_MODEL` (default `claude-opus-5-5`), `HUB_EFFORT` (default `low`), `HUB_MAX_PER_HOUR` (default `30`), `ALLOWED_TENANT_ID` (optional).

It isn't deployed anywhere yet. `deploy/MSP-REQUEST.md` and `deploy/MSP-SETUP.md` are what the MSP sets up; `deploy/DEPLOY.md` is how the app is deployed onto it. Deploying needs the approvals listed in `SECURITY.md`.

## Structure

| Path | What it is |
|---|---|
| `site/index.html` | The whole hub page |
| `app/` | FastAPI app: serves the page, Ask, sign-in checks |
| `tests/` | Tests; Claude is never called |
| `Dockerfile` | The container image |
| `deploy/` | Azure setup (MSP) and deploy steps |
| `requirements.in` / `requirements.txt` | Direct dependencies / pinned full set |

## Data rules

No client or investor data goes in this repo. Workflow demos use the Summit Ridge mock fund and other made-up funds.

## Governance

This repo follows the PetraFundsGroup Repository Standard. See `SECURITY.md` for access and exceptions and `CONTRIBUTING.md` for how to contribute.
