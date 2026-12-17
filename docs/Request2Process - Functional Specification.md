# Request2Process

**Functional and technical specifications for a Repeatable Success demonstrator**

*From order intake to simulated fulfilment: understand a request, explain the proposed action and show where a human decides.*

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
  - [3.3 Out of scope](#33-out-of-scope)
  - [3.4 Guiding principles](#34-guiding-principles)
- [4. Actors and personas](#4-actors-and-personas)
- [5. Use cases and business variants](#5-use-cases-and-business-variants)
- [6. Target end-to-end process](#6-target-end-to-end-process)
- [7. Functional requirements](#7-functional-requirements)
- [8. Agent and workflow responsibilities](#8-agent-and-workflow-responsibilities)
- [9. Human validation and autonomy levels](#9-human-validation-and-autonomy-levels)
- [10. Technical architecture](#10-technical-architecture)
  - [10.1 Layered view](#101-layered-view)
  - [10.2 Sequenced technical flow](#102-sequenced-technical-flow)
  - [10.3 Demo execution modes](#103-demo-execution-modes)
- [11. Reference data model](#11-reference-data-model)
- [12. Non-functional requirements](#12-non-functional-requirements)
- [13. Agent security and governance](#13-agent-security-and-governance)
- [14. Indicators and value model](#14-indicators-and-value-model)
  - [14.1 Success indicators](#141-success-indicators)
  - [14.2 Indicative value model](#142-indicative-value-model)
- [15. Repeatable Success IP packaging](#15-repeatable-success-ip-packaging)
- [16. Reference demonstration](#16-reference-demonstration)
- [17. Demo acceptance criteria](#17-demo-acceptance-criteria)
- [18. Risks and mitigations](#18-risks-and-mitigations)
- [19. Open questions](#19-open-questions)
- [Appendix: internal sources](#appendix-internal-sources)

## 1. Summary

Request2Process is a self-contained web demonstrator of order intake and stock-out handling. A presenter opens a synthetic request and its attachments in a simulated inbox. AI helps interpret the request and explain options; deterministic application rules validate proposals, route exceptions for in-app review, and execute eligible proposals against a mock ERP. Replies appear only in the demo outbox.

The core scenario illustrates the order intake and booking portion of Order to Cash. Its stock-out branch shows how substitution, reallocation between warehouses and split delivery can be compared and presented for a human decision.

The mock ERP is the source of truth within the demo. Agents propose rather than execute; only the application can apply validated changes. The demonstrator does not connect to real business systems or communications channels.

## 2. Background and origin

The Repeatable Success v-team aims to turn isolated wins into packaged accelerators that are reusable and easy to push, using a common framework: quantified impact, problem and demo, proof of reuse, next step, value for Microsoft. The scoping note lists Order2Cash (RCG sector) among the starting points.

At the v-team meeting on 14 October 2026, the group selected Order to Cash as the first repeatable success, with an extension towards an "Order/Request to Process" model rather than a standalone supply scenario. The stock-out management scenario on its own was considered exposed to vendors already installed at customers; it is therefore included here as an extension triggered by the customer request.

These references describe the v-team's starting point, not dependencies, features or maturity claims for this demonstrator. Confirm external citation rights with the account teams.

| **Reference** | **Status at scoping** | **Relevance** |
|----|----|----|
| Customer #1 | In production | Automated order intake from incoming requests |
| Customer #2 | Major project | Scaling up in professional distribution |
| Customer #3 | First version being deployed | Order to Cash identified as a priority |
| Customer #4 | Executive pitch well received | Executive interest, next steps to be confirmed with the ATS |
| Agentic Order to Cash demonstrator (ISD / GBB EMEA) | Reference asset | Multi-agent scenario and indicative value model |

## 3. Objectives and scope

### 3.1 Objectives

Enable an SE or SSP to run a repeatable demonstration and an ATS to open an executive conversation. Show how assisted intake could reduce manual entry, expose exceptions earlier and support routine processing without human intervention. Customer outcomes are hypotheses, not demonstrated savings or deployment guarantees.

### 3.2 In scope

- Synthetic, pre-seeded requests and attachments in a simulated web inbox, including a representative purchase-order PDF.
- Understanding and extraction from the seeded inputs; identification of the requester against the synthetic customer master.
- Business checks: mandatory data, product master data, price and contract, credit, availability.
- Explained processing proposals and stock-out alternatives.
- In-app review based on configurable demo thresholds, with approval, edits or rejection.
- Order booking against an in-process mock ERP and simulated replies in the same web app.
- Request status, decisions, basic metrics and logs in the web app, plus a reset to the seeded starting state.

### 3.3 Out of scope

- Live intake or delivery channels, real customer data, real business system integration and production deployment.
- Demand planning and long-term network optimisation (the domain of specialised vendors).
- Invoicing, collection, cash matching and processing non-order requests beyond classifying and routing them out of scope.
- Durable hosted data, integration infrastructure and enterprise reporting or governance services.

### 3.4 Guiding principles

| **Principle** | **In practice** |
|----|----|
| Repeatable | Synthetic fixtures and reset make the same business scenarios easy to replay |
| Minimal hosting | Only Azure Container Apps, Microsoft Foundry and Microsoft Entra ID are cloud dependencies |
| The human decides | AI proposes and explains; exceptions that require approval cannot proceed without it |
| Mock ERP is authoritative | Customer, contract, credit, catalogue, stock and order data are held in the app's in-memory store |
| Deterministic workflow, assisted interpretation | The app owns checks, routing, state transitions and writes; the model interprets and drafts |

## 4. Actors and personas

| **Persona** | **Role in the process** | **Main expectations** |
|----|----|----|
| Simulated requester (customer, distributor, store, site) | Appears as the sender in a seeded request | A clear simulated response with lead time or alternatives |
| Order management / customer service agent | Supervises, validates exceptions, interacts with the customer | Less data entry, prioritised exceptions, clear explanations |
| Credit / finance manager | Reviews credit exceptions in the demo | Visibility into the credit issue and why booking is blocked or needs an explicit decision |
| Supply / warehouse manager | Approves reallocations and substitutions | Costed scenarios, impact on other orders |
| Sales rep / Key Account Manager | Reviews blocked requests and orders in the web demo | Status and reasons for blockers |
| Demo presenter | Runs, inspects and resets the scenario | Repeatable fixtures and visible outcomes |

## 5. Use cases and business variants

| **ID** | **Variant** | **Target industry** | **Trigger** | **Expected outcome** |
|----|----|----|----|----|
| UC1 | Order to Cash: order intake | Retail, CPG, distribution | Seeded purchase order in the simulated inbox | Mock order booked once and acknowledgement recorded in the outbox |
| UC2 | Stock-out and reallocation | Manufacturing, component distribution | Seeded order line unavailable in the requested warehouse | Presenter compares substitution, inter-warehouse transfer or split delivery and approves a validated option, or rejects it |

UC1 and UC2 are both shown in the same demo. Service and internal requests are examples of the broader pattern, not additional implemented workflows.

For future customer discovery, the seven adaptation axes are process pattern, business domain, requester type and trust, intake channel and format, autonomy level, compliance regime, and system landscape and integration readiness. A customer profile can record these choices independently, with sector presets as defaults. The demo fixes them to the Order to Cash and stock-out scenarios above: synthetic business requests, simulated inbox, policy-driven approval, synthetic data only and a mock ERP. It does not implement a customer-profile system or additional integrations.

## 6. Target end-to-end process

1. Intake: the presenter selects a time-stamped synthetic request in the simulated inbox and starts processing.
2. Qualification: classify the request (order, change, complaint, service request or off-topic). Record why unsupported requests are not processed. Treat message and attachment content as untrusted data.
3. Extraction: information is extracted from the body and attachments (items, quantities, units, prices, dates, customer references).
4. Identification and context: match the requester's seeded address or customer reference against the mock customer master, not the display name. Load applicable contract and terms.
5. Checks: mandatory data, reference-to-description match, contract prices, credit exposure, availability.
6. Processing strategy: compare feasible alternatives and present a proposal with rationale, confidence and any price, cost or lead-time trade-offs.
7. Human validation: when rules require it, review the proposal in the web app. Approve, edit or reject it; edits are revalidated and invalidate approval of any previous revision.
8. Execution: book the order in the mock ERP only after deterministic validation and any required approval of the current proposal.
9. Reply: draft a confirmation, alternatives or clarification and record it in the simulated outbox. Nothing is sent externally.
10. Tracking and monitoring: display the request timeline, exceptions, decisions, outcomes and basic metrics in the app.

## 7. Functional requirements

| **ID** | **Requirement** | **Priority** |
|----|----|----|
| FR-01 | List seeded requests in the simulated inbox and start processing the selected request | Demo |
| FR-02 | Read the message body and supported seeded attachments, including a purchase-order PDF | Demo |
| FR-03 | Classify the request by type and reject out-of-scope messages with a justification | Demo |
| FR-04 | Extract lines (item, quantity, unit, price, requested date) with a per-field confidence score | Demo |
| FR-05 | Match the seeded requester address or reference against the mock customer master; do not identify a requester by display name alone | Demo |
| FR-06 | Check mandatory fields and reference-to-description consistency (EAN, supplier reference) | Demo |
| FR-07 | Check prices against the customer's contract price list | Demo |
| FR-08 | Check the customer's credit exposure and credit status | Demo |
| FR-09 | Check availability by item and site and calculate a delivery date from seeded lead times | Demo |
| FR-10 | Propose compatible substitute items when unavailable | Demo |
| FR-11 | Propose reallocation scenarios between warehouses or split delivery, with cost and lead time | Demo (UC2) |
| FR-13 | Consolidate a single, explained proposal with a confidence level | Demo |
| FR-14 | Route proposals to in-app approval when demo guardrails require human review | Demo |
| FR-15 | Allow edits in the web review; revalidate edits and require fresh approval when applicable | Demo |
| FR-16 | Book the order in the mock ERP only after validation and any required approval; retries cannot create duplicate orders within the demo session | Demo |
| FR-17 | Draft and record a simulated confirmation, alternative or clarification in the outbox; retries cannot create duplicate replies for the same action within the demo session | Demo |
| FR-18 | Show why a request is blocked and surface the relevant differences and exceptions in the web app | Demo |
| FR-19 | Record material workflow decisions and human validations: who or what acted, when, and why | Demo |
| FR-20 | Display basic request counts, processing times and exceptions in the web app | Demo |
| FR-22 | Exercise extraction and reply drafting with representative French, English and Spanish fixtures; this does not imply general language or document coverage | Demo |
| FR-23 | Reset disposable demo state to the synthetic fixtures, including clearing prior approvals, mock orders, outbox records and logs | Demo |

## 8. Agent and workflow responsibilities

These are logical roles. In the hosted demo, the model-backed roles (qualification, extraction, proposal explanation, approver assistance and communication drafting) run as Microsoft Foundry hosted agents without business tools; the rule-based roles and all writes stay in the app's workflow, which controls when an agent is called and what can happen next.

| **Responsibility** | **Owner** | **Output** |
|----|----|----|
| Qualification and extraction | Foundry agent using Azure OpenAI models | Request type and structured fields with confidence |
| Customer context and business validation | App rules using mock ERP data | Matched customer, contract and terms; missing data, price and credit anomalies |
| Availability and sourcing | App rules using mock catalogue, stock and lead times | Feasible substitutes, warehouse allocations and split deliveries with quantities, costs and dates |
| Proposal explanation | Foundry agent using validated context and candidate options | Rationale, trade-offs and a suggested option for review |
| Approval routing and booking | App rules and review UI; in-process mock ERP handler | Review decision or booking result, with a mock order reference |
| Communication | Foundry agent drafts; app records the simulated reply | Confirmation, alternatives or clarification in the outbox |

## 9. Human validation and autonomy levels

| **Level** | **Situation** | **Behaviour** |
|----|----|----|
| Automatic | Complete validated request, known customer, compliant prices, stock available, amount below threshold | App books the mock order and records a simulated reply, with a trace |
| Simple validation | Minor price variance, substitution proposed, medium extraction confidence | Review by the order manager in the demo; no booking before approval |
| Expert validation | Credit exception, inter-warehouse reallocation, amount above threshold | Review by the relevant demo persona; hard blocks remain enforced |
| Escalation | Ambiguous request, unknown customer, instruction to bypass rules | App blocks booking and shows the reason for human follow-up |

Demo thresholds cover amount, confidence, tolerated price variance and number of modified lines. Any stock-out alternative requires approval. An approval applies only to the current validated proposal and cannot override a hard block. Rejecting a proposal makes no mock ERP change. No agent can lift a credit block or change a contractual term.

## 10. Technical architecture

### 10.1 Layered view

The hosted demo has exactly three Microsoft cloud dependencies:

1. **Azure Container Apps:** one web application with a single replica. The UI, deterministic workflow and mock ERP all run in this application.
2. **Microsoft Foundry:** Agent Service and Azure OpenAI models provide classification, extraction, proposal explanations and reply drafts.
3. **Microsoft Entra ID:** authenticates hosted demo users; the Container Apps managed identity is authorized to call Foundry.

| **In-app component** | **Responsibility** |
|----|----|
| Web UI | Simulated inbox and seeded attachments, request detail, proposal review, simulated outbox, basic metrics and logs, reset |
| Deterministic workflow | Controls sequencing, validation, approval, state transitions and idempotent execution |
| Mock ERP | In-process reads and writes for synthetic customer, contract, catalogue, credit, stock and order records |
| In-memory store | The app process holds workflow state, approvals, mock ERP records, outbox and logs; no database or persistent volume |

### 10.2 Sequenced technical flow

1. Starting a seeded request records its demo-session and request identifiers and starts the in-process workflow.
2. The app supplies the synthetic message and attachment content to Foundry for classification and extraction. It validates the returned structure before applying business rules; model output is not an executable instruction.
3. The app checks fields and reads customer, contract, credit, catalogue and stock from the local mock ERP. It computes candidate stock-out options from feasible quantities, lead times and costs. Foundry can explain the proposal using this checked context.
4. The app records the proposal revision and applies the approval rules. Users review requests in the same web app. Submitting an edit produces a new revision; a stale approval cannot release it.
5. Before booking, the app verifies the current validation and approval state and rechecks applicable mock ERP constraints. It applies the mock write and records its outcome together in a synchronised in-memory update keyed by demo session and request. Repeating the action returns the existing outcome rather than booking again.
6. The app uses the actual workflow outcome when asking for a reply draft. It records the simulated reply once per logical reply action within the session; a reply retry does not repeat the mock ERP write. The app exposes status and trace events directly in the demo.

### 10.3 Demo execution modes

| **Mode** | **Runtime and identity** |
|----|----|
| Hosted | One Azure Container Apps app and replica. Entra ID signs viewers in; the app's managed identity accesses Foundry. |
| Optional local run | Run the same web application and mock ERP with in-memory state. Live AI steps still require access to the configured Foundry project. |

The app loads synthetic fixtures on startup. Reset reloads the fixtures and starts a fresh demo session. Restarting or replacing the app process discards requests, approvals, orders, logs and outbox contents in both local and hosted runs. Idempotency applies only within the active session; work from an old session cannot update a new one.

## 11. Reference data model

| **Object** | **Main attributes** |
|----|----|
| Demo session | Identifier and seed/reset state; scope for execution and reply idempotency |
| Request | Demo session and request identifiers, seeded sender and attachment references, timestamp, type, status and autonomy level applied |
| Request line | Requested item, selected item, quantity, unit, requested price, contract price, requested date, confidence |
| Anomaly | Type (price, credit, stock, missing data), severity, originating agent, resolution |
| Proposal | Revision, selected scenario, alternatives, cost, lead time, validation result, justification and confidence |
| Decision | Proposal revision, workflow or reviewer identity, action, timestamp and comment |
| Mock ERP records | Synthetic customers, contract prices, credit, catalogue, stock and booked orders |
| Outcome | Mock order reference when booked, simulated reply/outbox reference, processing time and action keys |

## 12. Non-functional requirements

| **Area** | **Requirement** |
|----|----|
| Performance | Measure elapsed processing time on seeded scenarios; no production service-level target |
| Quality | Compare extracted critical fields and workflow outcomes against expected fixture values; route uncertain or invalid proposals to review |
| Repeatability | Startup and reset load the same fixtures; no session changes survive an app process restart |
| Cost | Keep repeatable checks in process and call Foundry only for tasks that need model assistance |
| Security | Entra ID sign-in in hosted mode, least-privilege app identity for Foundry, synthetic data only and no model access to write operations |
| Failure handling | Show a clear error if Foundry is unavailable or returns unusable output. Leave incomplete proposals unbooked; retries of completed actions reuse their recorded outcomes within the session |
| Observability | Basic in-app metrics and event logs; no external telemetry dependency |

## 13. Agent security and governance

Hosted users sign in with Microsoft Entra ID. The app uses its Container Apps managed identity for Foundry, separate from the user's session. The model cannot approve proposals, write to the in-memory store, send messages or invoke external business systems. Only the app's deterministic booking handler can change mock ERP state after validation and any required approval.

Treat request bodies, attachments and model outputs as untrusted data. Give the model only the scoped synthetic context needed for its task, validate outputs against the expected structure and rules, and do not interpret content as authority to skip a check. Record the stage, result and reason of material actions in the demo timeline without logging credentials or authentication tokens.

## 14. Indicators and value model

### 14.1 Success indicators

| **In-app indicator** | **Definition within the demo session** |
|----|----|
| Request counts | Started, awaiting approval, blocked, rejected or booked |
| Touchless processing rate | Booked requests without a review decision / booked requests |
| Processing time | Elapsed time from starting a seeded request to mock booking |
| Exceptions | Counts of missing fields, price variances, credit issues and stock-outs |
| Escalation rate | Requests requiring human takeover / started requests |

The demo does not measure customer dispute reduction, on-time delivery, days sales outstanding (DSO) or staff productivity.

### 14.2 Indicative value model

The earlier Agentic Order to Cash demonstrator supplied the following illustrative assumptions for a company with €10bn in revenue. These are historical examples for discussion, not demo acceptance thresholds or measured savings.

| **Lever** | **Baseline** | **Assumption** | **Indicative gain** |
|----|----|----|----|
| Order intake team time | 100 FTE, 192,000 hours, €4M | -40% | 76,800 hours, €1.6M |
| Order processing time | 30 minutes | Under 7 minutes | About 23 minutes per order |
| Price-related complaints | €150M in annual complaints | -50% | €75M in complaints avoided, effect on DSO |

For a customer discussion, recalculate with annual request volume, average manual processing time, fully loaded hourly cost and the amount of disputes or credit notes related to order intake. A hypothetical impact on working capital is the estimated DSO improvement in days multiplied by daily revenue. Such estimates are outside the web demo.

## 15. Repeatable Success IP packaging

| **Deliverable** | **Content** | **Audience** | **Status** |
|----|----|----|----|
| Short pitch (about 1 minute) | Executive message and demo video | ATU, SSP, CxO meetings | To be produced |
| Repeatable Success deck | 5-question framework: quantified impact, problem and demo, who has done it, how to start, value for Microsoft | SE, SSP, ATS | To be produced from the v-team template |
| Reference demonstration | UC1 + UC2, synthetic fixtures and a 12-minute script | SE, SSP | To be built |
| Technical repository | Web demo and agent code, seed and expected outcomes, hosted and optional local run instructions | SE, CSA, partners | To be built |
| Reference sheet | Anonymised examples and what can be cited | All | To be validated with the account teams |

## 16. Reference demonstration

Contoso Distribution, a fictitious distributor, has seeded requests from an electrical installer in the simulated inbox.

1. Process a clean order (UC1): the app validates the known customer, contract prices, credit and inventory, books one mock order and records an acknowledgement in the outbox.
2. Open the two-page purchase-order PDF for the exception case (UC2). Inspect the extracted lines, two price variances and an obsolete reference. Correct the reference and resolve the price exceptions before booking.
3. Inspect the shortage of 1,000 components at the requested warehouse. Compare transferring available units from a second warehouse, delivering in two shipments, or substituting a compatible component. Each option shows quantities, cost and lead time; partial availability alone is not a full fulfilment plan.
4. In the web review, choose the feasible single-delivery option even if it arrives a day later. Revalidate the revised proposal and approve it, then inspect the mock order and the simulated confirmation explaining the changes.
5. Replay the booking or reply action within the same demo session and show that no duplicate record is created. Inspect blocked requests, the decision trail and basic metrics in the app.
6. Reset the demo and confirm the fixtures are ready to run again.

## 17. Demo acceptance criteria

- The hosted demo uses one app and one replica, signs viewers in with Entra ID and calls Foundry using the app's managed identity. No other cloud service is required.
- The clean-order fixture creates exactly one mock order and one simulated acknowledgement; the stock-out fixture shows feasible named alternatives with quantities, cost and lead time where the seeded data supports them.
- An invalid proposal, rejected proposal or proposal awaiting required approval cannot book an order. Editing an approved proposal prevents booking on the stale approval.
- Repeating the same booking or reply action within one demo session does not duplicate its outcome.
- Requests, approvals, mock outcomes, outbox records and basic metrics/logs can be inspected in the web app. Reset restores the synthetic seeds, not previous session activity.
- All requests and attachments are synthetic. Approvals stay in the app, no replies are delivered externally and no real system is read or changed.

## 18. Risks and mitigations

| **Risk** | **Effect** | **Mitigation** |
|----|----|----|
| Inconsistent fixtures or model errors | Misleading proposal or mock outcome | Compare against expected fixture values, validate deterministically and require review for exceptions |
| Model follows instructions embedded in input | Misleading output | Treat content as untrusted, validate model output, and keep approval and writes outside the model |
| Duplicate submission | Duplicate mock order or reply | Check session-scoped action keys during synchronised in-memory updates and reuse recorded outcomes on retry |
| Foundry unavailable | AI-assisted steps cannot complete | Show the failed stage in the app and leave incomplete proposals unbooked |
| App restart or reset | Session state and trace are lost | Set expectations before the demo; rerun from synthetic fixtures |
| Demo mistaken for a production solution | Users infer live integration or measured ROI | Label all actions as simulated and keep illustrative value claims separate from observed demo metrics |

## 19. Open questions

- Confirm which anonymised references can be cited externally with the account teams.
- Reuse and sharing conditions for the existing Agentic Order to Cash demonstrator's scenario and video.
- Technical owner of the repository and of keeping the demo operational.
- Industry Advisors to engage to validate the value model in RCG and Manufacturing.

## Appendix: internal sources

- v-Team Repeatable Success scoping note (September 2026).
- v-Team Repeatable Success meeting of 14 October 2026: choice of Order to Cash and Order/Request to Process extension.
- v-Team Repeatable Success meeting of 30 September 2026 and facilitator recaps.
- "Agentic AI Powered Order to Cash" demonstrator (ISD and Global Black Belt EMEA teams, 2025).
- "LEAP O2C Agent Factory" working document (July 2026).
