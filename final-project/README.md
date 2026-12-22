# Final project

A serverless ML system that predicts the queue days needed for student housing vacancies in Stockholm, with a dashboard and an LLM agent. See the [full project description](docs/README.md).

This is a uv workspace, separate from the labs. The packages share one lockfile:

- [`packages/core/`](packages/core/) (`housing-core`): shared configuration, schemas and feature code
- [`packages/pipelines/`](packages/pipelines/) (`housing-pipelines`): data collection, training and inference
- [`packages/app/`](packages/app/) (`housing-app`): dashboard and chat agent

`housing-pipelines` and `housing-app` depend on `housing-core`, never on each other. The packages are empty for now.

## Setup

From this `final-project/` directory, install all packages:

```sh
uv sync --all-packages
```

Or install only one, with its dependencies:

```sh
uv sync --package housing-pipelines
```
