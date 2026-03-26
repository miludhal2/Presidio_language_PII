# Required Azure Resources for PII Detection POC

## Essential Azure Resources

### 1. Azure AI Language Service (for PII Detection)
- **Resource Type**: Cognitive Services - Language
- **Purpose**: Access to PII Detection container
- **Pricing Tier**: Standard S0 (for POC) or Free F0 (limited)
- **Region**: Choose region close to your location
- **Note**: This provides the container image and API key for on-premises deployment

### 2. Azure Container Registry (Optional but Recommended)
- **Resource Type**: Container Registry  
- **Purpose**: Store and manage container images securely
- **Pricing Tier**: Basic (for POC)
- **Note**: For storing custom container configurations

### 3. Azure Key Vault (Recommended for Security)
- **Resource Type**: Key Vault
- **Purpose**: Secure storage of API keys and secrets
- **Pricing Tier**: Standard
- **Note**: Store PII Detection API keys securely

## Optional Azure Resources (Future Enhancement)

### 4. Azure Log Analytics Workspace
- **Resource Type**: Log Analytics Workspace
- **Purpose**: Centralized logging and monitoring
- **Note**: For production logging (POC uses local file logging)

### 5. Azure Application Insights
- **Resource Type**: Application Insights
- **Purpose**: Application performance monitoring
- **Note**: For production monitoring

## Resource Creation Commands

### Using Azure CLI:
```bash
# Create Resource Group
az group create --name rg-pii-detection-poc --location eastus

# Create Language Service for PII Detection
az cognitiveservices account create \
  --name pii-detection-service \
  --resource-group rg-pii-detection-poc \
  --kind TextAnalytics \
  --sku S0 \
  --location eastus

# Create Key Vault (Optional)
az keyvault create \
  --name kv-pii-poc-$(date +%s) \
  --resource-group rg-pii-detection-poc \
  --location eastus

# Get API Key for PII Detection Service
az cognitiveservices account keys list \
  --name pii-detection-service \
  --resource-group rg-pii-detection-poc
```

## Estimated Monthly Costs (POC Usage)
- **Language Service (S0)**: ~$250/month (1M transactions)
- **Language Service (F0)**: Free (5K transactions/month)
- **Key Vault**: ~$3/month
- **Total POC Cost**: $3-253/month depending on usage

## Important Notes
1. **Container Licensing**: The PII Detection container requires a valid Azure Language Service endpoint
2. **API Keys**: Keep API keys secure - use Key Vault in production
3. **Data Residency**: All processing happens on-premises; only API authentication goes to Azure
4. **Billing**: Charged per API call to validate container licensing (not per document processed locally)

## Next Steps
1. Create the Azure resources above
2. Note down the API endpoint and keys
3. Configure the application with these credentials
4. Deploy the containers locally with proper authentication