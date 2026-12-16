@description('Azure region.')
param location string

@description('Foundry (AIServices) account name; also used as the custom subdomain.')
param accountName string

@description('Foundry project name.')
param projectName string = 'proj-request2process'

@description('Foundry project display name.')
param projectDisplayName string = 'Request2Process'

@description('Principal id of the workload user-assigned identity.')
param workloadPrincipalId string

@description('Optional object id of a user who should be able to call the models locally (az login).')
param principalIdUser string = ''

param tags object = {}

// Built-in role ids looked up with `az role definition list --name ...`.
var roleIds = {
  cognitiveServicesOpenAIUser: '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
  cognitiveServicesUser: 'a97b65f3-24c7-4388-baec-2e87135dc908'
  azureAIUser: '53ca6127-db72-4b80-b1b0-d745d6d5456d' // "Azure AI User", now displayed as "Foundry User"
}
var roleList = items(roleIds)

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: accountName
  location: location
  tags: tags
  kind: 'AIServices'
  sku: {
    name: 'S0'
  }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    customSubDomainName: accountName
    allowProjectManagement: true
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
    networkAcls: {
      defaultAction: 'Allow'
    }
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: account
  name: projectName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    displayName: projectDisplayName
    description: 'Request2Process demonstrator'
  }
}

resource gpt4oMini 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: account
  name: 'gpt-4o-mini'
  sku: {
    name: 'DataZoneStandard'
    capacity: 100
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: 'gpt-4o-mini'
      version: '2024-07-18'
    }
    versionUpgradeOption: 'NoAutoUpgrade'
  }
  dependsOn: [
    project
  ]
}

resource gpt5Mini 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: account
  name: 'gpt-5-mini'
  sku: {
    name: 'DataZoneStandard'
    capacity: 50
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: 'gpt-5-mini'
      version: '2025-08-07'
    }
    versionUpgradeOption: 'NoAutoUpgrade'
  }
  dependsOn: [
    gpt4oMini
  ]
}

resource workloadRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in roleList: {
    name: guid(account.id, workloadPrincipalId, role.value)
    scope: account
    properties: {
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role.value)
      principalId: workloadPrincipalId
      principalType: 'ServicePrincipal'
    }
  }
]

resource userRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in roleList: if (!empty(principalIdUser)) {
    name: guid(account.id, principalIdUser, role.value)
    scope: account
    properties: {
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role.value)
      principalId: principalIdUser
      principalType: 'User'
    }
  }
]

output accountName string = account.name
output projectName string = project.name
output openAiEndpoint string = 'https://${account.name}.openai.azure.com/'
output cognitiveServicesEndpoint string = 'https://${account.name}.cognitiveservices.azure.com/'
output projectEndpoint string = 'https://${account.name}.services.ai.azure.com/api/projects/${project.name}'
output deployments array = [
  gpt4oMini.name
  gpt5Mini.name
]
