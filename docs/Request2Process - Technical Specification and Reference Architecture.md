# Request2Process

**Technical specification and reference architecture**

*A configurable, multi-sector agentic platform to receive, understand and process business requests end to end, with the system of record as the source of truth and humans in control.*

| **Item** | **Value** |
|----|----|
| Document | Technical specification and reference architecture |
| Companion document | [Request2Process: functional specification](Request2Process%20-%20Functional%20Specification.md) |
| Version | 0.1 (draft for v-team review) |
| Date | 15 December 2026 |
| Author | François-Xavier Kim, Sr Solution Engineer Cloud & AI |
| Sponsor | v-Team Repeatable Success (Gilles du Crest) |
| Status | Draft, to be reviewed with the v-team on 16 December 2026 |

> **How to read the diagrams.** All diagrams are written in Mermaid. They render natively in GitHub, Azure DevOps wikis, VS Code (Markdown preview with the Mermaid extension) and most Markdown tools, and they can be edited as text when the architecture is tailored for a customer.

## Contents

- [1. Purpose and scope](#1-purpose-and-scope)
- [2. Design principles](#2-design-principles)
- [3. Adaptability model](#3-adaptability-model)
- [4. System context](#4-system-context)
- [5. Logical architecture](#5-logical-architecture)
- [6. Agent architecture](#6-agent-architecture)
- [7. Request lifecycle](#7-request-lifecycle)
- [8. Runtime flows](#8-runtime-flows)
- [9. Integration architecture](#9-integration-architecture)
- [10. Data architecture](#10-data-architecture)
- [11. Configuration model: domain packs and policies](#11-configuration-model-domain-packs-and-policies)
- [12. Security architecture](#12-security-architecture)
- [13. Deployment architecture](#13-deployment-architecture)
- [14. Non-functional design](#14-non-functional-design)
- [15. Observability, evaluation and quality](#15-observability-evaluation-and-quality)
- [16. Engineering lifecycle and repository](#16-engineering-lifecycle-and-repository)
- [17. Playbook: adapting the IP to a new context](#17-playbook-adapting-the-ip-to-a-new-context)
- [18. Architecture decisions and open points](#18-architecture-decisions-and-open-points)
- [Appendix A: glossary](#appendix-a-glossary)
- [Appendix B: diagram index](#appendix-b-diagram-index)

## 1. Purpose and scope

This document describes how Request2Process is built. It translates the functional specification into a reference architecture, component contracts, data structures, configuration formats and deployment patterns that a Solution Engineer, a Cloud Solution Architect or a partner can reuse at a new customer.

The architecture is deliberately generic. Order to Cash is the reference workstream and the first demonstration, but the same core runs any process that starts with an incoming request and ends with an action in a system of record: a purchase request, a service intervention, a claim, an internal HR or IT request, a citizen request. Everything that changes from one customer, entity, region or business domain to another is captured in a versioned customer profile along seven axes of variation (section 3) and lives in configuration and in pluggable connectors, not in forked code.

In scope: the agent runtime, orchestration, integration layer, data and state, security and governance, deployment topologies, observability and evaluation, and the engineering lifecycle. Out of scope: the internal design of the customer's ERP, CRM or ITSM, and the user interface beyond Microsoft Teams, Outlook, Microsoft 365 Copilot and an optional web portal.

## 2. Design principles

| **Principle** | **What it means technically** |
|----|----|
| One core, many packs | A stable core (orchestration, state, security, observability) plus versioned **domain packs** that describe a workstream: request types, extraction schemas, rules, policies, prompts, templates, evaluation sets |
| Canonical request model | Every channel and every system maps to a single Request envelope; agents never handle channel- or system-specific formats directly |
| Capabilities, not systems | Agents call business capabilities (`customer.get`, `inventory.check`, `order.create`); adapters implement them per system (SAP, Dynamics 365, Salesforce, ServiceNow, custom API) |
| Profile, not sector | Each customer is described by a customer profile along seven axes of variation; a sector only supplies a preset of default values |
| Policy as configuration | Thresholds, autonomy levels, approvers, languages and SLAs are versioned policy files, resolved by scope (global, sector preset, customer profile, company, entity, site, domain) and capped by the autonomy ceiling and the compliance profile |
| Deterministic first, agentic for exceptions | A workflow skeleton with rules handles the standard path; reasoning models are used where judgement is needed, which keeps cost and latency predictable |
| System of record stays the master | No durable copy of master data; agents read and write through governed APIs, and the platform keeps only request state and an audit trail |
| Human in control | Every write above a configurable risk level goes through an approval; every decision is explained and traceable |
| Secure by default | One identity per agent, least privilege, separation of read and write tools, untrusted-input handling, private networking |
| Measurable by design | Every pack ships with an evaluation dataset, quality gates and business KPIs |

## 3. Adaptability model

### 3.1 The seven axes of variation

The IP adapts to a customer through seven axes of variation. Each axis answers one discovery question, and the answers form a versioned **customer profile**. A dimension qualifies as an axis only if it passes four tests:

- **Behaviour:** changing its value changes what the platform does at runtime, not only the wording.
- **Independence:** it can vary without the other axes changing.
- **Single artefact:** it is configured in exactly one place in the architecture.
- **Discoverable:** a customer can answer it in a discovery workshop.

| **Axis** | **Discovery question** | **Values** | **What it changes at runtime** | **Where it is configured** |
|----|----|----|----|----|
| Process pattern | How does a request of this kind get resolved? | Fulfil, approve, investigate, schedule, inform | Workflow skeleton variant: which core states are used, whether the request ends with a write, which waiting states apply | Workflow template in the core, selected per request type |
| Business domain | Which process are we automating? | Order to Cash, Procure to Pay, field service, claims, HR, IT, citizen services | Request types, extraction schemas, business rules, specialist agents, required capabilities, templates, evaluation sets | Domain pack |
| Requester type and trust | Who sends the request? | Employee, business customer, consumer, supplier, citizen, partner agent | Identity verification method, trust level given to the content, allowed reply destinations, tone, data sensitivity | Trust profile in the customer profile, enforced at the gateway and by the intake agent |
| Intake channel and format | How does the request arrive? | API, EDI, portal form, PDF, spreadsheet, email, chat, voice | Channel connectors, extraction route (parsing, document understanding or model), model tier mix, confidence thresholds, cost per request | Channel connectors and ingestion profile per request type |
| Autonomy level | What may the agents decide without a human? | Assist, human-in-the-loop, human-on-the-loop, autonomous | Autonomy ceiling; policy thresholds (section 11) operate below it and can never exceed it | Autonomy ceiling in the customer profile, thresholds in the policy set |
| Compliance regime | Which rules apply to this data and these decisions? | GDPR baseline, health data hosting, public-sector sovereignty, EU AI Act obligations | Region and residency, retention, masking, audit depth, explanation requirements, allowed model deployments, mandatory human decisions | Compliance profile, whose ceilings no policy can loosen |
| System landscape and integration readiness | Which systems hold the truth, and how can we reach them? | SAP, Dynamics 365, Salesforce, ServiceNow, simulated; API, file, screen-only | How each capability is fulfilled, write mode (direct, draft then release, file drop, executed by a human), latency | Capability bindings and adapters |

**Why sector is not an axis.** Sector fails the behaviour and single-artefact tests. Two companies in the same sector can behave very differently: a distributor receiving EDI orders from large accounts and one receiving free-text emails from small installers need different intake, trust and autonomy settings. Conversely, companies in different sectors can share an identical profile. Each concern that a sector used to carry now sits on the axis that drives it:

- Request types belong to the business domain.
- Regulatory constraints belong to the compliance regime.
- Typical systems belong to the system landscape.
- Vocabulary and the value model belong to the sector preset (section 3.2).

The former "area" dimension is split in the same way: residency goes to the compliance regime; entities, sites and languages become the cross-cutting dimensions described below.

### 3.2 Cross-cutting dimensions and sector presets

Three dimensions apply across all axes rather than forming axes of their own:

| **Dimension** | **What it covers** | **How it applies** |
|----|----|----|
| Scope | Group, legal entity, business unit, site | Every policy value is resolved by scope (section 11.4); approvers, thresholds and working hours can differ per entity or site |
| Locale | Languages, currencies, calendars, time zones | Templates, formats and working hours per scope; language detected per request |
| Deployment profile | Demo, single company, multi-entity and multi-region, partner-operated | Topology, isolation and stamps (section 13.2); the residency constraints of the compliance regime decide where stamps go |

A **sector preset** is a named set of default axis values, plus a sector vocabulary and value model inputs. It is a starting point for discovery and never a constraint: every value it supplies can be overridden in the customer profile. The contextualisation skill picks the closest preset and pre-fills the profile from the customer's public information and existing systems.

### 3.3 Customer profile

The customer profile records the answers to the seven discovery questions, references the sector preset it started from and pins the versions of the domain packs, compliance profile and bindings it uses. It is versioned in the configuration repository and promoted through the same pipeline as code (section 16). Every request records the profile version it was processed with, next to the policy and pack versions. The configuration formats are given in section 11.2.

Changing an axis value is a profile change. For example, adding EDI as a channel or raising the autonomy ceiling goes through review and re-runs the evaluation sets of the request types it affects (section 15).

### 3.4 Illustrative profiles

The three profiles below use the same core and differ only in configuration.

| **Axis** | **Profile A: electrical distributor** | **Profile B: multi-site internal services** | **Profile C: public body** |
|----|----|----|----|
| Sector preset | Distribution | None (cross-sector) | Public sector |
| Process pattern | Fulfil (orders), investigate (stock-outs), inform (status queries) | Fulfil (equipment, access), inform (policy questions) | Approve (applications), inform (status) |
| Business domain | Order to Cash with the stock-out extension | Internal IT and HR services | Citizen services |
| Requester type and trust | Business customers verified by address and master data; partner agents over A2A | Employees authenticated with Microsoft Entra ID, on-behalf-of identity | Citizens verified through the public identity provider before any decision; unverified requests receive information only |
| Intake channel and format | Email with PDF and spreadsheet attachments, EDI | Teams chat, portal form | Portal form with scanned documents, email |
| Autonomy level | Human-in-the-loop at go-live, human-on-the-loop for compliant orders after shadow mode | Autonomous for low-risk fulfilment, human-in-the-loop for access rights | Assist and human-in-the-loop; legal decisions always taken by a civil servant |
| Compliance regime | GDPR baseline | GDPR baseline with sensitivity labels on HR data | Public-sector sovereignty; EU AI Act high-risk obligations where the system supports eligibility decisions for public services |
| System landscape | SAP S/4HANA through APIs, WMS through file exchange | ServiceNow and HRIS through APIs | Case management system with file or screen-only integration |
| What differs at runtime | Rules-first path for EDI, document understanding for PDFs; direct ERP writes once guardrails pass | No document extraction; user identity propagated to every call; mostly small-tier models | Draft-only writes executed by a human; full explanation stored for every decision; no autonomous refusals |

### 3.5 Core and packs composition

**Diagram 1: How the core, customer profile, packs, policies and adapters fit together**

```mermaid
flowchart TB
    subgraph CORE["Request2Process core (shared, versioned)"]
        direction LR
        C1["Channel gateway"]
        C2["Workflow engine and orchestrator<br/>one template per process pattern"]
        C3["Core agents"]
        C4["State, audit and events"]
        C5["Security and governance"]
        C6["Observability and evaluation"]
    end

    subgraph PROFILE["Customer profile (per customer, versioned)"]
        direction LR
        SPR["Sector preset<br/>default axis values, vocabulary,<br/>value model inputs"]
        CPR["Seven axis values<br/>process patterns, domains, requester trust,<br/>intake, autonomy ceiling, compliance, landscape"]
    end

    subgraph PACKS["Configuration layer (per deployment)"]
        direction LR
        DP["Domain packs<br/>request types, schemas, rules,<br/>specialist agents, templates, evals"]
        TI["Trust and ingestion profiles<br/>identity checks, channels,<br/>extraction route"]
        CO["Compliance profile<br/>residency, retention,<br/>oversight ceilings"]
        PO["Policy set per scope<br/>thresholds, approvers,<br/>locale, SLAs"]
        BI["Capability bindings<br/>capability to adapter mapping"]
    end

    subgraph ADAPT["Capability adapters (MCP servers)"]
        direction LR
        A1["SAP adapter"]
        A2["Dynamics 365 adapter"]
        A3["Salesforce adapter"]
        A4["ServiceNow adapter"]
        A5["Custom API adapter"]
        A6["Simulated system for demos"]
    end

    SPR --> CPR
    CPR --> DP
    CPR --> TI
    CPR --> CO
    CPR --> PO
    CPR --> BI
    CO -. "ceilings" .-> PO
    PACKS --> CORE
    CORE --> ADAPT
```

### 3.6 Business domain templates

The table below shows how the same core supports different business domains. Each row corresponds to a domain pack; Order to Cash is the reference pack delivered with the IP, the others are templates to be completed with the relevant Industry Advisor. The default process pattern of each domain can be overridden per request type in the customer profile.

| **Domain pack** | **Default process pattern** | **Typical request** | **Specialist agents added to the core** | **System of record** | **Typical approval trigger** |
|----|----|----|----|----|----|
| Order to Cash (reference) | Fulfil | Purchase order from a customer by email or PDF | Availability and substitution, pricing, discount | ERP sales module | Price variance, credit limit, order value |
| Stock-out and reallocation | Investigate | Order line that cannot be served from the reference site | Sourcing and reallocation, split delivery | ERP and WMS | Inter-site transfer, impact on other orders |
| Procure to Pay | Approve | Internal purchase request, supplier query on an invoice | Supplier matching, budget check, three-way match | ERP purchasing and accounts payable | Budget overrun, new supplier, amount |
| Service request and field intervention | Schedule | Request for an intervention, collection or maintenance | Eligibility and contract check, scheduling | Field service or ITSM | Out-of-contract service, urgent slot |
| Claims and disputes | Investigate | Delivery claim, price dispute, warranty claim | Evidence analysis, entitlement, credit note proposal | ERP, CRM or claims system | Credit note amount, repeated claimant |
| Internal shared services | Fulfil or inform | HR, IT or facilities request from an employee | Policy lookup, entitlement, fulfilment | HRIS, ITSM, facilities system | Sensitive data, exception to policy |
| Public sector citizen request | Approve | Request or application from a citizen or company | Eligibility, document completeness | Case management system | Legal decision, missing evidence |

## 4. System context

**Diagram 2: System context**

```mermaid
flowchart LR
    REQ["Requesters<br/>customers, suppliers, employees,<br/>citizens, partner systems"]
    OPS["Business users<br/>order management, service desk,<br/>finance, supply, sales"]
    ADM["IT and agent CoE<br/>administrators, owners"]

    subgraph M365["Microsoft 365"]
        EXO["Exchange Online<br/>shared mailboxes"]
        TEAMS["Microsoft Teams"]
        COP["Microsoft 365 Copilot<br/>and Copilot Studio"]
    end

    RTP["Request2Process<br/>platform on Azure"]

    subgraph SOR["Systems of record"]
        ERP["ERP"]
        CRM["CRM"]
        ITSM["ITSM or case management"]
        OTHER["WMS, TMS, HRIS,<br/>custom applications"]
    end

    subgraph GOV["Governance and analytics"]
        A365["Agent 365"]
        PUR["Microsoft Purview<br/>and Defender"]
        FAB["Microsoft Fabric<br/>and Power BI"]
    end

    REQ -- "email, attachment, portal, API" --> EXO
    REQ -- "portal or API" --> RTP
    EXO --> RTP
    RTP -- "approvals and answers" --> TEAMS
    OPS --> TEAMS
    OPS --> COP
    COP --> RTP
    RTP -- "read and write via governed APIs" --> SOR
    RTP -- "replies" --> EXO
    RTP --> GOV
    ADM --> GOV
```

## 5. Logical architecture

### 5.1 Layered view

**Diagram 3: Logical layers and reference services**

```mermaid
flowchart TB
    subgraph L1["Layer 1 - Channels"]
        direction LR
        CH1["Shared mailboxes"]
        CH2["Teams channels and chats"]
        CH3["Web portal or form"]
        CH4["Partner API, EDI bridge"]
    end
    subgraph L2["Layer 2 - Ingestion and channel gateway"]
        direction LR
        IG1["Change notifications and triggers"]
        IG2["Normalisation to canonical Request"]
        IG3["Message queue"]
    end
    subgraph L3["Layer 3 - Experience and approvals"]
        direction LR
        EX1["Copilot Studio business assistant"]
        EX2["Adaptive Card approvals"]
        EX3["Microsoft 365 Copilot"]
    end
    subgraph L4["Layer 4 - Orchestration and agents"]
        direction LR
        OR1["Workflow engine"]
        OR2["Orchestrator agent"]
        OR3["Core agents"]
        OR4["Pack specialist agents"]
        OR5["Model router"]
    end
    subgraph L5["Layer 5 - Knowledge and understanding"]
        direction LR
        KN1["Document understanding"]
        KN2["Knowledge index<br/>catalogues, policies, contracts"]
        KN3["Rules engine"]
    end
    subgraph L6["Layer 6 - Integration"]
        direction LR
        IN1["API gateway"]
        IN2["Capability adapters (MCP)"]
        IN3["Low-code connectors"]
    end
    subgraph L7["Layer 7 - Data and state"]
        direction LR
        DA1["Request state store"]
        DA2["Document store"]
        DA3["Immutable audit log"]
        DA4["Analytics lakehouse"]
    end
    subgraph L8["Layer 8 - Cross-cutting: security, governance, observability"]
        direction LR
        X1["Agent identity"]
        X2["Secrets and keys"]
        X3["Content safety"]
        X4["Tracing and evaluation"]
        X5["Agent inventory and lifecycle"]
    end

    L1 --> L2 --> L4
    L3 <--> L4
    L4 <--> L5
    L4 <--> L6
    L4 <--> L7
    L8 -.-> L4
```

### 5.2 Component catalogue

| **Component** | **Responsibility** | **Reference Microsoft service** | **Alternatives** |
|----|----|----|----|
| Channel triggers | Detect new messages and create ingestion events | Microsoft Graph change notifications, Logic Apps | Power Automate, polling job |
| Channel gateway | Normalise any input to the canonical Request, store raw content, deduplicate | Azure Functions or Azure Container Apps | Logic Apps |
| Message queue | Decouple ingestion from processing, absorb peaks, enable retries | Azure Service Bus | Azure Event Hubs for very high volume |
| Workflow engine | Run the deterministic skeleton of the process, persist progress, resume after failure | Microsoft Agent Framework workflows hosted on Azure Container Apps | Durable Functions, Logic Apps |
| Orchestrator and agents | Plan, call specialist agents and tools, consolidate a proposal | Microsoft Foundry Agent Service, Microsoft Agent Framework | Semantic Kernel based agents |
| Models | Classification, extraction, reasoning, drafting | Azure OpenAI models in Microsoft Foundry | Other Foundry catalogue models |
| Document understanding | Extract structured fields from PDF, images, spreadsheets | Azure AI Content Understanding, Azure AI Document Intelligence | Multimodal model with schema output |
| Knowledge index | Product catalogues, policies, contracts, past resolutions | Azure AI Search | Foundry knowledge tools |
| Rules engine | Deterministic checks and policy evaluation | Rules as code in the workflow, policy files | Dataverse business rules |
| Business assistant and approvals | Conversational access, Adaptive Card approvals | Copilot Studio, Teams, Microsoft 365 Copilot | Teams app built with the Teams SDK |
| API gateway | Authentication, throttling, identity propagation, logging for all system calls | Azure API Management (including its MCP and AI gateway features) | Direct calls through a private network |
| Capability adapters | Implement business capabilities for each system of record | MCP servers on Azure Container Apps or Azure Functions | Power Platform connectors, Logic Apps |
| Request state store | Requests, lines, proposals, decisions | Azure Cosmos DB or Dataverse | Azure SQL Database |
| Document store | Raw messages and attachments | Azure Blob Storage | SharePoint library |
| Audit log | Tamper-evident record of agent and human decisions | Blob Storage with immutability policy, plus Log Analytics | Dataverse auditing |
| Analytics | KPIs and value tracking | Microsoft Fabric (OneLake) and Power BI | Azure Synapse |
| Security and governance | Agent identity, data protection, threat detection, inventory | Microsoft Entra Agent ID, Azure Key Vault, Azure AI Content Safety (Prompt Shields), Microsoft Purview, Microsoft Defender, Agent 365 | |
| Observability | Traces, metrics, evaluations, cost | Foundry tracing and evaluations, Azure Monitor, Application Insights (OpenTelemetry) | |

## 6. Agent architecture

### 6.1 Agent topology

The orchestrator runs a fixed workflow skeleton and calls agents as steps. Core agents exist in every deployment; specialist agents are contributed by domain packs and registered at deployment time.

**Diagram 4: Agent topology**

```mermaid
flowchart TB
    WF["Workflow engine<br/>deterministic skeleton"]
    ORC["Orchestrator agent<br/>planning and consolidation"]

    subgraph CORE_AG["Core agents (every pack)"]
        direction LR
        AG1["Intake and triage"]
        AG2["Extraction"]
        AG3["Context<br/>requester, contract, history"]
        AG4["Validation<br/>rules and checks"]
        AG5["Execution<br/>write to system of record"]
        AG6["Communication<br/>reply and clarification"]
        AG7["Business assistant<br/>questions and approvals"]
    end

    subgraph PACK_AG["Specialist agents (contributed by packs)"]
        direction LR
        SA1["Availability and substitution"]
        SA2["Sourcing and reallocation"]
        SA3["Pricing and discount"]
        SA4["Eligibility and entitlement"]
        SA5["Scheduling"]
        SA6["Claim evidence analysis"]
    end

    TOOLS["Capability tools via API gateway and MCP"]
    HUMAN["Human approver in Teams or Outlook"]

    WF --> ORC
    ORC --> CORE_AG
    ORC --> PACK_AG
    CORE_AG --> TOOLS
    PACK_AG --> TOOLS
    AG7 <--> HUMAN
    ORC <--> AG7
```

### 6.2 Agent contract

Every agent, core or specialist, is described by a manifest stored in the pack. The manifest is the unit of reuse, review and governance: it declares what the agent may read and write, which model tier it uses and how it is evaluated.

```yaml
# packs/order-to-cash/agents/availability-substitution.agent.yaml
id: availability-substitution
version: 1.2.0
owner: supply-ops-agent-owner@example.com
purpose: >
  Check availability for each validated line and propose compatible
  substitutes when the requested item cannot be served on time.
inputs:
  schema: schemas/validated-lines.schema.json
outputs:
  schema: schemas/availability-result.schema.json
tools:                       # capabilities, never systems
  - inventory.check          # read
  - product.find_substitutes # read
model_tier: standard         # see model routing table
autonomy: propose_only       # this agent never writes
max_tool_calls: 12
timeout_seconds: 60
evaluation:
  dataset: evals/availability-substitution.jsonl
  gates:
    substitute_compatibility: ">= 0.95"
    groundedness: ">= 0.90"
```

### 6.3 Orchestration patterns

| **Pattern** | **Used for** | **Example** |
|----|----|----|
| Sequential | Steps that depend on each other | Intake, then extraction, then context |
| Concurrent fan-out and join | Independent checks on the same request | Validation, availability and sourcing in parallel |
| Handoff | Transfer to a specialist when a condition is met | Credit issue handed to the credit agent and approver |
| Human-in-the-loop | Decisions above the autonomy level | Approval card, natural-language edit, resume |
| Clarification loop | Missing or ambiguous information | Reply to the requester, wait, resume on answer |
| Compensation | Undo or correct after a partial failure | Cancel a draft order if the reply cannot be sent |

### 6.4 Model routing

Each step is mapped to the cheapest model tier that meets its quality gate. Tiers are logical names; the deployment binds them to concrete model deployments in Microsoft Foundry, which lets a customer change models without touching packs.

| **Tier** | **Typical steps** | **Selection criteria** |
|----|----|----|
| Rules only | Mandatory field checks, price comparison, threshold evaluation | No model needed; deterministic and free |
| Small | Classification, language detection, routing, short replies | Low latency and cost, high volume |
| Multimodal extraction | Reading PDFs, scans, images, spreadsheets | Schema-constrained output with confidence per field |
| Standard | Substitution, sourcing scenarios, drafting replies | Balanced quality and cost |
| Reasoning | Ambiguous requests, conflicting constraints, exception handling | Used only on the exception path; budget capped per request |

## 7. Request lifecycle

**Diagram 5: Request state machine**

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Qualified : classified as in scope
    Received --> Rejected : spam, off-topic or unsafe
    Qualified --> Extracted
    Extracted --> Enriched : requester and context loaded
    Enriched --> Checked : rules and specialist agents done
    Checked --> ProposalReady
    Extracted --> AwaitingRequester : missing information
    Checked --> AwaitingRequester : clarification needed
    AwaitingRequester --> Extracted : requester answered
    AwaitingRequester --> Closed : timeout
    ProposalReady --> Executing : within autonomy level
    ProposalReady --> AwaitingApproval : guardrail crossed
    AwaitingApproval --> Executing : approved or edited
    AwaitingApproval --> Escalated : rejected or expert needed
    Escalated --> Executing : handled by a human
    Escalated --> Closed : cancelled
    Executing --> Executed : system of record updated
    Executing --> Failed : technical error after retries
    Failed --> Escalated
    Executed --> Replied : requester informed
    Replied --> Closed
    Rejected --> Closed
    Closed --> [*]
```

Each transition is written to the audit log with the actor (agent identity or user), the inputs used, the output and the reason. States are generic; a pack can add sub-states (for example `AwaitingCreditRelease`) but cannot remove core states, which keeps dashboards and KPIs comparable across workstreams.

## 8. Runtime flows

### 8.1 Standard processing flow

**Diagram 6: Standard flow from email to system of record**

```mermaid
sequenceDiagram
    autonumber
    actor R as Requester
    participant MB as Shared mailbox
    participant GW as Channel gateway
    participant Q as Service Bus queue
    participant WF as Workflow and orchestrator
    participant EXT as Extraction agent
    participant CTX as Context agent
    participant CHK as Validation and specialist agents
    participant APIM as API gateway and adapters
    participant SOR as System of record
    participant COM as Communication agent

    R->>MB: Sends request with attachment
    MB-->>GW: Change notification
    GW->>GW: Normalise to canonical Request, store raw content
    GW->>Q: Enqueue RequestReceived event
    Q->>WF: Start workflow instance
    WF->>EXT: Extract lines and fields
    EXT-->>WF: Structured lines with confidence
    WF->>CTX: Identify requester and load context
    CTX->>APIM: customer.get, contract.get
    APIM->>SOR: Read
    SOR-->>APIM: Customer and contract data
    APIM-->>CTX: Normalised result
    CTX-->>WF: Requester profile
    par Concurrent checks
        WF->>CHK: Rules and price checks
    and
        WF->>CHK: Availability and substitution
    and
        WF->>CHK: Credit and eligibility
    end
    CHK-->>WF: Findings and scenarios
    WF->>WF: Consolidate proposal and evaluate policy
    alt Within autonomy level
        WF->>APIM: order.create with execution identity
        APIM->>SOR: Write
        SOR-->>APIM: Order reference
        APIM-->>WF: Confirmation
        WF->>COM: Draft and send reply
        COM->>R: Confirmation with details
    else Guardrail crossed
        WF->>WF: Switch to approval flow, see diagram 7
    end
```

### 8.2 Human-in-the-loop approval

**Diagram 7: Approval with natural-language edit**

```mermaid
sequenceDiagram
    autonumber
    participant WF as Workflow and orchestrator
    participant BA as Business assistant in Copilot Studio
    actor U as Approver in Teams
    participant APIM as API gateway and adapters
    participant SOR as System of record

    WF->>WF: Persist state and pause instance
    WF->>BA: Approval request with proposal, reasons and alternatives
    BA->>U: Adaptive Card in Teams or Outlook
    alt Approve
        U->>BA: Approve
    else Edit in natural language
        U->>BA: Prefer a single delivery even if one day later
        BA->>WF: Edit instruction
        WF->>WF: Recompute proposal and re-check policy
        WF->>BA: Updated proposal
        BA->>U: Updated card
        U->>BA: Approve
    else Reject or escalate
        U->>BA: Reject with comment
        BA->>WF: Rejection
        WF->>WF: Move to Escalated state
    end
    BA->>WF: Decision with approver identity
    WF->>WF: Write decision to audit log and resume
    WF->>APIM: Execute approved proposal
    APIM->>SOR: Write
```

Approvals carry an expiry. If no decision is taken before the SLA set in the policy, the request is reassigned to a backup approver or escalated, and the requester can be sent a holding reply.

### 8.3 Reliability and error handling

| **Situation** | **Design response** |
|----|----|
| Duplicate message or retry from the channel | Idempotency key computed from channel message id and content hash; duplicates are linked, not reprocessed |
| Temporary failure of a system of record | Retries with exponential backoff at the API gateway and in the workflow; the instance resumes from its last checkpoint |
| Write succeeded but the response was lost | Write operations carry a client reference; the adapter checks for an existing record before creating a new one |
| Model returns an invalid or incomplete output | Schema validation of every agent output; one repair attempt, then fallback to a higher tier or escalation |
| Poison message | Moved to a dead-letter queue with an alert and a ready-to-handle case for a human |
| Partial failure after execution | Compensation step defined per capability (for example cancel draft order) |
| Model or region unavailable | Model router fails over to an alternative deployment declared for the same tier |

## 9. Integration architecture

### 9.1 Capability-based integration

Agents never call a system directly. They call **capabilities** exposed as MCP tools. The API gateway authenticates the agent, applies quotas, propagates the user identity when required and logs every call. Adapters translate the capability into the system's own API.

**Diagram 8: Capability-based integration**

```mermaid
flowchart LR
    subgraph AGENTS["Agents"]
        AGR["Read agents<br/>context, validation, availability"]
        AGW["Execution agent<br/>only agent with write tools"]
    end

    subgraph GATE["Azure API Management"]
        direction TB
        P1["Authentication with agent identity"]
        P2["Quotas, throttling, token limits"]
        P3["On-behalf-of identity propagation"]
        P4["Logging and tracing"]
    end

    subgraph MCP["Capability adapters (MCP servers)"]
        direction TB
        RD["Read capabilities<br/>customer.get, contract.get,<br/>product.search, inventory.check,<br/>price.get, credit.get"]
        WR["Write capabilities<br/>order.create, order.update,<br/>ticket.create, credit_note.propose"]
    end

    subgraph SYS["Systems of record"]
        S1["SAP ECC or S/4HANA<br/>OData services, BAPI via integration"]
        S2["Dynamics 365<br/>Dataverse, Finance and Operations entities,<br/>Business Central APIs"]
        S3["Salesforce or ServiceNow<br/>REST APIs"]
        S4["Custom or legacy<br/>REST, database views, files"]
        S5["Simulated ERP<br/>for demos and POC"]
    end

    AGR --> GATE
    AGW --> GATE
    GATE --> RD
    GATE --> WR
    RD --> SYS
    WR --> SYS
```

### 9.2 Capability catalogue

The catalogue is the contract between packs and adapters. A pack declares which capabilities it needs; a deployment binds each capability to an adapter. A new system is supported by writing one adapter, not by changing agents.

| **Capability** | **Type** | **Purpose** | **Used by workstreams** |
|----|----|----|----|
| `party.resolve` | Read | Identify the requester (customer, supplier, employee, citizen) from address or reference | All |
| `contract.get` | Read | Terms, price lists, SLAs, entitlements | Order to Cash, service, claims |
| `product.search` | Read | Find items by description, reference or EAN | Order to Cash, Procure to Pay |
| `product.find_substitutes` | Read | Compatible substitute items | Order to Cash, stock-out |
| `inventory.check` | Read | Availability by item and site, promised date | Order to Cash, stock-out |
| `sourcing.options` | Read | Alternative sites, transfer cost and lead time | Stock-out |
| `price.get` | Read | Contract price for a party and item | Order to Cash, claims |
| `credit.get` | Read | Credit exposure and status | Order to Cash |
| `budget.check` | Read | Remaining budget for a cost centre | Procure to Pay, internal services |
| `schedule.slots` | Read | Available intervention or delivery slots | Service request |
| `history.get` | Read | Past requests, orders, tickets, claims | All |
| `order.create` / `order.update` | Write | Create or modify a sales or purchase order | Order to Cash, Procure to Pay |
| `ticket.create` / `ticket.update` | Write | Create or update a case, ticket or work order | Service, internal services, public sector |
| `transfer.create` | Write | Create an inter-site transfer | Stock-out |
| `credit_note.propose` | Write | Create a draft credit note for approval | Claims |

Each capability has a JSON schema for input and output, a declared side effect (none, draft, commit), a compensation action for writes and an idempotency rule.

### 9.3 Binding example

```yaml
# deployments/company-example/bindings.yaml
capabilities:
  party.resolve:      { adapter: sap-s4,        operation: business_partner_lookup }
  contract.get:       { adapter: sap-s4,        operation: pricing_conditions }
  inventory.check:    { adapter: sap-s4,        operation: atp_check }
  sourcing.options:   { adapter: custom-wms,    operation: stock_by_site }
  history.get:        { adapter: salesforce,    operation: account_orders }
  order.create:       { adapter: sap-s4,        operation: sales_order_create, mode: draft_then_release }
  ticket.create:      { adapter: servicenow,    operation: case_create }
gateway:
  base_url: https://apim-rtp-weu.azure-api.net
  identity_propagation: on_behalf_of   # or agent_identity
```

## 10. Data architecture

### 10.1 Canonical Request envelope

Every channel produces the same envelope. Pack-specific fields go in `payload`, validated against the schema declared by the pack for the request type.

```json
{
  "requestId": "REQ-2026-000123",
  "tenant": "tenant-example",
  "scope": { "company": "company-example", "entity": "FR01", "site": null, "region": "westeurope" },
  "profileVersion": "company-example@1.0.0",
  "domain": "order-to-cash",
  "processPattern": "fulfil",
  "requestType": "sales-order",
  "channel": { "type": "email", "messageId": "AAMk...", "receivedAt": "2026-12-14T08:02:11Z" },
  "requester": { "type": "business-customer", "address": "buyer@customer.example", "partyId": null, "verified": false },
  "language": "fr",
  "attachments": [ { "name": "PO-4471.pdf", "blobUri": "raw/REQ-2026-000123/PO-4471.pdf", "contentHash": "sha256:..." } ],
  "payload": { "lines": [], "requestedDate": null, "references": {} },
  "state": "Received",
  "autonomyLevel": null,
  "policyVersion": null,
  "trace": { "correlationId": "c0a8...", "workflowInstanceId": null }
}
```

### 10.2 Reference data model

**Diagram 9: Reference data model**

```mermaid
erDiagram
    REQUEST ||--o{ REQUEST_LINE : contains
    REQUEST ||--o{ ATTACHMENT : has
    REQUEST ||--o{ FINDING : raises
    REQUEST ||--o{ PROPOSAL : produces
    PROPOSAL ||--o{ DECISION : "is decided by"
    REQUEST ||--o{ STATE_TRANSITION : tracks
    REQUEST ||--o| OUTCOME : "results in"
    REQUEST }o--|| POLICY_VERSION : "evaluated with"
    REQUEST }o--|| PACK_VERSION : "processed by"
    REQUEST }o--|| PROFILE_VERSION : "configured by"

    REQUEST {
        string requestId PK
        string tenant
        string scopeKey
        string domain
        string processPattern
        string requestType
        string requesterType
        string channel
        string requesterRef
        string state
        string autonomyLevel
        datetime receivedAt
    }
    REQUEST_LINE {
        string lineId PK
        string requestId FK
        string requestedItem
        string resolvedItem
        float quantity
        string unit
        float requestedPrice
        float contractPrice
        float confidence
    }
    ATTACHMENT {
        string attachmentId PK
        string requestId FK
        string blobUri
        string contentHash
    }
    FINDING {
        string findingId PK
        string requestId FK
        string type
        string severity
        string raisedBy
        string resolution
    }
    PROPOSAL {
        string proposalId PK
        string requestId FK
        string scenario
        float cost
        string leadTime
        float confidence
        string justification
    }
    DECISION {
        string decisionId PK
        string proposalId FK
        string actorType
        string actorId
        string action
        datetime decidedAt
    }
    STATE_TRANSITION {
        string transitionId PK
        string requestId FK
        string fromState
        string toState
        string actorId
        datetime at
    }
    OUTCOME {
        string requestId PK
        string sorReference
        string replyMessageId
        int processingSeconds
    }
    POLICY_VERSION {
        string policyVersion PK
        string scopeKey
        string hash
    }
    PACK_VERSION {
        string packVersion PK
        string domain
        string hash
    }
    PROFILE_VERSION {
        string profileVersion PK
        string preset
        string complianceProfile
        string autonomyCeiling
        string hash
    }
```

### 10.3 Data stores and retention

| **Store** | **Content** | **Reference service** | **Retention (default, configurable)** |
|----|----|----|----|
| Raw content | Original messages and attachments | Azure Blob Storage, private endpoint, customer-managed keys optional | Aligned with the customer's records policy |
| Request state | Requests, lines, findings, proposals, decisions | Azure Cosmos DB (partition key: tenant and scope) or Dataverse | Active plus a defined archive period |
| Audit log | State transitions, agent tool calls, approvals | Immutable Blob Storage and Log Analytics | As required by internal control and regulation |
| Knowledge index | Catalogues, policies, contract clauses, resolved cases | Azure AI Search with security trimming | Refreshed from sources, no master copy |
| Configuration | Packs, policies, bindings | Git repository, deployed to Azure App Configuration | Versioned indefinitely |
| Analytics | Business events and KPIs | Microsoft Fabric (OneLake), Power BI | Per analytics policy |

Business events (`RequestReceived`, `ProposalReady`, `ApprovalRequested`, `RequestExecuted`, `RequestClosed`) are published to Azure Event Grid or Service Bus topics and landed in Fabric. This decouples analytics from the runtime and lets a customer plug in its own consumers.

## 11. Configuration model: domain packs and policies

### 11.1 Configuration structure

```text
packs/
  order-to-cash/
    pack.yaml                    # metadata, version, required capabilities
    request-types/
      sales-order.yaml           # classification hints, extraction schema, default process pattern
      order-change.yaml
    schemas/
      sales-order.schema.json
      validated-lines.schema.json
    agents/
      availability-substitution.agent.yaml
      pricing-discount.agent.yaml
    rules/
      mandatory-fields.yaml
      price-tolerance.yaml
    prompts/
      extraction.prompt.md
      reply.prompt.md
    templates/
      reply-confirmation.fr.md
      reply-confirmation.en.md
    evals/
      extraction.jsonl
      end-to-end.jsonl
    kpis.yaml                    # KPI definitions and value model inputs
presets/
  sectors/
    distribution.yaml            # default axis values, vocabulary, value model defaults
    public-sector.yaml
compliance/
  gdpr-baseline.yaml             # ceilings and requirements per compliance regime
  public-sector-sovereign.yaml
profiles/
  company-example.profile.yaml   # the seven axis values for one customer
policies/
  global.yaml
  company-example/company.yaml
  company-example/entities/FR01.yaml
deployments/
  company-example/bindings.yaml
```

### 11.2 Customer profile, sector preset and compliance profile

The customer profile is the root of a customer's configuration. It starts from a sector preset, records the value of each axis and references the other artefacts by version.

```yaml
# profiles/company-example.profile.yaml
id: company-example
version: 1.0.0
preset: sectors/distribution@1.0.0          # defaults, overridden below
axes:
  domains: [order-to-cash@1.0.0]            # business domain packs
  processPatterns:                          # overrides of the pack defaults, per request type
    order-status-query: inform
  requesters:                               # requester type and trust
    - { type: business-customer, verification: address-and-master-data, replyTo: verified-requester }
    - { type: partner-agent, verification: a2a-signed-identity, replyTo: calling-agent }
  intake:                                   # channel and format, per channel
    - { channel: email, formats: [pdf, xlsx, free-text], route: document-understanding }
    - { channel: edi, formats: [edifact-orders], route: parser }
  autonomyCeiling: human-on-the-loop        # assist | human-in-the-loop | human-on-the-loop | autonomous
  compliance: compliance/gdpr-baseline@1.0.0
  landscape:
    bindings: deployments/company-example/bindings.yaml
    readiness: { erp: api, wms: file }      # api | file | screen-only
crossCutting:
  policies: policies/company-example/       # scope: group, entities, sites
  locales: [fr-FR, en-GB, es-ES]
  deployment: single-company-single-region
```

A sector preset uses the same axis keys, holds only default values and adds the sector vocabulary and value model inputs:

```yaml
# presets/sectors/distribution.yaml
id: distribution
version: 1.0.0
defaults:
  domains: [order-to-cash, stock-out]
  requesters: [business-customer, supplier]
  intake: [email, edi, portal-form]
  autonomyCeiling: human-in-the-loop
  compliance: compliance/gdpr-baseline
vocabulary: glossary/distribution.yaml      # units, catalogue codes, EAN conventions
valueModel: value/distribution.yaml
```

A compliance profile sets ceilings that no customer profile or policy can loosen, and requirements that always apply. The values below are illustrative:

```yaml
# compliance/public-sector-sovereign.yaml
id: public-sector-sovereign
version: 1.0.0
ceilings:
  autonomyCeiling: human-in-the-loop
  dataResidency: [francecentral]
  modelDeployments: [data-zone-eu]
requirements:
  explanationStoredForEveryDecision: true
  humanDecisionRequiredFor: [eligibility-refusal, legal-decision]
  maskInTraces: [national-id, health, bank-account]
  euAiAct: { riskClass: high, fundamentalRightsAssessment: required }
```

The autonomy ceiling limits which autonomy levels of the policy (section 11.4) can be reached:

| **Autonomy ceiling** | **Behaviour** | **Policy levels that can be reached** |
|----|----|----|
| Assist | Agents prepare the proposal and the draft reply; a human executes every action | Escalation only; writes are created as drafts |
| Human-in-the-loop | Every write needs an approval | Simple approval, expert approval, escalation |
| Human-on-the-loop | Writes within the autonomous thresholds run without approval; humans monitor a live queue and can stop or reverse them | All levels |
| Autonomous | As human-on-the-loop, with sampled review instead of live monitoring | All levels |

The effective ceiling is the stricter of the customer profile and the compliance profile.

### 11.3 Pack manifest example

```yaml
# packs/order-to-cash/pack.yaml
id: order-to-cash
version: 1.0.0
description: Sales order intake from email and documents into the ERP
defaultProcessPattern: fulfil
requestTypes: [sales-order, order-change, order-status-query]
requiredCapabilities:
  - party.resolve
  - contract.get
  - product.search
  - inventory.check
  - price.get
  - credit.get
  - order.create
optionalCapabilities:
  - product.find_substitutes
  - sourcing.options          # enables the stock-out extension
specialistAgents:
  - agents/availability-substitution.agent.yaml
  - agents/pricing-discount.agent.yaml
languages: [fr, en, es]
kpis: kpis.yaml
```

### 11.4 Policy example and scope resolution

```yaml
# policies/company-example/entities/FR01.yaml
scope: { company: company-example, entity: FR01 }
inherits: company-example/company.yaml
domains:
  order-to-cash:
    autonomy:
      autonomous:
        maxOrderValue: 20000          # EUR
        minExtractionConfidence: 0.92
        maxPriceVariancePct: 0
        allowSubstitution: false
      simpleApproval:
        maxOrderValue: 100000
        maxPriceVariancePct: 3
        approverGroup: adv-fr01@example.com
      expertApproval:
        triggers: [credit_limit_exceeded, inter_site_transfer, order_value_above_simple]
        approverGroup: credit-supply-fr01@example.com
    approvalSla: PT4H
    workingHours: { timezone: Europe/Paris, days: Mon-Fri, from: "08:00", to: "18:00" }
    replyLanguage: requester
```

Policies are resolved from the most general to the most specific scope; a more specific value overrides a more general one. The result is then capped by the effective autonomy ceiling and by the compliance profile, which no scope can loosen. Every evaluated request records the resolved policy version and the profile version.

**Diagram 10: Policy resolution and autonomy decision**

```mermaid
flowchart TB
    G["Global defaults"] --> S["Sector preset defaults"]
    S --> PF["Customer profile"]
    PF --> C["Company policy"]
    C --> E["Entity, region or site policy"]
    E --> W["Domain and request type overrides"]
    W --> CAP["Capped by autonomy ceiling<br/>and compliance profile"]
    CAP --> RP["Resolved policy, versioned and hashed"]

    RP --> D1{"Unsafe content or<br/>unknown requester?"}
    D1 -- "yes" --> ESC["Escalate to a human"]
    D1 -- "no" --> D0{"Ceiling is assist?"}
    D0 -- "yes" --> DRAFT["Draft prepared,<br/>human executes"]
    D0 -- "no" --> D2{"Hard rule violated?<br/>credit block, legal constraint"}
    D2 -- "yes" --> EXP["Expert approval"]
    D2 -- "no" --> D3{"Ceiling allows autonomy and<br/>within autonomous limits?"}
    D3 -- "yes" --> AUTO["Autonomous execution"]
    D3 -- "no" --> D4{"Within simple approval limits?"}
    D4 -- "yes" --> SIM["Simple approval"]
    D4 -- "no" --> EXP
```

### 11.5 Second example: internal IT and HR service requests

The same core runs an internal shared-services domain (profile B in section 3.4) by changing the profile, the pack and the bindings. No core code changes. Compared with profile A, the requester becomes an authenticated employee, the intake moves to Teams and portal forms with no document extraction, and the user identity is propagated to every system call.

```yaml
# packs/internal-services/pack.yaml
id: internal-services
version: 0.1.0
defaultProcessPattern: fulfil
requestTypes: [access-request, equipment-request, hr-certificate, policy-question]
requiredCapabilities: [party.resolve, history.get, ticket.create, ticket.update]
optionalCapabilities: [budget.check]
specialistAgents:
  - agents/policy-entitlement.agent.yaml
languages: [fr, en]
---
# profiles/company-example.profile.yaml (extract)
axes:
  domains: [internal-services@0.1.0]
  processPatterns: { policy-question: inform }
  requesters:
    - { type: employee, verification: entra-id, identityPropagation: on_behalf_of }
  intake:
    - { channel: teams-chat, formats: [free-text], route: model }
    - { channel: portal-form, formats: [structured], route: parser }
  autonomyCeiling: autonomous
---
# deployments/company-example/bindings.yaml (extract)
capabilities:
  party.resolve:  { adapter: entra-hris,  operation: employee_lookup }
  ticket.create:  { adapter: servicenow,  operation: incident_or_request_create }
  budget.check:   { adapter: d365-fo,     operation: cost_centre_budget }
```

## 12. Security architecture

### 12.1 Identity and trust boundaries

**Diagram 11: Identity, trust boundaries and controls**

```mermaid
flowchart LR
    subgraph EXT["Untrusted zone"]
        IN["Incoming emails, attachments,<br/>portal submissions"]
    end

    subgraph M365T["Microsoft 365 tenant"]
        MBX["Shared mailbox"]
        TMS["Teams and Copilot Studio"]
        USR["Business users<br/>Entra ID, Conditional Access"]
    end

    subgraph AZ["Azure subscription, private network"]
        SAFE["Content safety<br/>Prompt Shields, file scanning"]
        RT["Agent runtime<br/>each agent has an Entra Agent ID"]
        KV["Key Vault<br/>no secrets in code"]
        GWY["API Management<br/>token validation, OBO, quotas"]
        ST["State, audit and documents<br/>private endpoints, encryption"]
    end

    subgraph SORZ["Systems of record"]
        SORX["ERP, CRM, ITSM"]
    end

    subgraph GOVZ["Governance"]
        A365G["Agent 365 inventory and lifecycle"]
        PURV["Purview labels and DLP"]
        DEF["Defender threat detection"]
    end

    IN --> MBX
    MBX -- "Graph, least-privilege mailbox scope" --> SAFE
    SAFE --> RT
    RT --> KV
    RT -- "agent token" --> GWY
    USR --> TMS
    TMS -- "user token for OBO" --> RT
    GWY -- "scoped credentials" --> SORX
    RT --> ST
    RT -.-> GOVZ
```

### 12.2 Threats and controls

| **Threat** | **Example** | **Controls** |
|----|----|----|
| Prompt injection in incoming content | An email asks the agent to ignore the credit policy | Incoming content handled as data, never as instructions; Prompt Shields; policy decisions taken by rules, not by the model; write tools isolated in the execution agent |
| Requester spoofing | A display name imitates a key customer | Identification on verified address and master data only; unknown or mismatched requester goes to escalation |
| Excessive agent permissions | A read agent creates an order | One Entra Agent ID per agent; read and write tools separated; gateway policies per agent identity |
| Data exfiltration | Agent sends customer data to an external address | Replies only to the verified requester or to configured domains; Purview DLP on outgoing mail; no open web tools in production |
| Sensitive data exposure | Payment or personal data in prompts and logs | Purview sensitivity labels, masking in traces, data residency per region, retention policies |
| Malicious attachments | Macro or malware in a file | File type allow-list, Defender scanning before processing, conversion to text or images in a sandbox |
| Uncontrolled agent sprawl | Agents created without an owner | Agent 365 inventory, named owners in manifests, lifecycle reviews |
| Cost abuse | Flood of requests to drive model spend | Rate limits per channel and requester, token budgets per request at the gateway, alerts |

### 12.3 Identity modes for system calls

| **Mode** | **When to use** | **How** |
|----|----|----|
| Agent identity | Autonomous processing where no user is involved | Entra Agent ID or managed identity, scoped role in the target system |
| On behalf of the user | Assistant answering a user, or execution after an approval where the approver's rights must apply | User token from Teams or Copilot exchanged at the gateway |
| Technical integration user | Legacy systems without modern authentication | Credentials in Key Vault, accessed only by the adapter, rotated |

## 13. Deployment architecture

### 13.1 Azure reference deployment

**Diagram 12: Reference deployment on Azure (one regional stamp)**

```mermaid
flowchart TB
    subgraph M365D["Microsoft 365 tenant"]
        EXOD["Exchange Online"]
        TEAMSD["Teams"]
        CPS["Copilot Studio environment"]
    end

    subgraph HUB["Hub virtual network"]
        FW["Azure Firewall"]
        DNS["Private DNS zones"]
        ER["ExpressRoute or VPN<br/>to on-premises systems"]
    end

    subgraph SPOKE["Request2Process spoke, one per region"]
        subgraph APP["Application subnet"]
            ACA["Azure Container Apps<br/>gateway, workflow, MCP adapters"]
            FUNC["Azure Functions<br/>triggers"]
        end
        subgraph AI["AI services, private endpoints"]
            FDY["Microsoft Foundry project<br/>Agent Service, models, evaluations"]
            CU["Content Understanding"]
            SRCH["Azure AI Search"]
            CS["Content Safety"]
        end
        subgraph DATA["Data, private endpoints"]
            SB["Service Bus"]
            COS["Cosmos DB"]
            BLOB["Blob Storage, immutable audit"]
            KVD["Key Vault"]
            APPC["App Configuration"]
        end
        APIMD["API Management<br/>internal mode"]
        MON["Application Insights<br/>Log Analytics"]
    end

    FABD["Microsoft Fabric workspace"]
    SORD["Systems of record<br/>cloud or on-premises"]

    EXOD --> FUNC
    CPS <--> APIMD
    FUNC --> SB
    SB --> ACA
    ACA --> FDY
    ACA --> CU
    ACA --> SRCH
    ACA --> CS
    ACA --> COS
    ACA --> BLOB
    ACA --> KVD
    ACA --> APPC
    ACA --> APIMD
    APIMD --> FW
    FW --> ER
    ER --> SORD
    APIMD --> SORD
    ACA --> MON
    COS --> FABD
    SPOKE --- HUB
```

### 13.2 Deployment topologies

| **Topology** | **When** | **Characteristics** |
|----|----|----|
| Demo and POC | Customer demonstration, first proof of value | Single resource group, public endpoints allowed, simulated ERP adapter, synthetic data, deployed in under a day from templates |
| Single company, single region | First production at a customer | Hub and spoke, private endpoints, one production stamp plus test, real adapters |
| Multi-entity, multi-region | Group with entities in several countries or data residency needs | One stamp per region, shared configuration repository, policies resolved per entity, global analytics with regional data kept in region |
| Partner-operated or multi-tenant | Partner offering the IP as a managed service | Tenant isolation by partition and identity, per-tenant keys, per-tenant cost reporting |

**Diagram 13: Multi-region, multi-entity topology**

```mermaid
flowchart TB
    REPO["Configuration repository<br/>core, packs, policies, bindings"]
    PIPE["CI/CD pipelines<br/>tests and evaluation gates"]
    REPO --> PIPE

    subgraph EU["Stamp: West Europe"]
        EU1["Runtime and data<br/>entities FR01, DE01, ES01"]
    end
    subgraph US["Stamp: East US"]
        US1["Runtime and data<br/>entities US01, CA01"]
    end
    subgraph AP["Stamp: Southeast Asia"]
        AP1["Runtime and data<br/>entities SG01, AU01"]
    end

    PIPE --> EU
    PIPE --> US
    PIPE --> AP

    GLOB["Group analytics in Fabric<br/>aggregated KPIs, no raw personal data"]
    A365X["Agent 365<br/>single inventory across stamps"]

    EU1 --> GLOB
    US1 --> GLOB
    AP1 --> GLOB
    EU1 -.-> A365X
    US1 -.-> A365X
    AP1 -.-> A365X
```

### 13.3 Environments

Each deployment has at least three environments: development (simulated adapters, synthetic data), test or acceptance (connected to the customer's test systems, full evaluation suite) and production. Packs and policies are promoted through the same pipeline as code, so a threshold change follows the same review and evaluation gates as a new agent.

## 14. Non-functional design

### 14.1 Performance budget

The functional specification targets less than 7 minutes from receipt to booking for a standard case, against about 30 minutes for manual processing in the indicative value model. The per-step budget below is a design target to be confirmed during the MVP.

| **Step** | **Design target (standard case)** |
|----|----|
| Ingestion and normalisation | Under 30 seconds after the message arrives |
| Classification and safety checks | Under 10 seconds |
| Extraction of a multi-page document | Under 60 seconds |
| Context loading and concurrent checks | Under 90 seconds |
| Proposal and policy evaluation | Under 30 seconds |
| Execution and reply | Under 60 seconds |
| Total, autonomous path | Under 5 minutes, leaving margin under the 7-minute target |

Time spent waiting for a human approval or for a requester's answer is measured separately and governed by the approval SLA in the policy.

### 14.2 Scalability, availability and cost

| **Concern** | **Design** |
|----|----|
| Volume peaks | Queue-based load levelling; workflow workers scale on queue length in Azure Container Apps |
| Model capacity | Provisioned or data zone deployments for the main tiers, with fallback deployments per tier |
| Availability | Zone-redundant services in each stamp; workflow checkpoints allow resumption; requests are never lost once queued |
| Disaster recovery | Configuration redeployable from the repository; state and audit replicated to a paired region where the customer requires it |
| Cost control | Cost per request tracked from token usage, document pages and compute; deterministic path first; reasoning tier only on exceptions; budgets and alerts per workstream |
| Multilingual | Language detected at intake; extraction and replies per language; templates per language in the pack |

Cost per request can be monitored with a simple model: the sum over steps of tokens consumed multiplied by the unit price of the model tier, plus document pages processed multiplied by the extraction price, plus a share of fixed platform costs. The target is a cost per request well below the cost of the manual handling time it replaces.

## 15. Observability, evaluation and quality

### 15.1 Observability

Every request carries a correlation id from ingestion to reply. Agents, tools and adapters emit OpenTelemetry traces to Application Insights and Foundry tracing, so a single view shows the path of a request, the prompts and tool calls (with sensitive fields masked), latency and cost per step. Business events feed the KPI dashboard in Power BI: touchless rate, processing time, blocked orders, escalation rate, cost per request and value delivered.

### 15.2 Evaluation pipeline

**Diagram 14: Evaluation and release gates**

```mermaid
flowchart LR
    GD["Golden datasets per pack<br/>real anonymised and synthetic requests"]
    OFF["Offline evaluation<br/>extraction accuracy, decision accuracy,<br/>groundedness, safety, cost"]
    GATE{"Quality gates met?"}
    SHADOW["Shadow mode in production<br/>agents propose, humans decide"]
    PROG["Progressive autonomy<br/>by request type and threshold"]
    ON["Online monitoring<br/>drift, overrides, incidents"]
    FB["Feedback loop<br/>human edits and rejections<br/>become new test cases"]

    GD --> OFF --> GATE
    GATE -- "no" --> FIX["Fix prompts, rules, schemas<br/>or model tier"]
    FIX --> OFF
    GATE -- "yes" --> SHADOW --> PROG --> ON --> FB --> GD
```

### 15.3 Quality gates (defaults per pack)

| **Metric** | **Definition** | **Default gate** |
|----|----|----|
| Field extraction accuracy | Correct critical fields / total critical fields | 95% or more (functional requirement) |
| Decision accuracy | Proposals accepted without edit by reviewers in shadow mode | Set per pack, reviewed before raising autonomy |
| False autonomy rate | Requests executed autonomously that a reviewer would have stopped | As close to zero as possible; any occurrence reviewed |
| Safety | Injection and jailbreak test cases correctly blocked | 100% of the pack's safety suite |
| Groundedness of replies | Replies supported by system data | Set per pack |
| Cost and latency | Per request, per step | Within budget defined in section 14 |

## 16. Engineering lifecycle and repository

```text
Request2Process/
  core/
    gateway/                 # channel normalisation, idempotency
    workflow/                # workflow skeleton, state machine, policy engine
    agents/                  # core agent definitions and prompts
    sdk/                     # capability client, schemas, telemetry helpers
  adapters/
    sap-s4/  d365-fo/  d365-bc/  salesforce/  servicenow/  custom-rest/  simulated-erp/
  packs/
    order-to-cash/  stock-out/  procure-to-pay/  service-request/  claims/  internal-services/
  presets/                   # sector presets: default axis values, vocabulary, value model
  compliance/                # compliance profiles
  profiles/                  # customer profiles
  policies/
  deployments/
    demo/  company-example/
  infra/
    bicep/                   # or terraform/: landing zone, stamp, monitoring
  evals/
    shared-safety-suite.jsonl
  docs/
    architecture.md          # this document
    adr/                     # architecture decision records
  .github/workflows/         # or Azure Pipelines: build, test, evaluate, deploy
```

| **Practice** | **Rule** |
|----|----|
| Versioning | Semantic versions for core, adapters and packs; a deployment pins exact versions |
| Infrastructure as code | Every environment created from templates; no manual portal changes in production |
| Pipeline gates | Unit tests, schema validation of packs and policies, offline evaluation, security scan, then deployment |
| Change of policy | Same pull request flow as code, with approval from the business owner of the workstream |
| Documentation | Each pack has a README with purpose, capabilities, KPIs and known limitations |

## 17. Playbook: adapting the IP to a new context

| **Step** | **Activity** | **Output** | **Indicative effort** |
|----|----|----|----|
| 1 | Run the seven-question discovery (section 3.1), starting from the closest sector preset | Draft customer profile, selected domain packs and compliance profile | Hours |
| 2 | List request types and collect 50 to 200 real anonymised examples | Request catalogue, first evaluation set | Days |
| 3 | Define or adapt the extraction schema per request type | JSON schemas, extraction prompt | Days |
| 4 | Map required capabilities to the customer's systems; reuse or write adapters | Bindings file, adapters | Days to weeks, depending on systems |
| 5 | Set policies per scope with the business owners, within the autonomy ceiling and the compliance profile | Policy files, approver groups | Days |
| 6 | Deploy the demo or POC topology with the simulated adapter, then real adapters | Running environment | Days |
| 7 | Run offline evaluation, then shadow mode in production | Evaluation report, accepted quality gates | Weeks |
| 8 | Raise autonomy progressively by request type and threshold, up to the profile's autonomy ceiling | Production with measured touchless rate | Ongoing |
| 9 | Measure value with the KPI model and the Industry Advisor | Value report for the customer and for the v-team | Ongoing |

The indicative efforts are planning assumptions to be refined after the first deployments.

## 18. Architecture decisions and open points

| **ID** | **Decision** | **Options** | **Current recommendation** | **Status** |
|----|----|----|----|----|
| ADR-01 | Orchestration host | Foundry Agent Service hosted agents; Microsoft Agent Framework workflows in Container Apps; combination | Agent Framework workflow skeleton in Container Apps, agents in Foundry Agent Service | To validate in MVP |
| ADR-02 | Request state store | Cosmos DB; Dataverse; Azure SQL | Cosmos DB for scale; Dataverse when the customer is Power Platform centric or uses Dynamics 365 | Open per customer |
| ADR-03 | Approval experience | Copilot Studio agent with Adaptive Cards; custom Teams app | Copilot Studio, to stay low-code and governed | Proposed |
| ADR-04 | Integration protocol | MCP servers behind API Management; direct connectors | MCP behind API Management for agents, connectors for low-code flows | Proposed |
| ADR-05 | Business Central customers | Native Sales Order Agent; full Request2Process core | Start with the native agent, add the core for stock-out, multi-channel and monitoring | Proposed |
| ADR-06 | Demo ERP | Simulated SAP; Business Central; both | To decide with the v-team (open question in the functional spec) | Open |
| ADR-07 | Rules engine | Rules in workflow code; declarative rule files; external engine | Declarative rule files evaluated by the workflow | Proposed |
| ADR-08 | Unit of customer adaptation | Sector packs; customer profile along axes of variation | Customer profile along seven axes, with sector presets as defaults and compliance ceilings that cannot be loosened (section 3) | Proposed |

Open points: ownership of the repository and of demo maintenance; reuse conditions of the existing Agentic Order to Cash demonstrator code; Industry Advisor validation of the value model and of the workstream templates beyond Order to Cash.

## Appendix A: glossary

| **Term** | **Meaning** |
|----|----|
| Adapter | MCP server that implements capabilities for one system of record |
| Autonomy ceiling | Upper bound on agent autonomy set in the customer profile and the compliance profile: assist, human-in-the-loop, human-on-the-loop, autonomous |
| Autonomy level | Degree to which a request can be executed without human approval: autonomous, simple approval, expert approval, escalation |
| Capability | A business operation exposed as a tool, independent of the system that fulfils it |
| Compliance profile | Versioned set of ceilings and requirements for a compliance regime: residency, retention, masking, mandatory human decisions |
| Customer profile | Versioned record of a customer's values on the seven axes of variation, with references to its preset, packs, compliance profile and bindings |
| Domain pack | Versioned configuration of a business domain: request types, schemas, agents, rules, prompts, templates, evaluations |
| MCP | Model Context Protocol, the standard used to expose tools to agents |
| Policy | Versioned set of thresholds, approvers and settings resolved by scope |
| Process pattern | How a request is resolved: fulfil, approve, investigate, schedule or inform; selects the workflow template |
| Sector preset | Default axis values for a sector, plus vocabulary and value model inputs; a starting point that the customer profile can override |
| Shadow mode | Agents propose and humans decide, to measure quality before granting autonomy |
| Stamp | One regional deployment of the full runtime and its data |
| System of record | The business application that holds the authoritative data and transactions (ERP, CRM, ITSM) |

## Appendix B: diagram index

| **#** | **Diagram** | **Section** |
|----|----|----|
| 1 | Core, customer profile, packs, policies and adapters | 3.5 |
| 2 | System context | 4 |
| 3 | Logical layers | 5.1 |
| 4 | Agent topology | 6.1 |
| 5 | Request state machine | 7 |
| 6 | Standard processing flow | 8.1 |
| 7 | Human-in-the-loop approval | 8.2 |
| 8 | Capability-based integration | 9.1 |
| 9 | Reference data model | 10.2 |
| 10 | Policy resolution and autonomy decision | 11.4 |
| 11 | Identity, trust boundaries and controls | 12.1 |
| 12 | Reference deployment on Azure | 13.1 |
| 13 | Multi-region, multi-entity topology | 13.2 |
| 14 | Evaluation and release gates | 15.2 |
