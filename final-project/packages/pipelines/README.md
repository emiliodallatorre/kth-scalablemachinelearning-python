# housing-pipelines

The batch jobs: collecting data, training the model and predicting every day. They follow the feature–training–inference pattern and exchange data through Hopsworks.

## Planned modules

| Module | Job | Schedule |
| --- | --- | --- |
| `collectors/` | SSSB vacancies and rule documents; commute times and benchmarks if there is time | daily |
| `training/` | dataset, baselines, quantile network, evaluation | weekly |
| `inference/` | predictions for open vacancies, comparison with real outcomes | daily |

Collectors belong to the data part of the project; training and inference belong to the model part. See the [task distribution](../../README.md#who-does-what).

## SSSB vacancies

`collectors/sssb_vacancies.py` saves every open vacancy, including the number of applicants and the queue days of the leading applicant. Run it from `final-project/`; the files go to `data/`, which is not committed:

```bash
uv run --package housing-pipelines python -m housing_pipelines.collectors.sssb_vacancies
```

Each snapshot is two files: a Parquet table with the columns defined in [`housing_core/schemas.py`](../core/src/housing_core/schemas.py), and the raw data as SSSB returned it.

The [workflow](../../../.github/workflows/collect-vacancies.yml) runs it at 08:07, 09:07, 14:07 and 15:07, and keeps the files as GitHub artifacts for 90 days. GitHub only runs the schedule from `main`.

What we learned about the source on 22 December 2026:

- **The training target is available.** SSSB shows the queue days of the leading applicant while a vacancy is open. It offers the home to that applicant after closing, so the last value before closing is our best estimate of the queue days needed. It can be too high: one applicant can lead for up to five homes but gets an offer for only one, chosen at random. If they decline, the home is published again.
- **Vacancies disappear when they close.** They normally close on Thursday at 10:00 and Monday at 16:00, but holidays change this, so the closing time is read from each vacancy.
- **All 84 vacancies open on 22 December close on 4 January 2027 at 16:00**, after our finish date.
- **SSSB publishes average queue days** per area and housing type for the past year, on its area pages.
- **`robots.txt` allows the pages we use**, and we found no terms that forbid automated collection. We haven't asked SSSB.

## Decisions

- **One package, separate jobs.** The three modules share schemas and feature code, so they live together. They still run as separate GitHub Actions jobs, so a model failure never stops the daily snapshot.
- **The SSSB collector comes first.** The training history only grows while it runs, and a missed day may not be recoverable.
- **Snapshot just before closing, not only once a day.** Applicants can register until the last minute. If a closing is less than two hours away, the job waits and takes a second snapshot one minute before it. GitHub can delay or drop scheduled runs, so two runs cover each closing.
- **Commute times and benchmarks are optional.** They are collected only if there is enough time, so the model and the app must work without them.
- **Collectors stay light.** PyTorch and CatBoost go in a separate `training` dependency group, so the daily collection doesn't install them. Inference needs the library of whichever model wins.
- **Never import from `housing-app`.** Shared code goes in `housing-core`.
- **Workflows live in `.github/workflows/` at the repository root**, as GitHub requires.
- **Split data by time, never at random.** The most recent data is held out for evaluation.
- **The deep model must beat the baselines on held-out data** to count as an improvement. An honest negative result is acceptable.

## Still to verify

- Where to get enough closed vacancies to train on. Nobody was collecting SSSB data before 22 December 2026, and unless SSSB publishes vacancies with an earlier closing time, our own snapshots will contain none by 3 January.

If the target isn't available or the history is too short, the [project description](../../docs/README.md#3-data) defines a fallback: predicting the average rent of a housing segment. Collection continues in either case. That fallback needs the SCB and Bostadsförmedlingen data, so choosing it would make the benchmarks collector required.
