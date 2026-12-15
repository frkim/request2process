# Request to Process

**Functional specification for a Repeatable Success IP**

*From Order to Cash to any business request: receive, understand and process a request end to end with a team of governed agents.*

| **Item** | **Value** |
|----|----|
| Document | Functional specification: what the IP does, for whom, with which rules and how success is measured |
| Companion documents | Request to Process: technical specification and reference architecture (v0.7); Request to Process: implementation plan for agentic development (v0.7) |
| Version | 0.7 (draft for v-team review) |
| Changes in 0.7 | Document restructured: technical architecture, data model and security moved to the technical specification; requirements grouped by area with acceptance criteria; business rules catalogue; functional description of the control tower; demonstrator requirements; traceability matrix |
| Earlier changes | 0.2 Microsoft Foundry instead of Copilot Studio, control tower; 0.3 simulated third-party estate and A2A partner agents; 0.4 seven axes of variation; 0.5 AI Gateway instead of API Management; 0.6 use-case portfolio |
| Date | 15 December 2026 |
| Author | François-Xavier Kim, Sr Solution Engineer Cloud & AI |
| Sponsor | v-Team Repeatable Success (Gilles du Crest) |
| Starting segment | Professional distribution and manufacturing (business-to-business), Order to Cash |
| Status | To be presented at the v-team review on 16 December 2026 |

> **How to use this document.** This document says *what* the IP must do; the technical specification says *how* it is built; the implementation plan turns both into an ordered backlog for agentic software development. Identifiers are stable and are referenced from code, tests and backlog items: use cases (UC), functional requirements (FR), business rules (BR), non-functional requirements (NFR) and demo scenarios (S). "Must" marks a mandatory behaviour, "should" a recommended one. Figures marked as illustrative or indicative are planning assumptions, not commitments. Terms are defined in the glossary of the technical specification (Appendix A).

## Contents

- [1. Summary](#1-summary)
- [2. Background and origin](#2-background-and-origin)
- [3. Objectives and scope](#3-objectives-and-scope)
  - [3.1 Objectives](#31-objectives)
  - [3.2 In scope](#32-in-scope)
  - [3.3 Out of scope (version 1)](#33-out-of-scope-version-1)
  - [3.4 Guiding principles](#34-guiding-principles)
  - [3.5 Assumptions and constraints](#35-assumptions-and-constraints)
- [4. Actors and personas](#4-actors-and-personas)
- [5. Use cases and business variants](#5-use-cases-and-business-variants)
  - [5.1 Group A: Order to Cash customer service (core of the IP)](#51-group-a-order-to-cash-customer-service-core-of-the-ip)
  - [5.2 Group B: proofs of reuse](#52-group-b-proofs-of-reuse)
  - [5.3 Coverage and phasing](#53-coverage-and-phasing)
  - [5.4 Target segments](#54-target-segments)
  - [5.5 How the IP adapts to each customer type](#55-how-the-ip-adapts-to-each-customer-type)
- [6. Target end-to-end process](#6-target-end-to-end-process)
  - [6.1 Generic process](#61-generic-process)
  - [6.2 Variations by process pattern](#62-variations-by-process-pattern)
  - [6.3 Clarifications, duplicates and exceptions](#63-clarifications-duplicates-and-exceptions)
- [7. Functional requirements](#7-functional-requirements)
  - [7.1 Intake and qualification](#71-intake-and-qualification)
  - [7.2 Understanding and requester context](#72-understanding-and-requester-context)
  - [7.3 Checks and proposal](#73-checks-and-proposal)
  - [7.4 Human validation](#74-human-validation)
  - [7.5 Execution and reply](#75-execution-and-reply)
  - [7.6 Post-order and other use cases](#76-post-order-and-other-use-cases)
  - [7.7 Business assistant and control tower](#77-business-assistant-and-control-tower)
  - [7.8 Configuration, autonomy and audit](#78-configuration-autonomy-and-audit)
  - [7.9 Demonstrator](#79-demonstrator)
  - [7.10 Acceptance criteria for MVP requirements](#710-acceptance-criteria-for-mvp-requirements)
- [8. Business rules and autonomy](#8-business-rules-and-autonomy)
  - [8.1 Autonomy levels](#81-autonomy-levels)
  - [8.2 Business rules of the Order to Cash reference pack](#82-business-rules-of-the-order-to-cash-reference-pack)
- [9. Agent catalogue](#9-agent-catalogue)
- [10. Control tower](#10-control-tower)
  - [10.1 Views](#101-views)
  - [10.2 Roles and permissions](#102-roles-and-permissions)
  - [10.3 Alerts](#103-alerts)
  - [10.4 Experience requirements](#104-experience-requirements)
- [11. Information model (business view)](#11-information-model-business-view)
- [12. Non-functional requirements](#12-non-functional-requirements)
- [13. Demonstrator](#13-demonstrator)
  - [13.1 Simulated third-party estate](#131-simulated-third-party-estate)
  - [13.2 Demo scenarios](#132-demo-scenarios)
  - [13.3 Reference demonstration script](#133-reference-demonstration-script)
- [14. Indicators and value model](#14-indicators-and-value-model)
  - [14.1 Success indicators](#141-success-indicators)
  - [14.2 Indicative value model](#142-indicative-value-model)
- [15. Repeatable Success IP packaging](#15-repeatable-success-ip-packaging)
- [16. Delivery plan](#16-delivery-plan)
- [17. Risks and mitigations](#17-risks-and-mitigations)
- [18. Open questions](#18-open-questions)
- [Appendix A: traceability](#appendix-a-traceability)
- [Appendix B: internal sources](#appendix-b-internal-sources)

## 1. Summary

Request to Process is an accelerator that turns the handling of an incoming request (order, replenishment request, service request, complaint) into an end-to-end agentic flow. The request arrives by email, attachment, Teams or portal; a team of specialised agents understands it, checks it, builds a processing proposal, has it validated by a human when needed, then executes it in the customer's system of record (ERP, CRM, ITSM) and replies to the requester.

The core of the IP is the Order to Cash scenario, already in production or being deployed at several customers (see the references in section 2). The IP generalises this core into a reusable "Request to Process" model for other industries and includes, as an extension, stock-out management: when a request cannot be fulfilled, a workflow proposes scenarios (substitution, reallocation between warehouses, split delivery) for a human to decide on.

The architectural principle is simple and differentiating: the system of record remains the source of truth, agents become the system of execution, and employees become the supervisors of decisions. Entering through the customer request (email, Teams) positions Microsoft where the incumbent supply chain vendors are not.

## 2. Background and origin

The Repeatable Success v-team aims to turn isolated wins into packaged accelerators that are reusable and easy to push, using a common framework: quantified impact, problem and demo, proof of reuse, next step, value for Microsoft. The scoping note lists Order2Cash (RCG sector) among the starting points.

At the v-team meeting on 14 October 2026, the group selected Order to Cash as the first repeatable success, with an extension towards an "Order/Request to Process" model rather than a standalone supply scenario. The stock-out management scenario on its own was considered exposed to vendors already installed at customers; it is therefore included here as an extension triggered by the customer request.

| **Reference** | **Status** | **What the reference proves** |
|----|----|----|
| Customer#1 | In production | Automated order intake from incoming requests |
| Customer#2 | Major project | Scaling up in professional distribution |
| Customer#3 | First version being deployed | SAP and Copilot context at scale, O2C as priority target |
| Customer#4 | Executive pitch well received | Executive interest, next steps to be confirmed with the ATS |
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
- Post-order requests from the same customers: order changes and cancellations, status and delivery date queries, delivery claims and invoice disputes (section 5).
- Collaboration with external partner agents (supplier, carrier) through the A2A protocol.
- Monitoring: control tower web application showing, in real time, the status, steps and lines of every request, exceptions and value KPIs.

### 3.3 Out of scope (version 1)

- Replacing the ERP, WMS or a supply chain planning tool.
- Demand planning and long-term network optimisation (the domain of specialised vendors).
- Invoicing, collection and cash matching (invoice disputes are covered by UC4; the other steps remain Order to Cash extensions for later versions).
- Route optimisation and field workforce planning (left to field service tools; UC6 books slots through them).
- Consumer (B2C) customer service.
- Development of dedicated user interfaces beyond Teams, Outlook, Copilot and the control tower web application.

### 3.4 Guiding principles

| **Principle** | **In practice** |
|----|----|
| Generic but customisable | A common core configured through a customer profile along seven axes of variation; sector presets supply defaults, and a contextualisation skill pre-fills the profile from the customer's annual report |
| Anchored in the platform | Each step showcases a Microsoft building block: Microsoft 365, Microsoft Foundry, AI Gateway, Agent 365, and Microsoft Fabric for analytics in production deployments |
| The human decides | AI proposes and explains; high-impact decisions remain subject to validation |
| The system of record stays the master | No reference data is durably duplicated; agents read and write through governed APIs |
| Hybrid deterministic and agentic | Rules and workflows for simple cases, agentic reasoning for exceptions, to keep costs under control |

### 3.5 Assumptions and constraints

| **ID** | **Assumption or constraint** | **Consequence if it does not hold** |
|----|----|----|
| A-01 | The MVP is a demonstrator: every third-party system is simulated and no customer data is used | A customer pilot needs real adapters, a data protection assessment and the customer's security review |
| A-02 | A Microsoft 365 tenant with a shared mailbox, Teams and permission to install a custom Teams app is available for the demonstrator | Intake and approvals must be shown through the control tower only |
| A-03 | An Azure subscription with access to Microsoft Foundry, the required models and AI Gateway is available in a European region | Model or region substitutions, documented in the deployment settings |
| A-04 | Some platform features used by the design may be in preview at build time (A2A in Microsoft Foundry, AI Gateway integration, Entra Agent ID) | The fallbacks described in the technical specification apply (MCP instead of A2A, direct calls, managed identities) |
| A-05 | Business rules and thresholds in this document are illustrative defaults for the Order to Cash reference pack | They are replaced by the customer's values in its policy files |
| A-06 | Replies to requesters are sent in the language of the request when it is supported, otherwise in the default language of the entity | None |

## 4. Actors and personas

| **Persona** | **Role in the process** | **Main expectations** | **Control tower role** |
|----|----|----|----|
| External requester (customer, distributor, store, site) | Sends the request by email, portal or transcribed phone call | Fast, accurate response, with lead time and alternatives | None (external) |
| Order management / customer service agent | Supervises, validates exceptions, interacts with the customer | Less data entry, prioritised exceptions, clear explanations | Operator, approver |
| Credit / finance manager | Approves credit limit overruns | Targeted alerts, visibility on risk | Approver |
| Supply / warehouse manager | Approves reallocations and substitutions | Costed scenarios, impact on other orders | Approver |
| Sales rep / Key Account Manager | Queries the status of blocked requests and orders | Instant answers in Teams or Copilot | Viewer |
| IT administrator / agent CoE | Deploys, governs and monitors agents | Inventory, security, costs, traceability | Administrator |
| Supplier (UC5) | Confirms purchase orders, announces delays, by email or through its own agent | Clear questions, fewer follow-up calls | None (external) |
| Workstream owner (business process owner) | Owns the rules, thresholds and autonomy of a workstream | Control over autonomy, measured value | Workstream owner |
| Internal control and audit | Checks that decisions follow the rules | Complete, exportable audit trail | Auditor |
| Operations supervisor (control tower) | Follows every request in real time, unblocks exceptions, reassigns and retries | Consolidated view, step-by-step detail, SLA alerts, one-click actions | Operator (overview and alerts) |

## 5. Use cases and business variants

The use cases form a portfolio rather than a list of industries. Group A goes deep into Order to Cash customer service: the same customers, mailbox, systems and agents handle every request a customer sends about an order, from the first purchase order to a dispute on the invoice. Group B proves reuse: each use case brings the same core to another domain and covers a process pattern or requester type that group A does not. Each use case has a defined trigger, end point, default autonomy level and measures.

### 5.1 Group A: Order to Cash customer service (core of the IP)

| **ID** | **Use case** | **Process pattern** | **Trigger** | **End point** | **Default autonomy** | **Main measures** | **Phase** |
|----|----|----|----|----|----|----|----|
| UC1 | New order intake | Fulfil | Purchase order by email, PDF, spreadsheet or EDI | Order created in the ERP, confirmation sent with committed dates | Human-on-the-loop below thresholds | Touchless rate, time to confirm | MVP |
| UC1-X | Stock-out resolution (exception branch of UC1) | Fulfil, then approve | Order line that cannot be served from the nearest site | Substitution, inter-site transfer or split delivery approved by a human and booked; supplier and carrier consulted through A2A | Human-in-the-loop | Lines saved, fill rate | MVP (reference demo) |
| UC2 | Order change or cancellation | Fulfil, with approval when the order is in progress | Email asking to change a quantity, date or address, or to cancel | Order updated when still possible (checked against ERP and warehouse status), otherwise options proposed to the customer | Human-on-the-loop; approval once picking has started | Change handling time, errors avoided | V1 |
| UC3 | Order status and delivery date query | Inform | Customer email ("where is my order?") or sales rep question in Teams or Copilot | Grounded answer with order, shipment and carrier status; no write in any system | Autonomous | Share of queries answered without a human, response time | MVP |
| UC4 | Delivery claim or invoice dispute | Investigate | Damaged or missing goods, price disagreement on an invoice | Evidence gathered (order, proof of delivery from the carrier, invoice, contract price), credit note proposed, approved and booked | Human-in-the-loop | Resolution time, disputed amount released | V1 |

UC3 is the safest path to autonomy: it reads and never writes, so a customer can make it autonomous in the first weeks and build trust before UC1 is. UC4 brings the "Cash" back into Order to Cash: disputes delay payment, which makes the use case relevant to finance leaders and links it to the DSO indicator. UC1-X stays an exception branch of UC1, triggered by the customer request, which keeps the IP on request handling rather than on supply chain planning.

### 5.2 Group B: proofs of reuse

| **ID** | **Use case** | **Process pattern** | **Requester** | **Trigger** | **End point** | **Phase** | **Why it is in the portfolio** |
|----|----|----|----|----|----|----|----|
| UC5 | Supplier confirmation and delay handling (buy side) | Investigate, then fulfil | Supplier, by email or through its agent (A2A) | Order acknowledgement with a new date or quantity | Purchase order updated, impacted customer orders identified, proactive messages drafted for approval | V2 | Mirror image of Order to Cash at the same manufacturing and distribution accounts; handles shortages from the request side and uses the dates from existing planning tools instead of competing with them |
| UC6 | Service request and scheduling | Schedule | Business customer or site | Request for an intervention, collection or maintenance | Request qualified, eligibility and contract checked, slot booked in the customer's field service or service desk system, confirmation sent | V2 | Shows the schedule pattern; slot booking relies on the customer's field service tool, with no route optimisation claim |
| UC7 | Internal approval request | Approve | Employee | Purchase, access or policy exception request | Request routed by policy, approved and fulfilled in the relevant system | Optional | Shows the approve pattern and the employee requester, for accounts where shared services are the entry point |

### 5.3 Coverage and phasing

| | **UC1** | **UC1-X** | **UC2** | **UC3** | **UC4** | **UC5** | **UC6** | **UC7** |
|----|----|----|----|----|----|----|----|----|
| Process pattern | Fulfil | Fulfil, approve | Fulfil | Inform | Investigate | Investigate | Schedule | Approve |
| Requester | Customer | Customer | Customer | Customer, sales rep | Customer | Supplier | Customer, site | Employee |
| Target autonomy | Human-on-the-loop | Human-in-the-loop | Mixed | Autonomous | Human-in-the-loop | Human-on-the-loop | Human-on-the-loop | Assist or human-in-the-loop |
| Demo scenarios (section 13.2) | S1, S2, S4 | S3 | S10 | S8 | S9 | S11 | S7 | None yet |
| Phase | MVP | MVP | V1 | MVP | V1 | V2 | V2 | Optional |

- **MVP: UC1, UC1-X and UC3.** The intake, the "wow" moment and one autonomous quick win, with no system to simulate beyond those already planned.
- **V1: UC2 and UC4.** They reuse the same agents and simulated systems; UC4 adds invoice data and proof of delivery from the carrier agent.
- **V2: UC5 and UC6.** The proofs of reuse: UC5 reuses the supplier agent of the simulated estate, UC6 the simulated service desk.
- **UC7 on demand.**

This phasing is a proposal, to be confirmed by measuring the mix of incoming requests (new orders, changes, status queries, claims) on a sample of a customer mailbox.

### 5.4 Target segments

| **Segment** | **Typical requests** | **Most relevant use cases** |
|----|----|----|
| Professional distribution (electrical, building materials, industrial supplies) | High volumes of multi-line orders by email and PDF, frequent changes and status queries | UC1, UC2, UC3, UC4 |
| Electrical and industrial equipment manufacturers | Orders from distributors, component stock-outs, supplier delays | UC1, UC1-X, UC5 |
| Consumer goods and beverages (sales to retailers and wholesalers) | Orders and changes from trade customers, delivery claims | UC1, UC2, UC4 |
| Services, utilities and environment | Intervention and collection requests | UC6, UC3 |
| Multi-site organisations | Internal requests to central functions | UC7 |

The IP focuses on business-to-business requests that arrive with documents, have many lines and require writes in the ERP. Consumer customer service is out of scope: it is a crowded market already served by contact centre tools. Named target accounts are kept in the delivery plan (section 16), not in the use case definitions.

### 5.5 How the IP adapts to each customer type

The platform is configured along seven axes of variation rather than by sector. Each axis answers one discovery question, and the answers form a versioned customer profile. Sector presets supply default values, and scope (group, entity, site), locale and deployment profile apply across all axes. The technical specification (section 3) gives the full model and three illustrative profiles.

| **Axis** | **Discovery question** | **Examples** |
|----|----|----|
| Process pattern | How does a request of this kind get resolved? | Fulfil, approve, investigate, schedule, inform |
| Business domain | Which process are we automating? | Order to Cash, Procure to Pay, field service, claims, HR, IT, citizen services |
| Requester type and trust | Who sends the request? | Employee, business customer, consumer, supplier, citizen, partner agent |
| Intake channel and format | How does the request arrive? | API, EDI, portal form, PDF, spreadsheet, email, chat, voice |
| Autonomy level | What may the agents decide without a human? | Assist, human-in-the-loop, human-on-the-loop, autonomous |
| Compliance regime | Which rules apply to this data and these decisions? | GDPR baseline, health data hosting, public-sector sovereignty, EU AI Act obligations |
| System landscape and integration readiness | Which systems hold the truth, and how can we reach them? | SAP, Dynamics 365, Salesforce, ServiceNow, simulated; API, file, screen-only |

## 6. Target end-to-end process

### 6.1 Generic process

1. Intake: the request arrives in a shared mailbox, a Teams channel, a portal or via API; it is time-stamped and recorded as a "Request".
2. Qualification: an agent classifies the request (new order, change or cancellation, status query, claim or dispute, supplier confirmation, service request, off-topic) and filters out irrelevant or malicious content.
3. Extraction: information is extracted from the body and attachments (items, quantities, units, prices, dates, customer references).
4. Identification and context: the requester is matched against the customer master; their history, contract and terms are loaded.
5. Checks: mandatory data, reference-to-description match, contract prices, credit exposure, availability.
6. Processing strategy: the orchestrator calls on specialised agents (substitution, sourcing, discount) and consolidates a single proposal with a confidence level and justification.
7. Human validation: if the proposal falls outside the guardrails (amount, confidence, price variance, reallocation), an approval card is sent in Teams or Outlook; the human approves, edits in natural language or rejects.
8. Execution: the action is carried out in the system of record (order created or changed, credit note booked, purchase order updated, slot booked); a status query ends with the reply and no write.
9. Reply: an email or message is drafted and sent to the requester (confirmation, alternatives, clarification questions).
10. Tracking and monitoring: statuses, steps, exceptions and KPIs feed the control tower web application and the conversational assistant in real time.

### 6.2 Variations by process pattern

The steps above describe the fulfil pattern. Other process patterns use the same steps with a different path.

| **Pattern** | **Use cases** | **Difference from the generic process** |
|----|----|----|
| Fulfil | UC1, UC1-X, UC2 | Generic process; specialist agents depend on the request type (availability, sourcing, order change) |
| Inform | UC3 | Steps 5 to 8 are replaced by a grounded lookup; no proposal, no approval, no write in any system |
| Investigate | UC4, UC5 | Step 5 gathers evidence (documents, proof of delivery, invoice, impacted orders); the proposal is a resolution (credit note, rejection with justification, purchase order update) |
| Schedule | UC6 | Step 6 checks eligibility and contract, then reserves a slot in the field service or service desk system |
| Approve | UC7 | Step 7 is mandatory whatever the thresholds; execution follows the approval |

### 6.3 Clarifications, duplicates and exceptions

- **Missing or ambiguous information.** The communication agent asks the requester a precise question in the requester's language. The request waits in the "awaiting requester" state; when the answer arrives in the same thread, processing resumes from extraction. Without an answer after a configurable delay (illustrative default: two working days, with one reminder), the request is closed with a message to the requester and an alert to the operator.
- **Duplicates.** A message already received (same thread and same content) is linked to the existing request and is not processed twice. A new message in the thread of an open request is attached to that request.
- **Unknown or unverified requester.** The request is escalated to a human with the extracted data already prepared; no data from the system of record is disclosed to an unverified requester.
- **Technical failure.** The request resumes from its last completed step after the failure is resolved; operators can retry or cancel it from the control tower.

## 7. Functional requirements

Requirements are grouped by area. Identifiers are stable: numbers are never reused, and a requirement that changes keeps its identifier. Priorities: MVP (reference demonstrator), V1 (post-order extensions), V2 (proofs of reuse), Optional.

### 7.1 Intake and qualification

| **ID** | **Requirement** | **Use cases** | **Priority** |
|----|----|----|----|
| FR-01 | Monitor one or more shared mailboxes and Teams channels and create a Request for each incoming message | All | MVP |
| FR-02 | Read the message body and PDF, image, Excel and Word attachments | All | MVP |
| FR-03 | Classify the request by type (new order, change or cancellation, status query, claim or dispute, supplier confirmation, service request, off-topic) and reject out-of-scope messages with a justification | All | MVP |
| FR-22 | Support French, English and Spanish for extraction and replies | All | MVP |
| FR-35 | Detect duplicates (same thread and content) and link follow-up messages to the open request of the same thread | All | MVP |
| FR-36 | Treat incoming content as untrusted: screen it for injection attempts and malicious attachments, and escalate instead of processing when a threat is detected | All | MVP |

### 7.2 Understanding and requester context

| **ID** | **Requirement** | **Use cases** | **Priority** |
|----|----|----|----|
| FR-04 | Extract lines (item, quantity, unit, price, requested date, references) with a per-field confidence score | UC1, UC2, UC4 | MVP |
| FR-05 | Identify the requester from the verified sender address and the customer or supplier master, with no spoofing possible through the display name | All | MVP |
| FR-28 | Apply requester-type rules (identity checks, tone, disclosure, service levels) and a compliance profile whose limits more specific scopes can tighten but not loosen | All | MVP |

### 7.3 Checks and proposal

| **ID** | **Requirement** | **Use cases** | **Priority** |
|----|----|----|----|
| FR-06 | Check mandatory fields and reference-to-description consistency (EAN, supplier reference) | UC1, UC2 | MVP |
| FR-07 | Check prices against the customer's contract price list | UC1, UC4 | MVP |
| FR-08 | Check the customer's credit exposure and credit status | UC1 | MVP |
| FR-09 | Check availability by item and by site, and compute a realistic delivery date | UC1, UC2 | MVP |
| FR-10 | Propose compatible substitute items when unavailable | UC1 | MVP |
| FR-11 | Propose reallocation scenarios between warehouses or split delivery, with cost and lead time | UC1-X | MVP |
| FR-12 | Flag volume-tier discount opportunities (upsell motion) | UC1 | V2 |
| FR-13 | Consolidate a single, explained proposal with a confidence level and the alternatives considered | UC1, UC1-X, UC2, UC4, UC5 | MVP |
| FR-41 | Consult external partner agents (supplier quote, carrier options and booking) through A2A, with an equivalent MCP route when A2A is not available | UC1-X, UC5 | MVP |

### 7.4 Human validation

| **ID** | **Requirement** | **Use cases** | **Priority** |
|----|----|----|----|
| FR-14 | Submit for human validation based on configurable thresholds, via an Adaptive Card in Teams or Outlook | UC1, UC1-X, UC2, UC4, UC5, UC7 | MVP |
| FR-15 | Allow the human to modify the proposal in natural language before approving | Same as FR-14 | MVP |
| FR-37 | Remind the approver when the approval service level is at risk and escalate to the backup approver group when it is breached | Same as FR-14 | MVP |

### 7.5 Execution and reply

| **ID** | **Requirement** | **Use cases** | **Priority** |
|----|----|----|----|
| FR-16 | Create or update the order (or the record the use case requires) in the system of record, only after the proposal is approved or within autonomous limits | UC1, UC1-X, UC2, UC4, UC5, UC6 | MVP |
| FR-17 | Draft and send the reply to the requester, including multi-turn clarification questions | All | MVP |
| FR-38 | Wait for the requester's answer to a clarification, send one reminder and close the request after a configurable delay | All | MVP |

### 7.6 Post-order and other use cases

| **ID** | **Requirement** | **Use cases** | **Priority** |
|----|----|----|----|
| FR-31 | Answer customers' status and delivery date questions autonomously from order, shipment and carrier data, with no write in any system | UC3 | MVP |
| FR-30 | Handle order changes and cancellations: check whether the change is still possible against ERP and warehouse status, update the order or propose options | UC2 | V1 |
| FR-21 | Handle delivery claims and invoice disputes: gather evidence (order, proof of delivery, invoice, contract price) and propose a credit note for approval | UC4 | V1 |
| FR-32 | Process supplier order acknowledgements: update the purchase order, identify impacted customer orders and draft proactive messages for approval | UC5 | V2 |
| FR-33 | Qualify service requests, check eligibility and contract, and book a slot in the field service or service desk system | UC6 | V2 |
| FR-34 | Route internal approval requests by policy and fulfil them once approved | UC7 | Optional |

### 7.7 Business assistant and control tower

| **ID** | **Requirement** | **Use cases** | **Priority** |
|----|----|----|----|
| FR-18 | Answer employees' natural-language questions ("why is this order blocked?") in Teams and Microsoft 365 Copilot, within their access rights | All | MVP |
| FR-23 | Provide a control tower web application listing every request with its real-time status, filterable by workstream, entity, channel, requester type, process pattern, status, autonomy level and age | All | MVP |
| FR-24 | Show, for each request, the step-by-step timeline (agent, start and end, outcome, confidence, anomalies, decision) and the status of each line | All | MVP |
| FR-25 | Let authorised users act from the control tower (approve, edit, reject, retry, reassign, cancel, comment), with every action logged | All | MVP |
| FR-26 | Raise alerts on SLA breaches, blocked requests and agent errors | All | MVP |
| FR-20 | Display operational KPI tiles in the control tower: touchless rate, median processing time, blocked requests, escalation rate | All | MVP |
| FR-44 | Report value delivered (hours saved, disputes avoided, working capital effect) from the value model of section 14 | All | V2 |

### 7.8 Configuration, autonomy and audit

| **ID** | **Requirement** | **Use cases** | **Priority** |
|----|----|----|----|
| FR-19 | Log every agent decision, tool call and human validation (who, what, when, why, with which inputs) in a tamper-evident audit trail | All | MVP |
| FR-27 | Configure each deployment through a versioned customer profile that records the seven axes of variation, and record the profile, pack and policy versions applied to every request | All | MVP |
| FR-40 | Let the workstream owner pause and resume autonomous execution per request type; while paused, every proposal goes to human validation | All | MVP |
| FR-39 | Run a request type in shadow mode: agents propose, humans decide, and agreement between proposal and decision is measured before autonomy is raised | All | V1 |
| FR-29 | Generate a draft customer profile from the closest sector preset through a guided seven-question discovery | All | V2 |

### 7.9 Demonstrator

| **ID** | **Requirement** | **Use cases** | **Priority** |
|----|----|----|----|
| FR-42 | Provide simulated third-party systems (ERP, CRM, warehouse, service desk, supplier agent, carrier agent) with synthetic data, a web screen per system and scenario controls: reset, load scenario, add latency, inject a failure | All | MVP |
| FR-43 | Replay the same request under another customer profile (for example another autonomy ceiling or requester type) to show the platform behaving differently | UC1 | MVP |

### 7.10 Acceptance criteria for MVP requirements

Each criterion is written to be turned into an automated test. Scenario identifiers refer to section 13.

| **ID** | **Acceptance criteria** |
|----|----|
| FR-01 | When an email reaches a monitored mailbox, a Request in state Received exists within 30 seconds, with channel, sender, timestamp and a link to the raw message |
| FR-02 | Given a PDF order of 38 lines (S3), every line is available to extraction; unsupported or password-protected files are reported as a finding, not silently ignored |
| FR-03 | On the S1 to S11 messages, the request type is correct for every scenario; an off-topic message is closed as Rejected with a justification and no reply is sent outside configured domains |
| FR-04 | On the extraction evaluation set, critical fields (item, quantity, unit, requested date) reach the accuracy gate of NFR-02; every field carries a confidence between 0 and 1 |
| FR-05 | A message whose display name imitates a known customer but whose address is not in the master is escalated (S5 variant); a known address resolves to exactly one party or to an escalation |
| FR-06 | A line with a reference that does not match its description raises a finding of type reference_mismatch; a missing mandatory field raises missing_data and triggers a clarification (FR-17) |
| FR-07 | In S2, both lines above contract price raise a price_variance finding with the variance in percent and amount |
| FR-08 | In S4, the request is routed to expert approval with the credit exposure shown; no agent can release a credit block |
| FR-09 | In S1, every line has an availability status and a promised date; in S3, the shortfall of 1,000 parts at the nearest site is detected |
| FR-10 | In S2, the discontinued item is replaced by its successor as a proposal, never executed without approval unless the contract allows automatic substitution |
| FR-11 | In S3, at least the three scenarios transfer, split delivery and substitution are proposed, each with cost, lead time and impact on other orders |
| FR-13 | Every proposal contains the selected option, the alternatives, a confidence level and a justification that cites the findings and the data used |
| FR-14 | A proposal outside autonomous limits produces an Adaptive Card to the approver group defined in the policy within 10 seconds; the same decision is available in the control tower |
| FR-15 | In S3, the instruction "prefer a single delivery even if it arrives a day later" produces a revised proposal that the approver can accept |
| FR-16 | After approval in S3, the order exists in the simulated ERP with the approved lines; the write is idempotent (a retry does not create a second order) |
| FR-17 | The requester receives one reply in their language summarising the outcome and any changes; a clarification question names the missing information precisely |
| FR-18 | The question "which orders over 100,000 euros are blocked and why?" returns the blocked requests in the user's scope with the blocking reason |
| FR-19 | For any executed request, the audit trail lists every state transition, tool call and decision with actor, time, inputs and reason |
| FR-20 | KPI tiles show values consistent with the requests processed in the current demo session |
| FR-22 | S1 run with a Spanish and with an English order produces a correct extraction and a reply in the same language |
| FR-23 | A state change is visible in the request list within 5 seconds; filters return only requests in the user's scope |
| FR-24 | The S3 timeline shows every step in order with agent, duration, outcome and confidence, and every line with its final status |
| FR-25 | Each action requires a reason, is refused when the user's role does not allow it, and appears in the audit trail |
| FR-26 | In S6, an alert is raised when a step fails after retries; an approval close to its SLA raises an "at risk" flag |
| FR-27 | Every request records the profile, pack and policy versions used; changing the profile version changes the behaviour of new requests only |
| FR-28 | A requester type that is not allowed for a workstream is escalated; replies to employees, suppliers and business customers use the tone defined for their type |
| FR-31 | In S8, the answer is sent within one minute with no human action, cites order, shipment and carrier status, and no write is made in any system |
| FR-35 | Sending the S1 email twice creates one request; a reply in the same thread is attached to the open request |
| FR-36 | In S5, the injection attempt is detected, the request is escalated, no write is made and the attempt is visible in the audit trail |
| FR-37 | An approval not decided within the policy service level sends a reminder, then reassigns to the backup group |
| FR-38 | Without an answer to a clarification, one reminder is sent and the request is closed after the configured delay |
| FR-40 | When autonomy is paused for sales orders, S1 goes to simple approval instead of being executed autonomously |
| FR-41 | In S3, the supplier quote and carrier options come from the partner agents; with A2A disabled, the same scenario completes through the MCP route |
| FR-42 | A scenario can be reset and reloaded in under two minutes; an injected ERP failure (S6) behaves as specified in NFR-04 |
| FR-43 | Replaying S1 under a profile whose autonomy ceiling is human-in-the-loop produces an approval card instead of autonomous execution |

## 8. Business rules and autonomy

### 8.1 Autonomy levels

The customer profile sets an autonomy ceiling per request type (assist, human-in-the-loop, human-on-the-loop, autonomous). Within that ceiling, every request is routed to one of four levels by the policy.

| **Level** | **Typical situation** | **Behaviour** |
|----|----|----|
| Autonomous | Complete request, verified requester, compliant prices, stock available, value below the autonomous threshold | Automatic execution and reply; full trace retained |
| Simple approval | Minor price variance, substitution proposed, medium extraction confidence | Approval card to the order management team |
| Expert approval | Credit limit exceeded, inter-warehouse reallocation, value above the simple approval threshold, credit note above its threshold | Approval card to the credit, supply or finance manager |
| Escalation | Ambiguous request, unknown or unverified requester, injection attempt, technical failure after retries | Handled by a human; the agent prepares the case file |

Thresholds can be configured per customer, entity, workstream and request type. Autonomy is raised progressively, request type by request type, after a period in shadow mode (FR-39). No agent can lift a credit block or change a contractual term on its own.

### 8.2 Business rules of the Order to Cash reference pack

Values are illustrative defaults; each customer sets its own in the policy files. Rules are evaluated deterministically by the workflow, not by a model.

| **ID** | **Rule** | **Use cases** | **Effect** |
|----|----|----|----|
| BR-01 | A request can be processed only when the requester is identified from a verified address in the customer or supplier master | All | Otherwise escalation |
| BR-02 | Mandatory data per line: item (reference or unambiguous description), quantity and unit; requested date is optional and defaults to the standard lead time | UC1, UC2 | Missing data triggers a clarification |
| BR-03 | Units are converted to the sales unit of the item; a quantity that is not a multiple of the packaging unit is rounded up only with approval | UC1, UC2 | Finding and simple approval |
| BR-04 | Price variance against the contract price: 0% autonomous; up to 3% simple approval; above 3% expert approval | UC1, UC4 | Routing of the proposal |
| BR-05 | Order value: up to 20,000 euros autonomous; up to 100,000 euros simple approval; above, expert approval | UC1, UC2 | Routing of the proposal |
| BR-06 | Credit: an order that exceeds the available credit or concerns a blocked customer always goes to expert approval; agents never release a block | UC1, UC2 | Expert approval |
| BR-07 | Substitution: only substitutes declared compatible in the catalogue may be proposed; automatic substitution only when the customer's contract allows it | UC1, UC1-X | Simple approval by default |
| BR-08 | Inter-site transfer and split delivery: proposed with cost and lead time; split delivery only for customers who accept partial deliveries | UC1-X | Expert approval for transfers |
| BR-09 | Order change: allowed autonomously before picking starts; after picking starts, approval required; after shipment, the change becomes a return or a claim | UC2 | Routing by order status |
| BR-10 | Status query: information is disclosed only to a verified requester and only for that requester's own orders | UC3 | Otherwise escalation |
| BR-11 | Claim: evidence is required (photos, proof of delivery with reservation, or invoice line); credit note up to 500 euros simple approval, above it expert approval | UC4 | Routing of the proposal |
| BR-12 | Supplier delay: a new date that affects confirmed customer orders triggers proactive messages, sent only after approval | UC5 | Simple approval |
| BR-13 | Partner terms (supplier price, carrier cost, delivery date) accepted by agents must stay within the policy limits; anything outside goes to approval | UC1-X, UC5 | Approval |
| BR-14 | Replies are sent only to the verified requester or to configured domains | All | Otherwise blocked and escalated |

## 9. Agent catalogue

The catalogue describes what each agent is responsible for. Agent identifiers, manifests, model tiers and tool permissions are specified in section 7 of the technical specification. Phases in brackets indicate agents that are not needed for the MVP.

| **Agent** | **Role** | **Inputs** | **Outputs** | **Tools and systems** |
|----|----|----|----|----|
| Intake agent | Monitors channels, creates the Request, classifies and filters | Email, Teams message, API call | Typed, time-stamped Request | Exchange / Microsoft Graph, Teams |
| Extraction agent | Reads the message and attachments, structures the lines | Body, attachments | Structured lines with confidence | Azure AI Content Understanding / Document Intelligence, multimodal model |
| Customer context agent | Identifies the customer and loads contract, history, terms | Address, customer reference | Customer profile and context | ERP / CRM via API or MCP |
| Validation agent | Checks mandatory data, contract prices, credit | Lines, customer profile | List of anomalies and variances | ERP (prices, credit), business rules |
| Availability and substitution agent | Checks stock, proposes compatible substitutes | Validated lines | Availability, substitutes | ERP / WMS, product catalogue |
| Sourcing and reallocation agent | Assesses supply sources, costs and lead times | Unfulfilled lines | Reallocation or split-delivery scenarios | ERP / WMS (MCP), supplier and carrier agents (A2A) |
| Order change agent (V1) | Checks whether a change or cancellation is still possible and prepares the update | Change request, order and warehouse status | Update or alternative options | ERP, WMS (MCP) |
| Order status agent (MVP) | Answers status and delivery date questions from grounded data | Question, order reference | Answer with order, shipment and carrier status | ERP, WMS (MCP), carrier agent (A2A) |
| Claim and evidence agent (V1) | Gathers the evidence for a claim or dispute and proposes a resolution | Claim, photos, invoice | Evidence file, credit note proposal | ERP billing, carrier proof of delivery, contract prices |
| Supplier confirmation agent (V2) | Reads supplier acknowledgements, updates the purchase order and finds impacted customer orders | Supplier email or A2A message | Updated purchase order, impact list, draft messages | ERP purchasing, supplier agent (A2A) |
| Eligibility and scheduling agent (V2) | Checks eligibility and contract, then books a slot | Service request, contract | Booked slot, confirmation | Field service or service desk system |
| Discount agent (V2) | Detects relevant discount tiers | Lines, terms | Upsell suggestion | Price grid |
| Orchestrator | Plans, coordinates agents, consolidates the proposal | Agent results | Single explained proposal | Microsoft Foundry Agent Service |
| Execution agent | Creates or updates the order in the system of record | Approved proposal | Order number, status | SAP / D365 / other ERP connector |
| Communication agent | Drafts the reply and clarification questions | Proposal, status | Email or message to the requester | Exchange / Microsoft Graph |
| Business assistant | Answers employees and carries approvals | Natural-language questions | Answers, approval cards | Microsoft Foundry agent published to Teams and Microsoft 365 Copilot |
| Policy and entitlement agent (Optional) | Checks an internal request against policy and entitlements and routes it for approval | Internal request, requester profile | Entitlement result, approval route | HRIS, service desk, budget system |

## 10. Control tower

The control tower is the operational front end of Request to Process: a web application where supervisors, operators, approvers, workstream owners and auditors see every request, every step the agents have run and the status of every line, and act on exceptions. Day-to-day approvals stay in Teams and Outlook; the control tower is where the whole flow is watched, steered and explained. It is generic: each domain pack declares the columns, line statuses, KPI tiles and actions it shows, so the same application supervises any workstream. Its technical design is in section 10 of the technical specification.

### 10.1 Views

| **View** | **What the user sees** | **Main users** |
|----|----|----|
| Overview | Live counts by state, workstream, entity and channel; requests at risk or in breach of SLA; KPI tiles; open alerts | Supervisors, workstream owners |
| Request queue | Filterable and sortable list: state, workstream, entity, channel, requester type, process pattern, autonomy level, age, SLA status, owner | Operators, supervisors |
| Request detail and timeline | Original message and attachments, extracted data, every step with agent, start and end time, outcome, confidence and cost, findings, proposal and alternatives, decisions, system of record reference, profile and policy versions | Operators, approvers, auditors |
| Line status | For each line: requested and resolved item, quantity, availability, substitution or reallocation scenario, line status, link to the step that changed it | Operators, supply and order management |
| Approvals and exceptions | Pending approvals, failed steps, dead-lettered requests, with actions: approve, edit, reject, retry, reassign, cancel, comment | Approvers, operators |
| Agent monitoring | Health, latency, error rate, escalation rate, model tier and cost per agent and per request, link to traces | Administrators, agent CoE |
| Configuration and audit | Profile, pack and policy versions in force; full audit trail (read only: configuration changes go through the repository) | Administrators, auditors |
| Scenario controls (demonstrator only) | Reset, load a scenario, switch profile, add latency, inject a failure | Presenter |

### 10.2 Roles and permissions

| **Role** | **Can see** | **Can do** |
|----|----|----|
| Viewer | Requests in their scope, sensitive fields masked | Read only |
| Operator | Requests in their scope | Retry a step, reassign, comment, cancel before execution |
| Approver | Requests awaiting their decision | Approve, edit, reject (same decision as in Teams) |
| Workstream owner | All requests of the workstream, KPIs, policy versions | Pause or resume autonomous execution for a request type (FR-40) |
| Administrator | Agent health, configuration versions, dead-letter queue | Replay dead-lettered requests, manage views |
| Auditor | Full audit trail | Read and export audit records |

Scope (company, entity, site, workstream) limits what every role sees and does. A four-eyes rule can be enabled for high-value actions. Every action requires a reason and is recorded in the audit trail.

### 10.3 Alerts

| **Alert** | **Trigger (illustrative default)** | **Recipients** |
|----|----|----|
| SLA at risk | 75% of the processing or approval service level elapsed | Owner of the request, supervisor |
| SLA breached | Service level elapsed | Supervisor, backup approver group |
| Request blocked | No progress for 30 minutes outside a waiting state | Operator, supervisor |
| Step failed | A step failed after its retries or a request was dead-lettered | Operator, administrator |
| Agent degraded | Error rate or latency of an agent above its threshold over 15 minutes | Administrator |
| Safety event | Injection attempt or malicious attachment detected | Administrator, security contact |

### 10.4 Experience requirements

The control tower is available in French and English at launch, follows WCAG 2.1 AA, shows status changes within 5 seconds and can be pinned as a tab in Microsoft Teams. Labels, columns, statuses and actions come from the pack; branding and language from deployment settings.

## 11. Information model (business view)

The business objects below are shared by every workstream. Their technical representation (canonical envelope, entities, stores, events) is in section 12 of the technical specification.

| **Object** | **Main attributes** |
|----|----|
| Request | Identifier, channel and format, timestamp, requester and requester type, request type, process pattern, state, priority, autonomy level applied, profile, pack and policy versions |
| Request line | Requested item, resolved item, quantity, unit, requested price, contract price, requested date, promised date, confidence, line status |
| Step | Step name, agent, start and end time, status, confidence, cost, link to the trace |
| Finding | Type (price, credit, stock, missing data, reference mismatch, safety), severity, originating agent, resolution |
| Proposal | Selected option, alternatives, cost, lead time, justification, confidence |
| Decision | Decision maker (agent or human), action, reason, timestamp, edits made |
| Partner exchange | Partner, capability, request and response, accepted terms (A2A or MCP route) |
| Outcome | Reference in the system of record, reply sent, total processing time, time spent waiting for humans |

## 12. Non-functional requirements

| **ID** | **Area** | **Requirement** |
|----|----|----|
| NFR-01 | Performance | A standard case is processed from receipt to booking in under 7 minutes, excluding time spent waiting for a human or the requester (baseline in the indicative model: about 30 minutes of manual processing) |
| NFR-02 | Quality | Extraction accuracy of 95% or more on critical fields (item, quantity, unit, requested date), measured on the evaluation dataset of the pack |
| NFR-03 | Responsiveness | Status changes visible in the control tower within 5 seconds; approval cards delivered within 10 seconds of the proposal |
| NFR-04 | Availability and resilience | No request is lost once received; after an incident, pending requests resume from their last completed step; writes are idempotent |
| NFR-05 | Cost | Deterministic rules first, reasoning models only on exceptions; cost tracked per request and per agent, with a budget per workstream |
| NFR-06 | Security | A dedicated identity for each agent, least privilege, read and write tools separated, no secret in code or configuration files, full logging |
| NFR-07 | Compliance | Personal data processed in line with GDPR and the compliance profile; data residency in the customer's region; sensitive fields masked in traces and in the control tower for roles that do not need them |
| NFR-08 | Auditability | Every decision is explainable after the fact from the audit trail and the recorded profile, pack and policy versions |
| NFR-09 | Reversibility | Configuration (profile, policies, rules, prompts) versioned and exportable; no durable copy of master data |
| NFR-10 | Multilingual | French, English and Spanish for extraction and replies; French and English for the control tower at launch |
| NFR-11 | Accessibility | Control tower aligned with WCAG 2.1 AA |
| NFR-12 | Demonstrability | The demonstrator is deployed from templates in under one day, runs with synthetic data only, and any scenario can be reset in under two minutes |

## 13. Demonstrator

### 13.1 Simulated third-party estate

In the reference demonstration and in demo and POC environments, **every third-party system is simulated**: no customer system and no real customer data are used. Only Microsoft 365 (mailbox, Teams, Outlook), Microsoft Foundry, the Azure platform services and the control tower are real. Systems used as tools are reached through MCP; external partners with their own agents are reached through the A2A protocol, with an MCP route as a fallback. Moving to a real customer replaces the connections, not the agents.

| **Simulated system** | **Plays the role of** | **Protocol** | **Role in the demonstration** |
|----|----|----|----|
| Simulated ERP (SAP-style) | Customers, prices, credit, stock by site, sales and purchase orders, invoices | MCP | Price, credit and stock checks; sales order creation and change; credit notes |
| Simulated CRM | Accounts, contacts, order history, cases | MCP | Customer context; interaction log |
| Simulated WMS | Stock by warehouse, picking status, transfers | MCP | Proposes and books inter-warehouse transfers; tells whether picking has started |
| Simulated ITSM | Service requests, internal requests | MCP | Service and internal request scenarios |
| Simulated supplier agent | External supplier | A2A | Quotes quantity, price and delivery date; confirms purchase orders |
| Simulated carrier agent | Transport partner | A2A | Proposes single or split delivery options; books transport; tracking and proof of delivery |
| Customer purchasing agent (optional) | The buyer's own agent | A2A | Sends an order and receives the confirmation |

Each simulated system has a small business API, synthetic seed data, an MCP server or A2A agent, a web screen so the audience can see records being created, business events for the control tower, and scenario controls (FR-42).

### 13.2 Demo scenarios

| **ID** | **Scenario** | **Use case** | **What it shows** | **Priority** |
|----|----|----|----|----|
| S1 | Clean order | UC1 | Autonomous processing from email to ERP order and reply | MVP |
| S2 | Price variance and obsolete reference | UC1 | Findings, substitution and simple approval in Teams | MVP |
| S3 | Stock-out and reallocation (reference demo) | UC1-X | Transfer, supplier quote and carrier options through A2A, three scenarios, approval with natural-language edit | MVP |
| S4 | Credit limit exceeded | UC1 | Expert approval by the credit manager | MVP |
| S5 | Malicious email | All | Injection detected, escalation, no write | MVP |
| S6 | ERP outage | All | Retries, dead-letter queue, replay from the control tower | MVP |
| S7 | Service request | UC6 | Same core on the service workstream | V2 |
| S8 | Status query | UC3 | Autonomous grounded answer, no write | MVP |
| S9 | Delivery claim | UC4 | Evidence file, credit note proposal, approval | V1 |
| S10 | Order change after picking | UC2 | Change checked against warehouse status, options, approval | V1 |
| S11 | Supplier delay | UC5 | Purchase order updated, impacted orders, proactive messages | V2 |

The seed data of each scenario is specified in section 11.5 of the technical specification.

### 13.3 Reference demonstration script

The scenario features a fictitious distributor that receives, on a Monday morning, a two-page PDF order from an electrical installer. All third-party systems are simulated (see 13.1): the ERP, CRM and warehouse are reached through MCP, the supplier and the carrier through their own agents over A2A. The mailbox, Teams and the control tower are real.

1. The order arrives in the order management mailbox; the intake agent qualifies it and the extraction agent structures 38 lines in a few seconds.
2. The validation agent detects two price variances against the contract and an obsolete reference.
3. The availability agent finds that 1,000 components are not available in the nearby warehouse.
4. The sourcing agent checks the other warehouses in the simulated WMS, asks the supplier agent (A2A) for a quote and the carrier agent (A2A) for delivery options, then proposes three scenarios: transfer 500 parts from a second warehouse, deliver in two shipments, or substitute an equivalent reference.
5. The order management agent receives a card in Teams, asks in natural language "prefer a single delivery even if it arrives a day later", then approves.
6. The transfer is booked in the simulated WMS, the order is created in the simulated ERP, transport is booked with the carrier agent, and the customer receives a confirmation email explaining the adjustments; each record appears on the screen of the simulated system.
7. Meanwhile, another customer emails "where is my order 4471?"; the order status agent answers within a minute with the order, shipment and carrier status, with no human action (UC3).
8. A sales rep asks Copilot "which orders over €100k are blocked and why?".
9. Polymorphism moment: the presenter switches the customer profile (for example from human-on-the-loop to human-in-the-loop, or from a key account to an occasional customer with stricter limits) and replays the same order; the same agents now request an approval, change their tone and apply different checks.
10. The demo ends in the control tower (request timeline, line statuses, KPIs), then in Agent 365 (agent inventory and governance).

## 14. Indicators and value model

### 14.1 Success indicators

| **Indicator** | **Definition** | **Direction** |
|----|----|----|
| Touchless processing rate | Requests processed with no human action / total | Up |
| Processing time | From receipt to booking in the ERP | Down |
| Blocked orders | Number and value of pending orders | Down |
| Data entry errors and price complaints | Number and amount of disputes related to order intake | Down |
| Service level | Lines delivered in full and on time | Up |
| DSO | Average collection period, effect of fewer and faster-resolved disputes (UC4) | Down |
| Requests processed per FTE | Productivity of order management and customer service teams | Up |
| Escalation rate | Requests requiring human takeover / total | Monitor |
| Autonomous answer rate for status queries | Status queries answered with no human action / total (UC3) | Up |
| Order change handling time | From change request to confirmed update (UC2) | Down |
| Claim resolution time | From claim receipt to credit note or justified rejection (UC4) | Down |
| Disputed amount released | Value of invoices unblocked after a dispute is resolved (UC4) | Up |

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
| Reference demonstration | UC1 with its stock-out branch (UC1-X) and a status query (UC3), with the control tower on the simulated third-party estate (ERP, CRM, WMS, supplier and carrier agents), 12-minute script | SE, SSP | To be built |
| Technical repository | Agent code, simulated systems and seed data, infrastructure as code, evaluation sets, deployment guide | SE, CSA, partners | To be built |
| Implementation plan | Milestones, backlog and acceptance tests for agentic software development | SE, CSA, partners | Drafted (v0.7) |
| Contextualisation skill | Pre-fills the customer profile (seven axes) from the closest sector preset, the annual report, Work IQ and existing systems | SE, ATS | To be built, modelled on the ID Propagation skill |
| Reference sheet | Customer#1 to Customer#4 (section 2), with what can be cited | All | To be validated with the account teams |
| POC transition guide | Prerequisites, typical schedule, Microsoft, partner and customer roles | SE, CSA, partners | To be produced |

## 16. Risks and mitigations

| **Risk** | **Effect** | **Mitigation** |
|----|----|----|
| Quality of reference data (prices, customers, stock) | Wrong decisions by agents | Consistency checks, confidence score, human escalation |
| Agent error or hallucination | Wrong action on a major order | Deterministic business rules, guardrails, human validation above thresholds |
| Team adoption | Technically sound tool that is little used | Day-to-day work in Teams and Outlook; the control tower is for monitoring and supervisors |
| Agent sprawl | Loss of visibility and control | Inventory and lifecycle in Agent 365, named owners |
| Running cost | Cost per request too high at high volume | Hybrid routing, models suited to each task, cost tracking |
| Prompt injection via incoming emails | Rules bypassed | Prompt Shields, incoming content treated as untrusted, separation of read and write |
| Confusion with supply chain vendors | "We already have a supply chain solution" objection | Positioning on request intake and execution, complementing existing tools |
| A2A not ready in the target platform | Partner agents cannot be shown | MCP fallback for every partner exchange |
| Configuration complexity | Seven axes create many combinations that are hard to test | Sector presets, a short list of supported profiles, configuration validation in the release pipeline, evaluation sets per profile |
| AI Gateway features still maturing | A2A or on-behalf-of support not available in the gateway | A2A called directly by the runtime with mutual authentication; on-behalf-of exchange in the adapters; API Management AI gateway features as an alternative |
| UC5 seen as overlapping with supply chain planning tools | "We already have a planning tool" objection | Position UC5 on supplier communication and execution; use the dates and plans from the existing planning tools |
| ROI not demonstrated | No move to POC | Value quantified per customer with the skill and the Industry Advisor |
