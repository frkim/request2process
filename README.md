# Request to Process

Request to Process is an Order to Cash demonstrator. A request arrives in a simulated inbox with synthetic attachments. The app extracts the order, checks it against a mock ERP, proposes a resolution, and asks for approval when required. It then books the mock order and records a simulated reply. The stock-out scenario compares substitutions, reallocation between sites and split delivery.

The proposed hosted design uses **Azure Container Apps**, **Microsoft Foundry** (Agent Service and Azure OpenAI), and **Microsoft Entra ID**. One web app handles the workflow, approvals and mock ERP using resettable, in-memory state. No database or real messaging channel or ERP is connected. Restarting the app discards the session and reloads the synthetic fixtures.

This repository currently contains the [functional specification](docs/Request%20to%20Process%20-%20Functional%20and%20Technical%20Specifications.md) and [technical architecture](docs/Request%20to%20Process%20-%20Technical%20Specification%20and%20Reference%20Architecture.md), not a runnable application.
