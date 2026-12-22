# housing-pipelines

The batch jobs: collecting data, training the model and predicting every day. They follow the feature–training–inference pattern and exchange data through Hopsworks.

## Planned modules

| Module | Job | Schedule |
| --- | --- | --- |
| `collectors/` | SSSB vacancies, commute times, benchmarks, rule documents | daily |
| `training/` | dataset, baselines, quantile network, evaluation | weekly |
| `inference/` | predictions for open vacancies, comparison with real outcomes | daily |

Collectors belong to the data part of the project; training and inference belong to the model part. See the [task distribution](../../README.md#who-does-what).

## Decisions

- **One package, separate jobs.** The three modules share schemas and feature code, so they live together. They still run as separate GitHub Actions jobs, so a model failure never stops the daily snapshot.
- **The SSSB collector comes first.** The training history only grows while it runs, and a missed day may not be recoverable.
- **Collectors stay light.** PyTorch and CatBoost go in a separate `training` dependency group, so the daily collection doesn't install them. Inference needs the library of whichever model wins.
- **Never import from `housing-app`.** Shared code goes in `housing-core`.
- **Workflows live in `.github/workflows/` at the repository root**, as GitHub requires.
- **Split data by time, never at random.** The most recent data is held out for evaluation.
- **The deep model must beat the baselines on held-out data** to count as an improvement. An honest negative result is acceptable.

## Still to verify

- Whether closed SSSB vacancies show the queue days that were needed. This is the training target.
- Whether SSSB's terms allow automated collection, and how often.

If the target isn't available or the history is too short, the [project description](../../docs/README.md#3-data) defines a fallback: predicting the average rent of a housing segment. Collection continues in either case.
