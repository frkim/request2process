# Request2Process

**Implementation plan for the demonstrator**

Use the [functional specification](Request2Process%20-%20Functional%20Specification.md) and [technical architecture](Request2Process%20-%20Technical%20Specification%20and%20Reference%20Architecture.md) as the current requirements. The broader rollout and integrations considered in the earlier plan are outside the demonstrator.

| Milestone | Outcome | Prerequisite |
|---|---|---|
| 1. App and synthetic data | One web app with a simulated inbox, in-memory store, seeded mock ERP data and reset. | None |
| 2. Intake and checks | Process the selected request, validate Foundry output and evaluate customer, price, credit and inventory rules. | 1; Foundry project and model deployment |
| 3. Proposal and approval | Explain eligible options, including stock-out alternatives. Review, edit and approve the current proposal in the app. | 2 |
| 4. Mock execution and reply | Book eligible orders once per active session and record simulated replies. Show the request timeline and basic counts. | 3 |
| 5. Demo readiness | Exercise the acceptance scenarios and run the same app locally or as a single Entra-authenticated Azure Container Apps replica. | 4 |

Use synthetic requests, documents and customer records only. Verify straight-through processing, duplicate actions, rejection without a write, approval of an edited proposal, clarification and reset. Do not introduce a database, live messaging channel or separately deployed integration.
