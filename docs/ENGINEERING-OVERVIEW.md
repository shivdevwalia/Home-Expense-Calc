# Engineering overview

This project combines household accounting and an assistant that proposes changes to application records. The central design problem is preserving the same financial rules and access boundaries whether a request starts in a form or a conversation.

## System boundaries

Next.js proxies API requests to FastAPI. Python services own financial calculations, authentication, and household scope. PostgreSQL stores financial records, approvals, action receipts, conversation history, and LangGraph checkpoints. The model receives bounded tools; it does not choose the authenticated household.

```mermaid
flowchart LR
    UI[Next.js interface] --> API[FastAPI]
    API --> Services[Household and finance services]
    API --> Graph[LangGraph workflow]
    Graph --> Read[Scoped read tool]
    Read --> Services
    Graph --> Proposal[Prepare proposal]
    Proposal --> Review[User reviews approval card]
    Review --> Approval[Revalidate and execute]
    Approval --> Services
    Services --> DB[(PostgreSQL)]
    Graph --> State[(PostgreSQL checkpoints)]
```

## Decisions worth reviewing

| Decision | Purpose | Implementation |
| --- | --- | --- |
| Shared domain services | Form submissions and assistant actions follow the same accounting rules. | [Household service](../backend/app/services/household.py), [finance calculations](../backend/app/services/finance.py) |
| Decimal calculations | Preserve financial precision across calculation and storage. | [Finance](../backend/app/services/finance.py), [tables](../backend/app/models/tables.py) |
| Explicit approval boundary | Dedicated controls authorize financial changes after a preview. | [Workflow](../backend/app/agents/graph.py), [approval service](../backend/app/agents/approvals.py) |
| Bound proposal contents | Digests, expiry, and versions tie approval to reviewed state. | [Approval service](../backend/app/agents/approvals.py) |
| Transactional writes and receipts | Commit compound changes together and guard against duplicate execution after retries. | [Approval service](../backend/app/agents/approvals.py), [tests](../backend/tests/test_approvals_integration.py) |
| Durable conversation state | Resume across requests while preserving pending review. | [Checkpoints](../backend/app/agents/checkpoints.py), [graph tests](../backend/tests/test_graph_integration.py) |

## Evidence and limits

The repository includes PostgreSQL integration tests for household access, approvals, retries, and graph resumption; pure finance tests; frontend component tests; and Playwright scenarios. [Development](../DEVELOPMENT.md) describes how to run them. Test source and historical local results are separate from a current passing CI run.

Deterministic model stand-ins exercise workflow mechanics. [Sampled live-provider verification](LIVE-AI-VERIFICATION.md) records a separate, narrower check of model behavior. Neither establishes reliability for every natural-language request.

V3 is a local implementation. Earlier hosted versions do not demonstrate this backend or assistant. See [financial rules](PARITY-AND-RISKS.md) and [deployment readiness](READINESS.md) for current limits.

For a guided review, start with [the synthetic demo](../DEMO.md), follow one proposal through [the AI design](AI.md), then inspect its approval and replay tests.
