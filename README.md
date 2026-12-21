# Helm

Helm is an open-source project for investigating e-commerce support cases across orders, payments and delivery records.

**Phase 1 · In development.** Try the read-only investigation with synthetic data. The API also accepts signed messages and supports authenticated case reads. The investigation runs separately from the API. Agent orchestration and payment execution are future work.

## One complaint, two independent issues

> My laptop was marked delivered, but I never got it. I was also charged twice.

The [first case](fixtures/duplicate-payment.json) contains one invoice, two distinct captured payments and three payment events. The third event repeats an earlier capture. The shipment has no proof of delivery.

| Issue | Expected finding | Next step |
| --- | --- | --- |
| Payment | Two captures for one invoice | Flag P2 for review. Require independent approval before any refund. |
| Delivery | Delivery disputed, proof unavailable | Request evidence and keep the issue open. |

A confirmed refund would resolve only the payment issue. Closing a case requires a verified outcome or documented disposition for every issue.

## Explore locally

```sh
git clone https://github.com/shaad4/helm.git
cd helm
uv sync --locked
PYTHONPATH=src uv run python -m helm.demo
uv run pytest -q
```

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). The demo should report two captures, P2 flagged for review, and an open delivery issue. It requires no credentials. The concurrency test runs only against a disposable PostgreSQL instance.

See the [development guide](docs/development.md) for API configuration, test commands and scenario generation.

## Proposed architecture

```mermaid
flowchart TD
    A[Support inbox] --> B[FastAPI case service]
    B --> C[(PostgreSQL and outbox)]
    C --> D[Dispatcher and Celery workers]
    D --> E[LangGraph supervisor]
    E --> F[Order and payment tools via MCP]
    E --> G[Courier agent via A2A]
    E --> H[Policy retrieval via pgvector]
    F --> I[Evidence review]
    G --> I
    H --> I
    I --> J[Policy checks and human approval]
    J --> K[Sandbox execution and verification]
```

The planned backend is a feature-based Python modular monolith with independent workers. Business rules govern external actions. Agents gather evidence and propose decisions.

## Project guide

- [Five-phase roadmap](docs/roadmap.md)
- [Engineering guidelines](AGENTS.md)
- [Contributing](CONTRIBUTING.md)

## License

[Apache License 2.0](LICENSE) · Copyright 2026 Mohammed Shaad N
