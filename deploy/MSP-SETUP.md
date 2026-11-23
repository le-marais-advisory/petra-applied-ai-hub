# MSP setup: Applied AI Hub infrastructure

Commands that set up what `MSP-REQUEST.md` describes. **Petra deploys the app afterwards.** Nothing here needs Petra's code.

Shared resources (registry, Key Vault, Log Analytics, Container Apps environment) are assumed to **exist already**. Put their names in the variables below. If any are missing, the commands to create them are in section 7.

## 1. Variables

```bash
SUB="<subscription-id>"
RG="<resource-group>"
LOC="eastus2"
ACR="<existing-registry-name>"             # name only, no .azurecr.io
KV="<existing-key-vault-name>"             # RBAC permission model
ENV_ID="<existing-container-apps-environment-resource-id>"
ID="id-petra-ai-hub"
APP="ca-petra-ai-hub"
DEPLOYERS=("<petra-deployer-object-id>")   # Entra object IDs of the Petra people deploying

az login && az account set --subscription "$SUB"
az extension add --name containerapp --upgrade
```

## 2. Managed identity

```bash
az identity create -g "$RG" -n "$ID" -l "$LOC" --tags app=petra-ai-hub
ID_RES=$(az identity show -g "$RG" -n "$ID" --query id -o tsv)
ID_PRINCIPAL=$(az identity show -g "$RG" -n "$ID" --query principalId -o tsv)
ACR_ID=$(az acr show -n "$ACR" --query id -o tsv)

az role assignment create --assignee-object-id "$ID_PRINCIPAL" --assignee-principal-type ServicePrincipal \
  --role AcrPull --scope "$ACR_ID"
```

## 3. Key Vault secret (placeholder)

This creates the secret with a placeholder value, and grants access to **this one secret only**. Petra replaces the value with the real Claude key.

```bash
az keyvault secret set --vault-name "$KV" -n anthropic-api-key --value "placeholder-petra-will-replace" \
  --tags app=petra-ai-hub
SECRET_SCOPE="$(az keyvault show -n "$KV" --query id -o tsv)/secrets/anthropic-api-key"
KV_SECRET_URI="https://$KV.vault.azure.net/secrets/anthropic-api-key"

az role assignment create --assignee-object-id "$ID_PRINCIPAL" --assignee-principal-type ServicePrincipal \
  --role "Key Vault Secrets User" --scope "$SECRET_SCOPE"
```

## 4. Container App (placeholder image)

```bash
az containerapp create -g "$RG" -n "$APP" --environment "$ENV_ID" \
  --image mcr.microsoft.com/k8se/quickstart:latest --target-port 80 --ingress external \
  --user-assigned "$ID_RES" \
  --registry-server "$ACR.azurecr.io" --registry-identity "$ID_RES" \
  --secrets "anthropic-api-key=keyvaultref:$KV_SECRET_URI,identityref:$ID_RES" \
  --env-vars ANTHROPIC_API_KEY=secretref:anthropic-api-key \
  --cpu 0.5 --memory 1.0Gi --min-replicas 1 --max-replicas 2 \
  --tags app=petra-ai-hub

FQDN=$(az containerapp show -g "$RG" -n "$APP" --query properties.configuration.ingress.fqdn -o tsv)
echo "https://$FQDN"
```

## 5. Entra sign-in

```bash
TENANT=$(az account show --query tenantId -o tsv)
APP_ID=$(az ad app create --display-name "Petra Applied AI Hub" \
  --sign-in-audience AzureADMyOrg \
  --web-redirect-uris "https://$FQDN/.auth/login/aad/callback" \
  --enable-id-token-issuance true --query appId -o tsv)
az ad sp create --id "$APP_ID"
```

Create a client secret in the portal: App registrations → Petra Applied AI Hub → Certificates & secrets. Then:

```bash
az containerapp secret set -g "$RG" -n "$APP" --secrets "microsoft-provider-authentication-secret=<client-secret>"

az containerapp auth microsoft update -g "$RG" -n "$APP" \
  --client-id "$APP_ID" --client-secret-name microsoft-provider-authentication-secret \
  --issuer "https://login.microsoftonline.com/$TENANT/v2.0" --yes

az containerapp auth update -g "$RG" -n "$APP" \
  --unauthenticated-client-action RedirectToLoginPage --redirect-provider azureactivedirectory \
  --require-https true --enabled true
```

**To limit access to a group** (if Petra asks): Enterprise applications → Petra Applied AI Hub → Properties → Assignment required = Yes, then assign the group.

## 6. Petra deployer permissions

```bash
APP_RES=$(az containerapp show -g "$RG" -n "$APP" --query id -o tsv)
for U in "${DEPLOYERS[@]}"; do
  az role assignment create --assignee "$U" --role AcrPush --scope "$ACR_ID"
  az role assignment create --assignee "$U" --role Contributor --scope "$APP_RES"
  az role assignment create --assignee "$U" --role "Key Vault Secrets Officer" --scope "$SECRET_SCOPE"
  az role assignment create --assignee "$U" --role Reader --scope "$(az group show -n "$RG" --query id -o tsv)"
done
```

**Check:** open `https://$FQDN` in a private window. It should redirect to Microsoft sign-in, then show the placeholder page. Send Petra the values listed in `MSP-REQUEST.md` under "What we need back".

## 7. Only if a shared resource doesn't exist yet

```bash
az acr create -g "$RG" -n "$ACR" --sku Basic --admin-enabled false
az keyvault create -g "$RG" -n "$KV" -l "$LOC" --enable-rbac-authorization true
az monitor log-analytics workspace create -g "$RG" -n log-petra-ai-hub -l "$LOC"
LAW_ID=$(az monitor log-analytics workspace show -g "$RG" -n log-petra-ai-hub --query customerId -o tsv)
LAW_KEY=$(az monitor log-analytics workspace get-shared-keys -g "$RG" -n log-petra-ai-hub --query primarySharedKey -o tsv)
az containerapp env create -g "$RG" -n cae-petra-ai-hub -l "$LOC" --logs-workspace-id "$LAW_ID" --logs-workspace-key "$LAW_KEY"
ENV_ID=$(az containerapp env show -g "$RG" -n cae-petra-ai-hub --query id -o tsv)
```
