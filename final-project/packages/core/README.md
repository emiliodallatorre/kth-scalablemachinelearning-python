# housing-core

The contract between the data pipelines, the model and the app. Anything that two of them must agree on is defined here, once.

## What belongs here

- **Schemas:** feature group names, columns and types in Hopsworks. If these drift apart between packages, the model can break without an error.
- **Feature code:** calculations such as rent per m² or the cyclical move-in month. Training and inference must run exactly the same code.
- **Configuration:** project settings, the four campuses, feature group versions and the names of the API keys (never their values).
- **Hopsworks client:** one shared way to connect, read and write.

## Decisions

- **Keep it lightweight.** Every other package installs this one, including the daily collection job and the deployed app. No PyTorch, CatBoost or dashboard libraries.
- **It depends on no other package in the workspace.** `housing-pipelines` and `housing-app` import it, never the other way round.
- **Agree on schema changes together.** A change here affects all three parts of the project.
- **Keep sources separate.** Queue days from SSSB and Bostadsförmedlingen come from different systems and are never interchangeable. Every snapshot records its source and retrieval date.
