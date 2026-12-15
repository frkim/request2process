# Request to Process

**Demonstrator technical specification and reference architecture**

Companion: [Functional and Technical Specifications](Request%20to%20Process%20-%20Functional%20and%20Technical%20Specifications.md).

## 1. Purpose and scope

Demonstrate Order to Cash from a simulated incoming request through extraction, business checks, proposal, approval when required, mock ERP execution and a simulated reply. The stock-out extension compares substitution, reallocation between sites and split delivery. All messages, attachments, inventory and transactions are synthetic. No real channel or system of record is connected.

## 2. Design principles

- One web app with process-local memory. No database, persistent volume, or separately deployed workflow engine, broker, gateway, adapter or analytics stack.
- Use agents for extraction, explanation and drafting. Deterministic application code owns validation, policy, approvals and writes.
- Keep the order and stock-out policies, prompts, schemas and fixtures in version control. Other workstreams are future extensions, not demo requirements.

## 3. Logical architecture

```mermaid
flowchart LR
    U["Demo operator or approver"]
    subgraph APP["Single web app"]
        UI["Simulated inbox and outbox<br/>Requests, approvals and status"]
        WF["In-process workflow<br/>Schemas, business rules and approval policy"]
        ERP["Mock ERP<br/>Customers, prices, credit, stock and orders"]
        MEM["In-memory store<br/>Seeded data, request history and mock orders"]
        UI <--> WF
        WF --> ERP
        WF --> MEM
        ERP --> MEM
    end
    ID["Microsoft Entra ID"]
    AI["Microsoft Foundry<br/>Agent Service and Azure OpenAI"]
    U <-->|"Sign in for hosted demo"| ID
    U <--> UI
    WF <-->|"Structured AI steps"| AI
```

| Microsoft cloud dependency | Demo role |
|---|---|
| Azure Container Apps | Hosts the single web app and its in-process worker on one replica. Not needed when the app is run locally. |
| Microsoft Foundry | Agent Service and one Azure OpenAI model deployment for classification, extraction, proposal explanations and reply drafts. Choose a model that supports the demo's attachment formats. |
| Microsoft Entra ID | Hosted user sign-in and the app's managed identity for Foundry access. |

The app loads inbox fixtures or creates a new synthetic message through the demo UI. It assigns a stable message ID and stores the subject, body, mock sender and attachment references. The UI also displays order status, exceptions, approval decisions and simulated replies.

## 4. Request lifecycle

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Processing
    Processing --> Closed : Out-of-scope request recorded
    Processing --> AwaitingRequester : Missing or ambiguous fields
    AwaitingRequester --> Processing : Simulated reply received
    Processing --> ProposalReady : Extracted and checked
    ProposalReady --> AwaitingApproval : Approval policy triggered
    ProposalReady --> Executing : All automatic checks passed
    AwaitingApproval --> Processing : Edit and revalidate
    AwaitingApproval --> Executing : Current proposal approved
    AwaitingApproval --> Closed : Rejected without a write
    Processing --> NeedsAttention : Invalid output or hard rule violation
    Executing --> NeedsAttention : Validation or write failed
    Executing --> Booked : Mock order recorded
    Booked --> Closed : Simulated reply recorded
```

1. **Intake and extraction:** Normalise the inbox item to a request. Classify it and record a reason for declining out-of-scope requests. For supported requests, extract lines with references to source evidence and validate the model's output against the request schema. Missing required information produces a clarification draft in the outbox; a synthetic reply can resume the same request.
2. **Checks and proposal:** Resolve the requester against seeded customers. Read contract prices, credit status and inventory from the mock ERP. Compare eligible stock-out scenarios against lead time, cost and availability. The agent can explain the options; the application verifies items, quantities and totals.
3. **Policy and approval:** Straight-through booking is allowed only for a valid proposal within the configured thresholds. Stock-out changes and other eligible exceptions require approval. Hard blocks do not become executable through approval. The demo UI shows supporting evidence, alternatives and the reason for approval. A proposed edit is revalidated and creates a new proposal version; approval of an older version never authorises the edit.
4. **Execution and reply:** Only the workflow can book a mock order. Recheck the proposal and relevant stock and credit data before writing, and require a new proposal if material data changed. Record the order reference and display the reply in the simulated outbox; nothing is sent externally.

## 5. Agent and integration boundaries

Foundry agents produce schema-validated outputs for extraction, explanation and drafting. The app supplies only the information the step needs, treats inbox text and attachments as untrusted input, and keeps transactional capabilities out of agent tools. Order thresholds, credit blocks and stock rules are evaluated in application code, not inferred from model instructions.

| In-process mock ERP capability | Responsibility |
|---|---|
| `party.resolve`, `price.get`, `credit.get` | Check the synthetic customer, contract price and credit status. |
| `product.find_substitutes`, `inventory.check`, `sourcing.options` | Find eligible substitutes, stock by site and sourcing options. |
| `order.create` with optional transfer | Create the mock sales order and apply approved inventory and transfer changes together. |

## 6. State, retries and evaluation

The app holds inbox messages, request lines, findings, proposal versions, approval decisions, mock ERP records and outbox replies in process-local memory. Fixture attachments are bundled with the app. Record transitions with request ID, timestamp, actor and reason; show a basic request timeline and demo counters in the UI.

- The request record links the original message ID, seeded customer reference, extracted lines, current state, policy version and active proposal. Each proposed line records the item, quantity, price, source site, promised date and evidence used to justify it. Approval records identify the exact proposal version, approver, decision and timestamp.
- Within a demo session, deduplicate intake by simulated message ID, mock booking by request ID and outbox writes by logical reply action. Use one process-local lock for state updates and reset. Under that lock, verify the session, check the action key and apply the validated inventory, order and booking changes together. Do not hold the lock during Foundry calls. Ignore results from work started before a reset. If reply drafting fails after booking, retry only the reply.
- Bound model timeouts and retry transient failures; expose invalid results, blocked requests and exhausted retries in the UI. Do not book a request when required data is missing or validation fails.
- Seed a straight-through order, a stock-out request requiring approval, a rejected or blocked request, and a clarification case. Evaluate extraction against expected fields, verify edited proposals need fresh approval and check duplicates and retries do not create extra orders or replies.

## 7. Deployment and security

Run the app locally for development, or use one Container Apps environment with one app and one replica in a single Azure region. Use a prebuilt image from an existing approved registry rather than provisioning a registry for the demo. In the hosted demo, use authenticated HTTPS ingress restricted to designated Entra users. Enforce approval permissions in the app. Grant the app's managed identity the minimum role needed to invoke the Foundry project; local development can use a developer's authorised identity.

The app seeds its in-memory store on startup and provides an explicit, access-controlled reset that reloads the same fixtures. Local and hosted session changes are lost on process restart; hosted replicas do not share state. This architecture makes no production durability, availability or compliance claims and must not handle real customer data.
