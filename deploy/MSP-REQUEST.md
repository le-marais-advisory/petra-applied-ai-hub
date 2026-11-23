# Request to the MSP: Azure setup for the Applied AI Hub

**From:** Petra Funds Group, Applied AI
**Contact:** Aaron Schneider, aschneider@petrafundsgroup.com
**Commands for your engineer:** `MSP-SETUP.md` (attached)

## What we're asking for

Please set up the Azure resources for one internal web app and give Petra permission to deploy to it. **Petra will build and deploy the app ourselves.** You don't need our code.

The app is a single container. It serves an internal staff page and a small API that calls Anthropic's Claude API, using a key held in Key Vault. Only people signed in to Petra's Microsoft Entra tenant may reach it. It stores no client data and has no database.

## Resources

We already run other Petra apps in Azure. **Reuse the shared ones where they exist.**

| Resource | Reuse or new | Setting |
|---|---|---|
| Resource group | Either | If you reuse one, tag these resources `app=petra-ai-hub` |
| Container Registry | Reuse | Petra pushes images to repository `petra-ai-hub` |
| Key Vault (RBAC model) | Reuse | Create secret `anthropic-api-key` with a placeholder value. Petra replaces it |
| Log Analytics workspace | Reuse | |
| Container Apps environment | Reuse | Consumption plan |
| User-assigned managed identity | **New** | Not shared with other apps |
| Container App `ca-petra-ai-hub` | **New** | Starts on a placeholder image. Settings below |
| Entra app registration "Petra Applied AI Hub" | **New** | Single tenant. Used by the Container App's built-in sign-in |

## Container App settings

- **Identity:** the new managed identity, also used to pull from the registry. No registry password.
- **Image:** `mcr.microsoft.com/k8se/quickstart:latest` on target port 80. Petra replaces it with our image on port 8000.
- **Secret:** `anthropic-api-key` as a Key Vault reference through the managed identity.
- **Environment variable:** `ANTHROPIC_API_KEY` = `secretref:anthropic-api-key`
- **Ingress:** external, HTTPS only.
- **Size:** 0.5 vCPU / 1 GiB, minimum 1 replica, maximum 2.
- **Authentication:** built-in, Microsoft (Entra) provider, require authentication, redirect to the login page.
- **Outbound:** must reach `https://api.anthropic.com` on port 443.

## Permissions (least privilege)

| Who | Role | Scope |
|---|---|---|
| New managed identity | AcrPull | The registry |
| New managed identity | Key Vault Secrets User | **The `anthropic-api-key` secret only**, not the whole vault |
| Petra deployers (we'll name them) | AcrPush | The registry |
| Petra deployers | Contributor | **The Container App only** |
| Petra deployers | Key Vault Secrets Officer | **The `anthropic-api-key` secret only** |
| Petra deployers | Reader | The resource group |

## What we need back

- Subscription ID
- Resource group name
- Registry login server, e.g. `acrpetra.azurecr.io`
- Key Vault name
- Container App name and URL
- Confirmation that opening the URL in a private window redirects to Microsoft sign-in and, after signing in, shows the placeholder page

## Estimated cost

About **$40–50 a month** if you reuse the registry and environment, mostly the always-on replica. Claude usage is billed to Petra separately.

## Questions for you

1. What naming and tagging standards should we follow?
2. Should this be reachable only on the corporate network or VPN instead of public ingress behind sign-in?
3. Does any outbound firewall need a rule for `api.anthropic.com`?
