# Request to Process

**Functional and technical specifications for a Repeatable Success IP**

*From Order to Cash to any business request: receive, understand and process a request end to end with a team of governed agents.*

| **Item** | **Value** |
|----|----|
| Version | 0.1 (draft for v-team review) |
| Date | 15 December 2026 |
| Author | François-Xavier Kim, Sr Solution Engineer Cloud & AI |
| Sponsor | v-Team Repeatable Success (Gilles du Crest) |
| Starting industry | Retail & Consumer Goods, extending to Manufacturing / distribution / services |
| Status | To be presented at the v-team review on 16 December 2026 |

## Contents

- [1. Summary](#1-summary)
- [2. Background and origin](#2-background-and-origin)
- [3. Objectives and scope](#3-objectives-and-scope)
  - [3.1 Objectives](#31-objectives)
  - [3.2 In scope](#32-in-scope)
  - [3.3 Out of scope (version 1)](#33-out-of-scope-version-1)
  - [3.4 Guiding principles](#34-guiding-principles)
- [4. Actors and personas](#4-actors-and-personas)
- [5. Use cases and business variants](#5-use-cases-and-business-variants)
- [6. Target end-to-end process](#6-target-end-to-end-process)
- [7. Functional requirements](#7-functional-requirements)
- [8. Agent catalogue](#8-agent-catalogue)
- [9. Human validation and autonomy levels](#9-human-validation-and-autonomy-levels)
- [10. Technical architecture](#10-technical-architecture)
  - [10.1 Layered view](#101-layered-view)
  - [10.2 Sequenced technical flow](#102-sequenced-technical-flow)
  - [10.3 Deployment variants](#103-deployment-variants)
- [11. Reference data model](#11-reference-data-model)
- [12. Non-functional requirements](#12-non-functional-requirements)
- [13. Agent security and governance](#13-agent-security-and-governance)
- [14. Indicators and value model](#14-indicators-and-value-model)
  - [14.1 Success indicators](#141-success-indicators)
  - [14.2 Indicative value model](#142-indicative-value-model)
- [15. Repeatable Success IP packaging](#15-repeatable-success-ip-packaging)
- [16. Reference demonstration](#16-reference-demonstration)
- [17. Delivery plan](#17-delivery-plan)
- [18. Risks and mitigations](#18-risks-and-mitigations)
- [19. Open questions](#19-open-questions)
- [Appendix: internal sources](#appendix-internal-sources)

## 1. Summary

Request to Process is an accelerator that turns the handling of an incoming request (order, replenishment request, service request, complaint) into an end-to-end agentic flow. The request arrives by email, attachment, Teams or portal; a team of specialised agents understands it, checks it, builds a processing proposal, has it validated by a human when needed, then executes it in the customer's system of record (ERP, CRM, ITSM) and replies to the requester.

The core of the IP is the Order to Cash scenario, already in production or being deployed at several customers (Rexel, Sonepar, Pernod Ricard). The IP generalises this core into a reusable "Request to Process" model for other industries and includes, as an extension, stock-out management: when a request cannot be fulfilled, a workflow proposes scenarios (substitution, reallocation between warehouses, split delivery) for a human to decide on.

The architectural principle is simple and differentiating: the system of record remains the source of truth, agents become the system of execution, and employees become the supervisors of decisions. Entering through the customer request (email, Teams) positions Microsoft where the incumbent supply chain vendors (Blue Yonder, Manhattan, o9) are not.

## 2. Background and origin

The Repeatable Success v-team aims to turn isolated wins into packaged accelerators that are reusable and easy to push, using a common framework: quantified impact, problem and demo, proof of reuse, next step, value for Microsoft. The scoping note lists Order2Cash (RCG sector) among the starting points.

At the v-team meeting on 14 October 2026, the group selected Order to Cash as the first repeatable success, with an extension towards an "Order/Request to Process" model rather than a standalone supply scenario. The stock-out management scenario on its own was considered exposed to vendors already installed at customers; it is therefore included here as an extension triggered by the customer request.

| **Reference** | **Status** | **What the reference proves** |
|----|----|----|
| Rexel | In production | Automated order intake from incoming requests |
| Sonepar | Major project | Scaling up in professional distribution |
| Pernod Ricard | First version being deployed | SAP and Copilot context at scale, O2C as priority target |
| L'Oréal | Executive pitch well received | Executive interest, next steps to be confirmed with the ATS |
| Agentic Order to Cash demonstrator (ISD / GBB EMEA) | Reusable asset | Multi-agent architecture, SAP ECC integration, indicative value model |

## 3. Objectives and scope

### 3.1 Objectives

The IP must enable an SE or SSP to present, demonstrate and tailor the scenario for a new customer within a few hours, and an ATS to open the conversation with an executive in one minute. It must reduce request processing time, cut errors and disputes, increase the touchless processing rate and free up time for customer service, order management and operations teams.

### 3.2 In scope

- Multichannel request intake: shared mailbox, attachments (PDF, image, Excel), Teams, form or portal, API.
- Understanding and extraction of information, identification of the requester and their context.
- Business checks: mandatory data, product master data, price and contract, credit, availability.
- Construction of a processing proposal by specialised agents, including scenarios in case of stock-out.
- Human validation in Teams or Outlook based on configurable thresholds.
- Execution in the system of record and reply to the requester.
- Monitoring: dashboard of requests, exceptions and value KPIs.

### 3.3 Out of scope (version 1)

- Replacing the ERP, WMS or a supply chain planning tool.
- Demand planning and long-term network optimisation (the domain of specialised vendors).
- Invoicing, collection and cash matching (handled as Order to Cash extensions in version 2).
- Development of dedicated user interfaces beyond Teams, Outlook and Copilot.

### 3.4 Guiding principles

| **Principle** | **In practice** |
|----|----|
| Generic but customisable | A common core, variants per industry, a contextualisation skill based on the customer's annual report |
| Anchored in the platform | Each step showcases a Microsoft building block: M365, Copilot Studio, Foundry, Fabric, Agent 365 |
| The human decides | AI proposes and explains; high-impact decisions remain subject to validation |
| The system of record stays the master | No reference data is durably duplicated; agents read and write through governed APIs |
| Hybrid deterministic and agentic | Rules and workflows for simple cases, agentic reasoning for exceptions, to keep costs under control |

## 4. Actors and personas

| **Persona** | **Role in the process** | **Main expectations** |
|----|----|----|
| External requester (customer, distributor, store, site) | Sends the request by email, portal or transcribed phone call | Fast, accurate response, with lead time and alternatives |
| Order management / customer service agent | Supervises, validates exceptions, interacts with the customer | Less data entry, prioritised exceptions, clear explanations |
| Credit / finance manager | Approves credit limit overruns | Targeted alerts, visibility on risk |
| Supply / warehouse manager | Approves reallocations and substitutions | Costed scenarios, impact on other orders |
| Sales rep / Key Account Manager | Queries the status of blocked requests and orders | Instant answers in Teams or Copilot |
| IT administrator / agent CoE | Deploys, governs and monitors agents | Inventory, security, costs, traceability |

## 5. Use cases and business variants

| **ID** | **Variant** | **Target industry** | **Trigger** | **Expected outcome** |
|----|----|----|----|----|
| UC1 | Order to Cash: order intake | Retail, CPG, distribution (Rexel, Sonepar, Point P) | Purchase order by email or PDF | Order created in the ERP, acknowledgement sent to the customer |
| UC2 | Stock-out and reallocation | Manufacturing, component distribution (Hager, Legrand, Schneider) | Order line not available in the reference warehouse | Proposal for substitution, inter-warehouse transfer or split delivery, validated by a human |
| UC3 | Service request and route planning | Services, energy, environment (Elis, Suez) | Request for collection, intervention or service | Request qualified, scheduled and confirmed |
| UC4 | Internal request to a central function | Store networks, multi-site organisations | Request from a site to the central purchasing or services function | Request processed, arbitrated and tracked end to end |

UC1 is the MVP and the reference demonstration. UC2 is the extension shown in the same demo (the "wow" moment). UC3 and UC4 are variants carried by the contextualisation skill and validated with the Industry Advisors.

## 6. Target end-to-end process

1. Intake: the request arrives in a shared mailbox, a Teams channel, a portal or via API; it is time-stamped and recorded as a "Request".
2. Qualification: an agent classifies the request (order, change, complaint, service request, off-topic) and filters out irrelevant or malicious content.
3. Extraction: information is extracted from the body and attachments (items, quantities, units, prices, dates, customer references).
4. Identification and context: the requester is matched against the customer master; their history, contract and terms are loaded.
5. Checks: mandatory data, reference-to-description match, contract prices, credit exposure, availability.
6. Processing strategy: the orchestrator calls on specialised agents (substitution, sourcing, discount) and consolidates a single proposal with a confidence level and justification.
7. Human validation: if the proposal falls outside the guardrails (amount, confidence, price variance, reallocation), an approval card is sent in Teams or Outlook; the human approves, edits in natural language or rejects.
8. Execution: the order is created or updated in the system of record.
9. Reply: an email or message is drafted and sent to the requester (confirmation, alternatives, clarification questions).
10. Tracking and monitoring: statuses, exceptions and KPIs feed a dashboard and a conversational assistant.

## 7. Functional requirements

| **ID** | **Requirement** | **Priority** |
|----|----|----|
| FR-01 | Monitor one or more shared mailboxes and Teams channels and create a Request for each incoming message | MVP |
| FR-02 | Read the message body and PDF, image, Excel and Word attachments | MVP |
| FR-03 | Classify the request by type and reject out-of-scope messages with a justification | MVP |
| FR-04 | Extract lines (item, quantity, unit, price, requested date) with a per-field confidence score | MVP |
| FR-05 | Identify the requester from their address and the customer master, with no spoofing possible through the display name | MVP |
| FR-06 | Check mandatory fields and reference-to-description consistency (EAN, supplier reference) | MVP |
| FR-07 | Check prices against the customer's contract price list | MVP |
| FR-08 | Check the customer's credit exposure and credit status | MVP |
| FR-09 | Check availability by item and by site, and compute a realistic delivery date | MVP |
| FR-10 | Propose compatible substitute items when unavailable | MVP |
| FR-11 | Propose reallocation scenarios between warehouses or split delivery, with cost and lead time | MVP (UC2 demo) |
| FR-12 | Flag volume-tier discount opportunities (upsell motion) | V2 |
| FR-13 | Consolidate a single, explained proposal with a confidence level | MVP |
| FR-14 | Submit for human validation based on configurable thresholds, via an adaptive card in Teams or Outlook | MVP |
| FR-15 | Allow the human to modify the proposal in natural language | MVP |
| FR-16 | Create or update the order in the system of record | MVP |
| FR-17 | Draft and send the reply to the requester, including multi-turn clarification questions | MVP |
| FR-18 | Answer sales reps' natural-language questions ("why is this order blocked?") in Teams and Copilot | MVP |
| FR-19 | Log every agent decision and every human validation (who, what, when, why) | MVP |
| FR-20 | Display value KPIs in a dashboard | V2 |
| FR-21 | Handle price- and delivery-related complaints | V2 |
| FR-22 | Support multiple languages (at least French, English, Spanish) | MVP |

## 8. Agent catalogue

| **Agent** | **Role** | **Inputs** | **Outputs** | **Tools and systems** |
|----|----|----|----|----|
| Intake agent | Monitors channels, creates the Request, classifies and filters | Email, Teams message, API call | Typed, time-stamped Request | Exchange / Microsoft Graph, Teams |
| Extraction agent | Reads the message and attachments, structures the lines | Body, attachments | Structured lines with confidence | Azure AI Content Understanding / Document Intelligence, multimodal model |
| Customer context agent | Identifies the customer and loads contract, history, terms | Address, customer reference | Customer profile and context | ERP / CRM via API or MCP |
| Validation agent | Checks mandatory data, contract prices, credit | Lines, customer profile | List of anomalies and variances | ERP (prices, credit), business rules |
| Availability and substitution agent | Checks stock, proposes compatible substitutes | Validated lines | Availability, substitutes | ERP / WMS, product catalogue |
| Sourcing and reallocation agent | Assesses supply sources, costs and lead times | Unfulfilled lines | Reallocation or split-delivery scenarios | ERP / WMS, transport data |
| Discount agent (V2) | Detects relevant discount tiers | Lines, terms | Upsell suggestion | Price grid |
| Orchestrator | Plans, coordinates agents, consolidates the proposal | Agent results | Single explained proposal | Microsoft Foundry Agent Service |
| Execution agent | Creates or updates the order in the system of record | Approved proposal | Order number, status | SAP / D365 / other ERP connector |
| Communication agent | Drafts the reply and clarification questions | Proposal, status | Email or message to the requester | Exchange / Microsoft Graph |
| Business assistant | Answers employees and carries approvals | Natural-language questions | Answers, approval cards | Copilot Studio, Teams, M365 Copilot |

## 9. Human validation and autonomy levels

| **Level** | **Situation** | **Behaviour** |
|----|----|----|
| Autonomous | Complete request, known customer, compliant prices, stock available, amount below threshold | Automatic execution and reply, trace retained |
| Simple validation | Minor price variance, substitution proposed, medium extraction confidence | Approval card to the order management agent |
| Expert validation | Credit limit exceeded, inter-warehouse reallocation, amount above threshold | Approval card to the credit or supply manager |
| Escalation | Ambiguous request, unknown customer, attempt to bypass rules | Handled by a human; the agent prepares the case file |

Thresholds (amount, confidence score, tolerated price variance, number of modified lines) can be configured per customer and per entity. No agent can lift a credit block or change a contractual term on its own.

## 10. Technical architecture

### 10.1 Layered view

| **Layer** | **Role** | **Reference Microsoft services** |
|----|----|----|
| Channels | Receive requests and interact | Exchange Online (shared mailboxes), Microsoft Teams, M365 Copilot, web portal, API |
| Experience and approvals | Business interface, questions, approval cards | Copilot Studio, Adaptive Cards, Teams |
| Agentic orchestration | Reasoning, planning, multi-agent coordination | Microsoft Foundry Agent Service, Microsoft Agent Framework, Azure OpenAI models |
| Document understanding | Reliable multimodal extraction | Azure AI Content Understanding, Azure AI Document Intelligence |
| Integration | Read from and write to systems of record | Azure API Management, MCP servers, Logic Apps / Power Automate, SAP connectors (OData, ERP), Dataverse |
| Data and state | Request state, decision log, analytics | Dataverse or Azure Cosmos DB (state), Microsoft Fabric / OneLake (KPIs), Power BI |
| Security and governance | Agent identity, data protection, control | Microsoft Entra Agent ID, Agent 365, Microsoft Purview, Microsoft Defender, Azure AI Content Safety (Prompt Shields) |
| Observability and quality | Traces, evaluations, costs | Foundry tracing and evaluations, Azure Monitor / Application Insights |

### 10.2 Sequenced technical flow

1. A message arrives in the shared mailbox; a trigger (Microsoft Graph notification or Logic App) creates a Request and calls the Foundry orchestrator.
2. The intake agent applies a relevance filter and Prompt Shields to the incoming content.
3. The extraction agent processes attachments with Content Understanding and returns structured JSON with confidence scores.
4. The orchestrator calls the customer context agent, which queries the ERP via API Management or an MCP server exposing read-only tools.
5. The validation, availability and sourcing agents run in parallel; the orchestrator consolidates a proposal.
6. If a guardrail is crossed, the orchestrator posts an approval card through the Copilot Studio agent in Teams; the human response is sent back to the orchestrator.
7. The execution agent writes to the ERP through a write tool, under the agent's identity and with minimal permissions.
8. The communication agent sends the reply to the requester; the Request moves to processed status.
9. Every step is traced (Foundry, Application Insights) and business events feed Fabric for the dashboard.

### 10.3 Deployment variants

| **Customer context** | **Recommended option** |
|----|----|
| Large SAP ECC or S/4HANA account | Foundry orchestration, SAP OData connector via API Management, Copilot Studio approvals |
| Dynamics 365 Business Central customer | Start from the native Business Central Sales Order Agent, enriched with the stock-out and monitoring extensions |
| Dynamics 365 Finance & Operations customer | Integration through Dataverse and data entities, Foundry orchestration |
| Customer with Salesforce or ServiceNow as front end | MCP tools to the CRM or ITSM, delegated identity (on-behalf-of) via API Management |
| Demo and POC | Simulated data in Dataverse or Azure SQL, ERP simulated by API, same orchestration |

## 11. Reference data model

| **Object** | **Main attributes** |
|----|----|
| Request | Identifier, channel, timestamp, requester, type, status, priority, autonomy level applied |
| Request line | Requested item, selected item, quantity, unit, requested price, contract price, requested date, confidence |
| Anomaly | Type (price, credit, stock, missing data), severity, originating agent, resolution |
| Proposal | Selected scenario, alternatives, cost, lead time, justification, confidence |
| Decision | Decision maker (agent or human), action, timestamp, comment |
| Outcome | Reference in the system of record, message sent, total processing time |

## 12. Non-functional requirements

| **Area** | **Requirement** |
|----|----|
| Performance | Time from receipt to order booking under 7 minutes for a standard case (baseline: about 30 minutes for manual processing in the indicative model) |
| Quality | Extraction accuracy above 95% on critical fields, measured against an evaluation dataset |
| Availability | Continuous processing, automatic resumption of pending requests after an incident |
| Cost | Hybrid routing: deterministic rules for simple cases, agentic reasoning reserved for exceptions; cost tracked per request |
| Security | Dedicated identity for each agent, least privilege, no plain-text keys, full logging |
| Compliance | Personal data processed in line with GDPR, Purview labelling of customer and payment data, data residency in the customer's region |
| Reversibility | Configuration (thresholds, rules, prompts) versioned and exportable; no dependency on duplicated data |
| Multilingual | At least French, English and Spanish for extraction and replies |

## 13. Agent security and governance

Each agent has its own Microsoft Entra Agent ID identity and permissions limited to its tools: read agents have no write rights in the ERP, and only the execution agent can create an order, and only after passing the guardrails. Calls to third-party systems go through Azure API Management, which handles authentication, quotas and, where applicable, propagation of the user's identity (on-behalf-of).

Incoming content is treated as untrusted: Prompt Shields detects injection attempts (for example an email asking to ignore the credit policy), and sensitive decisions require human validation. Agent 365 provides the inventory of agents, their owners, their compliance and their lifecycle; Purview protects customer and payment data; Defender monitors abnormal behaviour.

## 14. Indicators and value model

### 14.1 Success indicators

| **Indicator** | **Definition** | **Direction** |
|----|----|----|
| Touchless processing rate | Requests processed with no human action / total | Up |
| Processing time | From receipt to booking in the ERP | Down |
| Blocked orders | Number and value of pending orders | Down |
| Data entry errors and price complaints | Number and amount of disputes related to order intake | Down |
| Service level | Lines delivered in full and on time | Up |
| DSO | Average collection period, indirect effect of fewer disputes | Down |
| Requests processed per FTE | Productivity of order management and customer service teams | Up |
| Escalation rate | Requests requiring human takeover / total | Monitor |

### 14.2 Indicative value model

The Agentic Order to Cash demonstrator offers an indicative, experience-based model for a company with €10bn in revenue. These figures are orders of magnitude to be recalculated for each customer with the contextualisation skill, then validated with the Industry Advisor.

| **Lever** | **Baseline** | **Assumption** | **Indicative gain** |
|----|----|----|----|
| Order intake team time | 100 FTE, 192,000 hours, €4M | -40% | 76,800 hours, €1.6M |
| Order processing time | 30 minutes | Under 7 minutes | About 23 minutes per order |
| Price-related complaints | €150M in annual complaints | -50% | €75M in complaints avoided, effect on DSO |

For a given customer, the value is rebuilt from four data points that are public or easy to obtain: annual request volume, average manual processing time, fully loaded hourly cost of the teams, and the amount of disputes or credit notes related to order intake. The effect on working capital is calculated as the DSO gain multiplied by daily revenue.

## 15. Repeatable Success IP packaging

| **Deliverable** | **Content** | **Audience** | **Status** |
|----|----|----|----|
| Short pitch (about 1 minute) | Executive message and demo video | ATU, SSP, CxO meetings | To be produced |
| Repeatable Success deck | 5-question framework: quantified impact, problem and demo, who has done it, how to start, value for Microsoft | SE, SSP, ATS | To be produced from the v-team template |
| Reference demonstration | UC1 + UC2 scenario, simulated data, 12-minute script | SE, SSP | To be built |
| Technical repository | Agent code, infrastructure as code, data and evaluation sets, deployment guide | SE, CSA, partners | To be built |
| Contextualisation skill | Generates the customer version from the annual report, Work IQ and existing systems | SE, ATS | To be built, modelled on the ID Propagation skill |
| Reference sheet | Rexel, Sonepar, Pernod Ricard, L'Oréal, with what can be cited | All | To be validated with the account teams |
| POC transition guide | Prerequisites, typical schedule, Microsoft, partner and customer roles | SE, CSA, partners | To be produced |

## 16. Reference demonstration

The scenario features a fictitious distributor (Contoso Distribution) that receives, on a Monday morning, a two-page PDF order from an electrical installer.

1. The order arrives in the order management mailbox; the intake agent qualifies it and the extraction agent structures 38 lines in a few seconds.
2. The validation agent detects two price variances against the contract and an obsolete reference.
3. The availability agent finds that 1,000 components are not available in the nearby warehouse.
4. The sourcing agent proposes three scenarios: transfer 500 parts from a second warehouse, deliver in two shipments, or substitute an equivalent reference.
5. The order management agent receives a card in Teams, asks in natural language "prefer a single delivery even if it arrives a day later", then approves.
6. The order is created in the simulated ERP and the customer receives a confirmation email explaining the adjustments.
7. A sales rep asks Copilot "which orders over €100k are blocked and why?".
8. The demo ends with Agent 365 (agent inventory and governance) and the KPI dashboard.

## 17. Delivery plan

| **Phase** | **Indicative timing** | **Content** | **Milestone** |
|----|----|----|----|
| 0\. Scoping | December 2026 | Validation of the name, scope and this document at the v-team review | Review on 16 December |
| 1\. Demo MVP | January 2027 | UC1 agents, UC2 extension, Teams approvals, simulated ERP | Recorded internal demo |
| 2\. Packaging | January to February 2027 | Deck, short pitch, video, reference sheet, repository | Dry run with Gilles and an ATS |
| 3\. Rollout | February to March 2027 | RCG day, industry meetings, ATS and SE pairs | First customer meetings |
| 4\. Extensions | From spring 2027 | Contextualisation skill, UC3 and UC4 variants, invoicing and disputes | Reuse beyond RCG |

The first target accounts mentioned in the v-team for rollout beyond retail are Hager, Legrand, Schneider Electric and Saint-Gobain (Point P), together with the ATSs and SSPs of these accounts.

## 18. Risks and mitigations

| **Risk** | **Effect** | **Mitigation** |
|----|----|----|
| Quality of reference data (prices, customers, stock) | Wrong decisions by agents | Consistency checks, confidence score, human escalation |
| Agent error or hallucination | Wrong action on a major order | Deterministic business rules, guardrails, human validation above thresholds |
| Team adoption | Technically sound tool that is little used | Everything in Teams and Outlook, no new application |
| Agent sprawl | Loss of visibility and control | Inventory and lifecycle in Agent 365, named owners |
| Running cost | Cost per request too high at high volume | Hybrid routing, models suited to each task, cost tracking |
| Prompt injection via incoming emails | Rules bypassed | Prompt Shields, incoming content treated as untrusted, separation of read and write |
| Confusion with supply chain vendors | "We already have Blue Yonder" objection | Positioning on request intake and execution, complementing existing tools |
| ROI not demonstrated | No move to POC | Value quantified per customer with the skill and the Industry Advisor |

## 19. Open questions

- Validation of the name "Request to Process" with an Order to Cash subtitle, to be confirmed with Gilles du Crest.
- References that can be cited by name: approval to be obtained from the Rexel, Sonepar, Pernod Ricard and L'Oréal account teams.
- Choice of demo ERP: simulated SAP, Business Central or both.
- Reuse of the existing Agentic Order to Cash demonstrator (code, video) and sharing conditions.
- Technical owner of the repository and of keeping the demo operational.
- Industry Advisors to engage to validate the value model in RCG and Manufacturing.

## Appendix: internal sources

- v-Team Repeatable Success scoping note (September 2026).
- v-Team Repeatable Success meeting of 14 October 2026: choice of Order to Cash and Order/Request to Process extension.
- v-Team Repeatable Success meeting of 30 September 2026 and facilitator recaps.
- "Agentic AI Powered Order to Cash" demonstrator (ISD and Global Black Belt EMEA teams, 2025).
- "LEAP O2C Agent Factory" working document (July 2026).
- Microsoft Learn documentation for the Dynamics 365 Business Central Sales Order Agent.
