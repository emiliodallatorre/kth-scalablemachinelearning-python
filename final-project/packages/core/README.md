# housing-core

The contract between the data pipelines, the model and the app. Anything that two of them must agree on is defined here, once.

## What belongs here

- **Schemas:** feature group names, columns and types in Hopsworks. If these drift apart between packages, the model can break without an error.
- **Feature code:** calculations such as rent per m² or the cyclical move-in month. Training and inference must run exactly the same code.
- **Configuration:** project settings, the four campuses, feature group versions and the names of the API keys (never their values).
- **Hopsworks client:** one shared way to connect, read and write.

## Reading the data

The tables are in the Hopsworks project `emiliodallatorre` on [eu.hopsable.com](https://eu.hopsable.com). Ask Emilio to invite you, create your own API key there with all permissions selected, and set it as the `HOPSWORKS_API_KEY` environment variable. Then this works on any computer:

```python
from housing_core import store

project = store.connect()
vacancies = store.read(project, store.VACANCIES)
```

| Table | One row per | Contents |
| --- | --- | --- |
| `store.VACANCIES` | vacancy and snapshot | open vacancies with the leading queue days, since 10 June 2026 |
| `store.AVERAGES` | area, type of home and collection | average queue days published by SSSB |
| `store.RULES` | page heading and collection | queue rules, contract terms and FAQ |

- The columns are described in [`schemas.py`](src/housing_core/schemas.py).
- Every table keeps all collections. For the current averages or rules, keep only the rows with the latest `collected_at`.
- Vacancies come from two sources: our own snapshots (`sssb`) and the [past results](../pipelines/README.md#past-results) (`sssb-stats`). From 22 December 2026 the same vacancy can appear in both.

**Always use `store.read`.** Hopsworks' own functions for reading a table only work inside Hopsworks, because the server keeps its database on a private network. `store.read` downloads a copy of the table that is saved after every load.

## Decisions

- **Keep it lightweight.** Every other package installs this one, including the daily collection job and the deployed app. No PyTorch, CatBoost or dashboard libraries.
- **It depends on no other package in the workspace.** `housing-pipelines` and `housing-app` import it, never the other way round.
- **Agree on schema changes together.** A change here affects all three parts of the project.
- **Keep sources separate.** Queue days from SSSB and Bostadsförmedlingen come from different systems and are never interchangeable. Every snapshot records its source and retrieval date.
