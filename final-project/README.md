# Final project

**Everything must be finished by 3 January 2027.** The course deadline is around 6 January; the days in between are a safety margin.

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
- Take snapshots of the open SSSB vacancies every day, and again just before they close. The leading applicant's queue days at closing are what the model learns from.
- Collect the queue rules, contract terms and FAQ pages that the chat agent answers from.
- Collect SSSB's published average queue days per area, which the model is compared with.
- Store everything in Hopsworks and run the collection every day with GitHub Actions.
- Watch the daily collection and fix it if a run fails.

Only if there is enough time:

- Compute commute times from each property to the four campuses, using the SL timetable data.
- Collect the rent and queue-time benchmarks from SCB and Bostadsförmedlingen.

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
- Give the agent its tools: filter vacancies, get the predicted queue days and look up the queue rules with cited sources. Commute time is added only if that data is collected.
- Serve the language model on Modal and deploy the app on Hugging Face Spaces.
- Evaluate the agent on a held-out set of requests and rule questions.

### Accounts and keys

Whoever needs a service first (Hopsworks, Trafiklab, Modal, Hugging Face) creates the account, keeps its keys, and invites the others to the organization or project. Never share passwords or personal logins, and never commit keys to the repository: store them as secrets in the service that uses them, such as GitHub Actions.

## How it fits together

```mermaid
flowchart TB
    sssb["<b>SSSB</b><br/>vacancies, queue rules"]
    sl["<b>Trafiklab</b><br/>SL timetables"]
    stats["<b>SCB, Bostadsförmedlingen</b><br/>rent and queue statistics"]

    collectors["<b>Collectors</b> (daily)<br/>snapshot vacancies, compute commute times,<br/>refresh benchmarks and rule pages"]

    rules[("<b>ChromaDB</b><br/>searchable queue rules")]
    features[("<b>Hopsworks feature store</b><br/>vacancies, commute times,<br/>benchmarks, predictions")]

    training["<b>Training</b> (weekly)<br/>train the quantile network and<br/>baselines, keep the best model"]
    registry[("<b>Hopsworks model registry</b><br/>trained models")]
    inference["<b>Inference</b> (daily)<br/>predict queue days, compare<br/>with real outcomes"]

    agent["<b>Chat agent</b><br/>turns requests into searches,<br/>answers rule questions with sources"]
    dashboard["<b>Dashboard</b><br/>map, filters, ranking,<br/>monitoring"]
    llm["<b>Language model</b> on Modal<br/>open model, 1–3B parameters"]
    student(["<b>Student</b>"])

    sssb & sl & stats --> collectors
    collectors --> rules
    collectors --> features
    features -->|training data| training
    training --> registry
    registry --> inference
    features <-->|vacancies in,<br/>predictions out| inference
    rules --> agent
    features --> agent
    features --> dashboard
    llm <--> agent
    agent <--> student
    dashboard <--> student

    classDef external fill:#e5e7eb,stroke:#6b7280,color:#111827
    classDef data fill:#bfdbfe,stroke:#1d4ed8,color:#111827
    classDef model fill:#fde68a,stroke:#b45309,color:#111827
    classDef app fill:#bbf7d0,stroke:#15803d,color:#111827
    class sssb,sl,stats,student external
    class collectors,rules,features data
    class training,registry,inference model
    class agent,dashboard,llm app
```

Commute times (Trafiklab) and benchmarks (SCB, Bostadsförmedlingen) are included only if there is enough time.

Colours show which part each component belongs to: blue for data pipelines, yellow for the model, green for the app and grey for anything outside the project. GitHub Actions schedules the collectors, training and inference, and the dashboard and chat agent run on Hugging Face Spaces.

`housing-core` isn't shown because it doesn't run by itself: it's the shared code that `housing-pipelines` and `housing-app` both use to read and write the same data.

## About the project

A serverless ML system that predicts the queue days needed for student housing vacancies in Stockholm, with a dashboard and an LLM agent. See the [full project description](docs/README.md).

## Structure

This is a uv workspace, separate from the labs. The packages share one lockfile:

- [`packages/core/`](packages/core/) (`housing-core`): shared configuration, schemas and feature code
- [`packages/pipelines/`](packages/pipelines/) (`housing-pipelines`): data collection, training and inference
- [`packages/app/`](packages/app/) (`housing-app`): dashboard and chat agent

`housing-pipelines` and `housing-app` depend on `housing-core`, never on each other. So far the SSSB collection and the Hopsworks tables are ready.

## Setup

From this `final-project/` directory, install all packages:

```sh
uv sync --all-packages
```

Or install only one, with its dependencies:

```sh
uv sync --package housing-pipelines
```
