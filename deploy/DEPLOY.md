# Deploying the Applied AI Hub

Do this after the MSP has finished `MSP-SETUP.md` and sent back the resource names. Run every command from the repo root, in one terminal session.

These are manual steps for the first deploys. Once `SECURITY.md` approvals are in place for a GitHub Actions workflow and an environment, the same steps move into CI with OIDC sign-in to Azure.

## One-time setup on your Mac

```bash
brew install azure-cli
az extension add --name containerapp --upgrade
```

Docker Desktop must be running.

## 1. Fill in the values from the MSP

```bash
SUB="<subscription-id>"
RG="<resource-group>"
ACR="<registry-name>"        # name only, no .azurecr.io
APP="ca-petra-ai-hub"
TAG="$(date +%Y%m%d-%H%M)"

az login && az account set --subscription "$SUB"
TENANT=$(az account show --query tenantId -o tsv)
```

## 2. Put the real Claude key in Key Vault (first time, and whenever you rotate it)

In the Azure portal: Key Vaults → *the vault the MSP named* → Secrets → `anthropic-api-key` → **New Version** → paste the key → Create.

Use the portal so the key never lands in your shell history.

## 3. Build and push the image

Azure runs linux/amd64, so build for that platform even on an Apple Silicon Mac.

```bash
az acr login -n "$ACR"
docker build --platform linux/amd64 -t "$ACR.azurecr.io/petra-ai-hub:$TAG" .
docker push "$ACR.azurecr.io/petra-ai-hub:$TAG"
```

## 4. Point the app at the image

The first deploy switches the app from the placeholder (port 80) to the hub (port 8000):

```bash
az containerapp ingress update -g "$RG" -n "$APP" --target-port 8000
az containerapp update -g "$RG" -n "$APP" \
  --image "$ACR.azurecr.io/petra-ai-hub:$TAG" \
  --set-env-vars HUB_MODEL=claude-opus-5-5 HUB_EFFORT=low HUB_MAX_PER_HOUR=30 ALLOWED_TENANT_ID="$TENANT"
```

Later deploys only need step 3 and the `az containerapp update ... --image` line.

### Health probes (first deploy)

Container Apps ignores the Dockerfile's `HEALTHCHECK`. In the portal: the Container App → Containers → Edit and deploy → the container → **Health probes**. Set liveness and readiness to HTTP GET `/healthz` on port 8000. This creates a new revision.

## 5. Check it

| Check | Expected |
|---|---|
| Open the app URL in a private window | Redirects to Microsoft sign-in |
| Sign in | The Applied AI Hub. The status line reads "Built-in content (not connected to live data)". That's expected until the hub's data routes exist |
| `/api/me` | Your email, the tenant ID and `"claims_received": true`. If it's `false`, the tenant check isn't running; tell LMA |
| Ask a question in the hub's Ask box | An answer within about 30 seconds |
| `az containerapp logs show -g "$RG" -n "$APP" --tail 20` | Shows `ask user=<you> model=... in=... out=...`. Question text is never logged |

If Ask says "couldn't reach Claude", the logs show which problem it is:
- `Claude API error 401`: the key is wrong or still the placeholder. Redo step 2, then restart (step 6).
- `Claude API connection error`: outbound access to `api.anthropic.com` is blocked. Ask the MSP to allow it.

## 6. Rotating the key or rolling back

**After changing the key** in Key Vault, restart so the app reads the new value:

```bash
REV=$(az containerapp show -g "$RG" -n "$APP" --query properties.latestRevisionName -o tsv)
az containerapp revision restart -g "$RG" -n "$APP" --revision "$REV"
```

**To roll back to an earlier version:**

```bash
az containerapp revision list -g "$RG" -n "$APP" -o table
az containerapp update -g "$RG" -n "$APP" --image "$ACR.azurecr.io/petra-ai-hub:<earlier-tag>"
```

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | (set by the MSP) | Reference to the Key Vault secret |
| `HUB_MODEL` | `claude-opus-5-5` | The Claude model Ask uses |
| `HUB_EFFORT` | `low` | Reasoning effort; low keeps answers fast and cheap |
| `HUB_MAX_PER_HOUR` | `30` | Questions per person per hour, counted per replica |
| `ALLOWED_TENANT_ID` | blank | When set, refuses a signed-in user whose claims name another tenant |

## Known limits

- The hub shows its built-in content, and Pulse and training saves don't persist, until the hub's data routes and a database are added.
- The hourly question limit is kept in memory and resets on restart. Set a spend limit on the Claude Console workspace as the real cap.

## Running it locally

Without Docker:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
ANTHROPIC_API_KEY=... .venv/bin/uvicorn app.main:app --reload --port 8080
```

With Docker:

```bash
docker build -t petra-ai-hub:local .
docker run --rm -p 8080:8000 -e ANTHROPIC_API_KEY="$ANTHROPIC_API_KEY" petra-ai-hub:local
```

Open http://localhost:8080. There's no sign-in locally, so to test Ask, send the header the sign-in layer would add:

```bash
curl -s -X POST localhost:8080/api/ask -H 'x-ms-client-principal-name: you@petrafundsgroup.com' \
  -H 'Content-Type: application/json' -d '{"prompt":"How do I request Claude access?"}'
```

The Ask box on the page itself won't answer locally, because the browser doesn't send that header.
