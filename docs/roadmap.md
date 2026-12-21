# Development roadmap

Advance by demonstrations. All five phases are planned.

## 1. Foundation and business simulation

- [x] Add a typed read-only investigation use case, provider ports and in-memory adapters for the [sample order](../fixtures/duplicate-payment.json).
- [x] Test replayed events, repeated capture IDs, authorization holds, prior refunds and mismatched ownership.
- [x] Add FastAPI, PostgreSQL migrations, access token verification, workspace roles, signed intake, transactional outbox storage and a CI workflow.
- [ ] Connect case reads to verified merchant evidence, provision workspace memberships and validate the complete flow against PostgreSQL.
- [x] Create seeded support scenarios and reserve a held-out evaluation set.

**Exit test** — Replay the same message twice. One case should contain two issues. A second workspace must have no access.

## 2. Single agent and knowledge

Build a bounded tool loop, model gateway, cited policy retrieval, checkpoints and redacted traces. Compare expected actions against a fixed development set.

**Exit test** — Resume after interruption and cite the policy applicable to the purchase date. Escalate conflicting evidence.

## 3. Multi-agent investigation

Use LangGraph to coordinate specialists, MCP for scoped reads and A2A for an independent courier agent. Measure cost, latency and correctness against the single-agent baseline.

**Exit test** — A courier timeout preserves the payment investigation and blocks only the shipment decision.

## 4. Controlled resolution and console

Build the Next.js console, supervisor review, worker recovery, SLA timers and sandbox Relay adapter. Require durable idempotency and receipt lookup before enabling external effects.

**Exit test** — Lose a sandbox acknowledgement after acceptance. Verify one effect, reconcile its outcome and keep delivery open.

## 5. Evaluation and deployment

Add regression tests, failure injection, operational monitoring, load testing, restore drills and a reproducible benchmark report.

**Exit test** — Reproduce results from a clean checkout, demonstrate rollback and onboard a second synthetic merchant without changing orchestration code.
