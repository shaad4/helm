# Developing Helm

Read README.md and docs/roadmap.md before changing code. Deliver one reviewable behaviour at a time. Preserve unrelated work.

## Architecture

- Use Python 3.12, uv and pytest for the first implementation. Keep the first investigation offline.
- Organize features under src/helm/modules/<feature>. Add directories as behaviour requires them.
- Keep entities, values and invariants in domain. Put use cases, ports and transaction boundaries in application. Keep FastAPI routes thin and place provider and database adapters in infrastructure.
- Import other modules through public interfaces. Wire dependencies at the application entry point.
- Use integer minor units and currency codes. Distinguish provider event IDs from capture IDs. Keep issues independent within a case.

## Safety and reliability

- Use only synthetic fixtures and sandbox services in development. Never commit credentials, private workspace links, customer records or raw production traces.
- Check workspace and order ownership before revealing evidence. Validate every tool call in application code.
- Require independent approval for refunds. Reconcile an uncertain effect before retrying. Never let model output authorize a payment.

## Definition of done

Add targeted tests for success, a failure and a replay where applicable. Run the available test, type and lint checks. Report commands, results and any skipped checks. Explain the execution path and one trade-off. Update public documentation when behaviour changes. Keep proposed features distinct from shipped functionality.

## Commit style

- Commit each tested behaviour separately using Conventional Commits.
- Use a lowercase type, optional scope and imperative summary, for example `feat(cases): preserve open delivery disputes` or `test(auth): reject membership from another workspace`.
- Describe the project change. Keep tool branding, generation notes and assistant signatures out of messages, branches, source and documentation.
