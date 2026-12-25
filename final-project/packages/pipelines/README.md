# housing-pipelines

The batch jobs: collecting data, training the model and predicting every day. They follow the feature–training–inference pattern and exchange data through Hopsworks.

## Planned modules

| Module | Job | Schedule |
| --- | --- | --- |
| `collectors/` | SSSB vacancies, rule pages and area averages; commute times and benchmarks if there is time | vacancies daily, pages weekly |
| `training/` | dataset, baselines, quantile network, evaluation | weekly |
| `inference/` | predictions for open vacancies, comparison with real outcomes | daily |

Collectors belong to the data part of the project; training and inference belong to the model part. See the [task distribution](../../README.md#who-does-what).

## SSSB vacancies

`collectors/sssb_vacancies.py` saves every open vacancy, including the number of applicants and the queue days of the leading applicant. Run it from `final-project/`; the files go to `data/`, which is not committed:

```bash
uv run --package housing-pipelines python -m housing_pipelines.collectors.sssb_vacancies
```

Each snapshot is two files: a Parquet table with the columns defined in [`housing_core/schemas.py`](../core/src/housing_core/schemas.py), and the raw data as SSSB returned it.

The [workflow](../../../.github/workflows/collect-vacancies.yml) runs it every hour from 06:07 to 09:07 and from 12:07 to 15:07, and keeps the files as GitHub artifacts for 90 days. GitHub only runs the schedule from `main`.

What we learned about the source on 22 December 2026:

- **The training target is available.** SSSB shows the queue days of the leading applicant while a vacancy is open. It offers the home to that applicant after closing, so the last value before closing is our best estimate of the queue days needed. It can be too high: one applicant can lead for up to five homes but gets an offer for only one, chosen at random. If they decline, the home is published again.
- **Vacancies disappear when they close.** They normally close on Thursday at 10:00 and Monday at 16:00, but holidays change this, so the closing time is read from each vacancy.
- **All 84 vacancies open on 22 December close on 4 January 2027 at 16:00**, after our finish date.
- **`robots.txt` allows the pages we use**, and we found no terms that forbid automated collection. We haven't asked SSSB.

### Past results

[Svadola/sssb-stats](https://github.com/Svadola/sssb-stats) has recorded SSSB every hour since 10 June 2026. The repository has no licence, but the author gave us permission to use the data. Credit them in the report and the app, and don't commit the data here.

`collectors/sssb_stats.py` converts a local clone into our table, with `sssb-stats` as the source:

```bash
uv run --package housing-pipelines python -m housing_pipelines.collectors.sssb_stats path/to/sssb-stats
```

Checked on 22 December 2026:

- It holds 2,978 closed vacancies in 25 areas, all with a last recorded value.
- It matched our own snapshot for all 84 vacancies open that day.
- The last value isn't always from the final minutes: 742 were recorded within 5 minutes of closing, 1,405 within an hour and 2,393 within 4 hours. Among the precise ones with applicants, the value 1 to 4 hours earlier was already the final one 84% of the time.
- The `properties` column is empty, because they don't record it.
- SSSB renamed Skärmarbrink to Hammarbyhemmet in autumn 2026, so the converter uses the new name throughout.

To get the training target, take the last snapshot of each vacancy that isn't later than `closes_at`. How early that snapshot may be is a choice for the model part.

## SSSB rule pages and area averages

`collectors/sssb_pages.py` reads SSSB's English website and saves two Parquet tables, also defined in `housing_core/schemas.py`:

```bash
uv run --package housing-pipelines python -m housing_pipelines.collectors.sssb_pages
```

- **Area averages:** the average queue days that SSSB publishes per area and type of home, used as a baseline for the model. Join them with vacancies on `area` and `unit_type`, which `housing_core.features.unit_type` calculates from a vacancy's `housing_type`.
- **Rule passages:** queue rules, contract terms and FAQ, split by heading and with the page's address, so the chat agent can cite them. The pages are listed in `RULE_PAGES`.

The [workflow](../../../.github/workflows/collect-pages.yml) runs it every Monday and keeps the files for 90 days, like the vacancies.

Good to know:

- **The averages cover the whole of 2026**, so they include vacancies the model is tested on. This gives the baseline a small advantage, which the report should mention.
- **Flemingsberg has no area page**, so vacancies there have no published average.
- **SSSB sometimes answers with an empty or error page.** `collectors/download.py` tries again when that happens.

## Loading into Hopsworks

The [workflow](../../../.github/workflows/load-hopsworks.yml) runs after every collection and loads the snapshots of the last week, so the next run makes up for a failed one. It is separate from the collection, so a problem in Hopsworks never costs us a snapshot. Started by hand on GitHub, it loads everything again: all snapshots still kept there and the past results.

The tables can only be written inside Hopsworks. `upload.py` therefore uploads the files over HTTPS and starts a job there, `housing-write-tables`, which runs `write_tables.py`. The job adds the rows, compares every stored value with the uploaded files, and saves the copy that [`store.read`](../core/README.md#reading-the-data) downloads. Loading the same data twice doesn't create duplicates.

To add a table, such as the predictions, define it in `housing_core/store.py` and add it to the lists in `upload.py` and `write_tables.py`.

## Decisions

- **One package, separate jobs.** The three modules share schemas and feature code, so they live together. They still run as separate GitHub Actions jobs, so a model failure never stops the daily snapshot.
- **The SSSB collector comes first.** The training history only grows while it runs, and a missed day may not be recoverable.
- **Snapshot just before closing, not only once a day.** Applicants can register until the last minute. If a closing is less than two hours away, the job waits and takes a second snapshot one minute before it. GitHub can drop scheduled runs or start them hours late, so four are planned before each closing.
- **Commute times and benchmarks are optional.** They are collected only if there is enough time, so the model and the app must work without them.
- **Collectors stay light.** PyTorch and CatBoost go in a separate `training` dependency group, so the daily collection doesn't install them. Inference needs the library of whichever model wins.
- **Never import from `housing-app`.** Shared code goes in `housing-core`.
- **Workflows live in `.github/workflows/` at the repository root**, as GitHub requires.
- **Split data by time, never at random.** The most recent data is held out for evaluation.
- **The deep model must beat the baselines on held-out data** to count as an improvement. An honest negative result is acceptable.

## Still to verify

- Whether the past results are enough to train a reliable model.

If the target isn't available or the history is too short, the [project description](../../docs/README.md#3-data) defines a fallback: predicting the average rent of a housing segment. Collection continues in either case. That fallback needs the SCB and Bostadsförmedlingen data, so choosing it would make the benchmarks collector required.
