@description('Azure region.')
param location string

@description('Container app name (also its DNS name inside the environment).')
param name string

@description('Managed environment resource id.')
param environmentId string

@description('Full image reference, for example <acr>.azurecr.io/api:20261216.')
param image string

@description('ACR login server.')
param registryServer string

@description('User-assigned identity resource id (used for ACR pull and Entra calls).')
param identityId string

@description('Existing Application Insights component name (same resource group).')
param appInsightsName string

@description('Container port.')
param targetPort int

@description('true = public ingress, false = internal to the environment.')
param external bool = false

@description('HTTP path used by liveness and readiness probes.')
param probePath string = '/health'

param cpu string = '0.5'
param memory string = '1Gi'

@description('Plain environment variables: [{ name, value }].')
param env array = []

param tags object = {}

resource appInsights 'Microsoft.Insights/components@2020-02-02' existing = {
  name: appInsightsName
}

var secretName = 'appinsights-connection-string'

resource app 'Microsoft.App/containerApps@2025-01-01' = {
  name: name
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${identityId}': {}
    }
  }
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: external
        targetPort: targetPort
        transport: 'auto'
        // Internal apps are called over plain HTTP inside the environment (http://r2p-api, ...).
        allowInsecure: !external
        traffic: [
          {
            latestRevision: true
            weight: 100
          }
        ]
      }
      registries: [
        {
          server: registryServer
          identity: identityId
        }
      ]
      secrets: [
        {
          name: secretName
          value: appInsights.properties.ConnectionString
        }
      ]
    }
    template: {
      containers: [
        {
          name: name
          image: image
          resources: {
            cpu: json(cpu)
            memory: memory
          }
          env: concat(env, [
            {
              name: 'APPLICATIONINSIGHTS_CONNECTION_STRING'
              secretRef: secretName
            }
          ])
          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: probePath
                port: targetPort
              }
              initialDelaySeconds: 10
              periodSeconds: 15
              failureThreshold: 5
            }
            {
              type: 'Readiness'
              httpGet: {
                path: probePath
                port: targetPort
              }
              initialDelaySeconds: 5
              periodSeconds: 10
              failureThreshold: 6
            }
          ]
        }
      ]
      // State is held in memory: exactly one replica.
      scale: {
        minReplicas: 1
        maxReplicas: 1
      }
    }
  }
}

output name string = app.name
output fqdn string = app.properties.configuration.ingress.fqdn
