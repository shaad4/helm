# Contributing to Helm

Start with the [roadmap](docs/roadmap.md). For a large change, open an issue describing the support scenario and expected result before implementation.

1. Fork the repository and branch from main.
2. Keep each pull request focused on one behaviour.
3. Use synthetic examples. Include a regression test for changed behaviour and update the relevant documentation.
4. In the pull request, describe the expected outcome, checks run, known limitations and any effect on tenant isolation or approval requirements.

For fixture changes, run `python3 -m json.tool fixtures/duplicate-payment.json` and compare the evidence with the expected findings. This command validates JSON syntax only.

Only contribute material you have the right to share under the [Apache License 2.0](LICENSE). Never post secrets or identifiable customer data in issues or pull requests.

## Commit style

Use one commit per small, tested change. Write an imperative subject with a Conventional Commits prefix. For example, use `feat(cases): record new issues`, `fix(payments): ignore repeated capture IDs`, `test(api): cover message replay` or `docs: explain local setup`. Keep branch names and messages focused on the project.
