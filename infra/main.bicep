targetScope = 'resourceGroup'

@description('Azure region for every resource.')
param location string = resourceGroup().location

@description('Region of the Container Apps environment and apps; defaults to location. Override when ACA capacity is constrained.')
param acaLocation string = location

@description('Short environment label used in tags.')
param environmentLabel string = 'demo'

@description('Object id of the deploying user; receives model access on Foundry for local testing. Leave empty to skip.')
param principalIdUser string = ''

@description('false = platform only (no container apps); true = also deploy the four container apps.')
param deployApps bool = false

@description('Full image reference for r2p-web, for example <acr>.azurecr.io/web:<tag>.')
param webImage string = ''

@description('Full image reference for r2p-api.')
param apiImage string = ''

@description('Full image reference for r2p-estate.')
param estateImage string = ''

@description('Full image reference for r2p-partners.')
param partnersImage string = ''

@description('Model deployment names exposed to the API.')
param modelSmall string = 'gpt-5-mini'
param modelStandard string = 'gpt-5-mini'
param modelReasoning string = 'gpt-5-mini'

@description('Prefix of the Foundry hosted agents (<prefix>-intake, -extraction, -orchestrator, -assistant, -communication); empty keeps model calls in process.')
param foundryAgentPrefix string = ''

var suffix = take(uniqueString(resourceGroup().id), 8)
var tags = {
  project: 'request2process'
  env: environmentLabel
}
var names = {
  logAnalytics: 'log-r2p-${suffix}'
  appInsights: 'appi-r2p-${suffix}'
  registry: 'crr2p${suffix}'
  identity: 'id-r2p-${suffix}'
  foundry: 'aif-r2p-${suffix}'
  environment: 'cae-r2p-${suffix}'
}

module monitoring 'modules/monitoring.bicep' = {
  name: 'monitoring'
  params: {
    location: location
    logAnalyticsName: names.logAnalytics
    appInsightsName: names.appInsights
    tags: tags
  }
}

module registry 'modules/registry.bicep' = {
  name: 'registry'
  params: {
    location: location
    registryName: names.registry
    identityName: names.identity
    tags: tags
  }
}

module foundry 'modules/foundry.bicep' = {
  name: 'foundry'
  params: {
    location: location
    accountName: names.foundry
    workloadPrincipalId: registry.outputs.identityPrincipalId
    principalIdUser: principalIdUser
    tags: tags
  }
}

module environment 'modules/aca-environment.bicep' = {
  name: 'aca-environment'
  params: {
    location: acaLocation
    environmentName: names.environment
    logAnalyticsName: monitoring.outputs.logAnalyticsName
    tags: tags
  }
}

module estateApp 'modules/container-app.bicep' = if (deployApps) {
  name: 'app-r2p-estate'
  params: {
    location: acaLocation
    environmentId: environment.outputs.environmentId
    registryServer: registry.outputs.loginServer
    identityId: registry.outputs.identityId
    appInsightsName: monitoring.outputs.appInsightsName
    tags: tags
    name: 'r2p-estate'
    image: estateImage
    targetPort: 8001
    external: false
    probePath: '/health'
    env: []
  }
}

module partnersApp 'modules/container-app.bicep' = if (deployApps) {
  name: 'app-r2p-partners'
  params: {
    location: acaLocation
    environmentId: environment.outputs.environmentId
    registryServer: registry.outputs.loginServer
    identityId: registry.outputs.identityId
    appInsightsName: monitoring.outputs.appInsightsName
    tags: tags
    name: 'r2p-partners'
    image: partnersImage
    targetPort: 8002
    external: false
    probePath: '/health'
    env: []
  }
}

module apiApp 'modules/container-app.bicep' = if (deployApps) {
  name: 'app-r2p-api'
  params: {
    location: acaLocation
    environmentId: environment.outputs.environmentId
    registryServer: registry.outputs.loginServer
    identityId: registry.outputs.identityId
    appInsightsName: monitoring.outputs.appInsightsName
    tags: tags
    name: 'r2p-api'
    image: apiImage
    targetPort: 8000
    external: false
    probePath: '/health'
    cpu: '1.0'
    memory: '2Gi'
    env: [
      { name: 'ESTATE_URL', value: 'http://r2p-estate' }
      { name: 'PARTNERS_URL', value: 'http://r2p-partners' }
      { name: 'FOUNDRY_OPENAI_ENDPOINT', value: foundry.outputs.openAiEndpoint }
      { name: 'FOUNDRY_ENDPOINT', value: foundry.outputs.cognitiveServicesEndpoint }
      { name: 'FOUNDRY_PROJECT_ENDPOINT', value: foundry.outputs.projectEndpoint }
      { name: 'FOUNDRY_INTAKE_AGENT', value: empty(foundryAgentPrefix) ? '' : '${foundryAgentPrefix}-intake' }
      { name: 'FOUNDRY_EXTRACTION_AGENT', value: empty(foundryAgentPrefix) ? '' : '${foundryAgentPrefix}-extraction' }
      { name: 'FOUNDRY_ORCHESTRATOR_AGENT', value: empty(foundryAgentPrefix) ? '' : '${foundryAgentPrefix}-orchestrator' }
      { name: 'FOUNDRY_ASSISTANT_AGENT', value: empty(foundryAgentPrefix) ? '' : '${foundryAgentPrefix}-assistant' }
      { name: 'FOUNDRY_COMMUNICATION_AGENT', value: empty(foundryAgentPrefix) ? '' : '${foundryAgentPrefix}-communication' }
      { name: 'MODEL_SMALL', value: modelSmall }
      { name: 'MODEL_STANDARD', value: modelStandard }
      { name: 'MODEL_REASONING', value: modelReasoning }
      { name: 'AZURE_CLIENT_ID', value: registry.outputs.identityClientId }
    ]
  }
  dependsOn: [
    estateApp
    partnersApp
  ]
}

module webApp 'modules/container-app.bicep' = if (deployApps) {
  name: 'app-r2p-web'
  params: {
    location: acaLocation
    environmentId: environment.outputs.environmentId
    registryServer: registry.outputs.loginServer
    identityId: registry.outputs.identityId
    appInsightsName: monitoring.outputs.appInsightsName
    tags: tags
    name: 'r2p-web'
    image: webImage
    targetPort: 80
    external: true
    probePath: '/'
    env: [
      { name: 'API_UPSTREAM', value: 'http://r2p-api' }
    ]
  }
  dependsOn: [
    apiApp
  ]
}

output resourceGroupName string = resourceGroup().name
output location string = location
output acaLocation string = acaLocation
output logAnalyticsName string = monitoring.outputs.logAnalyticsName
output appInsightsName string = monitoring.outputs.appInsightsName
output acrName string = registry.outputs.registryName
output acrLoginServer string = registry.outputs.loginServer
output identityName string = registry.outputs.identityName
output identityClientId string = registry.outputs.identityClientId
output foundryAccountName string = foundry.outputs.accountName
output foundryProjectName string = foundry.outputs.projectName
output foundryOpenAiEndpoint string = foundry.outputs.openAiEndpoint
output foundryEndpoint string = foundry.outputs.cognitiveServicesEndpoint
output foundryProjectEndpoint string = foundry.outputs.projectEndpoint
output modelDeployments array = foundry.outputs.deployments
output acaEnvironmentName string = environment.outputs.environmentName
output acaEnvironmentDefaultDomain string = environment.outputs.defaultDomain
output webFqdn string = deployApps ? webApp!.outputs.fqdn : ''
output webUrl string = deployApps ? 'https://${webApp!.outputs.fqdn}' : ''
