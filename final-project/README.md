# Final project

## Who does what

| Part | Owner | Code |
| --- | --- | --- |
| [Data pipelines](#data-pipelines) | Emilio | `packages/core/`, `packages/pipelines/` |
| [Model](#model) | Filippo or Livia | `packages/pipelines/` |
| [App](#app) | Filippo or Livia | `packages/app/` |

Filippo and Livia decide between them who takes the model and who takes the app. Everyone contributes to the evaluation and the report.

### Data pipelines

Collects the data everything else depends on, so it comes first.

- Define the shared schemas and configuration in `housing-core`: which tables exist, and their columns and types. The model and the app both read data through these.
- Take a daily snapshot of SSSB vacancies, both newly published and recently closed. Closed vacancies provide the queue days the model learns from.
- Compute commute times from each property to the four campuses, using the SL timetable data.
- Collect the rent and queue-time benchmarks from SCB and Bostadsförmedlingen.
- Collect the queue rules, contract terms and FAQ pages that the chat agent answers from.
- Store everything in Hopsworks and run the collection every day with GitHub Actions.

### Model

Predicts how many queue days each open vacancy will need, with an uncertainty range.

- Build the training dataset from the data in Hopsworks, split by time so the most recent data is held out.
- Train the baselines: published area average, historical median, Ridge regression and CatBoost.
- Train the PyTorch quantile network and compare it with the baselines.
- Retrain weekly and register the best model in Hopsworks.
- Run a daily job that writes predictions for all open vacancies, and compares earlier predictions with the real outcome once a vacancy closes.

### App

What students see and use. It reads the collected data and the predictions, and does no training or collection itself.

- Build the dashboard: map, filters, ranked recommendations and a monitoring page showing how accurate the predictions are.
- Build the chat agent, which turns a request such as "a cheap studio near KTH, I have 300 queue days" into a search, and shows the extracted constraints for confirmation.
- Give the agent its tools: filter vacancies, get the predicted queue days, get the commute time and look up the queue rules with cited sources.
- Serve the language model on Modal and deploy the app on Hugging Face Spaces.
- Evaluate the agent on a held-out set of requests and rule questions.

## About the project

A serverless ML system that predicts the queue days needed for student housing vacancies in Stockholm, with a dashboard and an LLM agent. See the [full project description](docs/README.md).

## Structure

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
