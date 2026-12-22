# housing-app

What students open: a dashboard and a chat agent. Unlike the pipelines, it runs live.

## Planned modules

- **`dashboard/`:** map, filters, ranked recommendations and a monitoring page.
- **`agent/`:** the chat agent's tools, queue-rule lookup and prompts. The chat is a tab inside the dashboard.

## Decisions

- **It only reads.** Vacancies and predictions come from Hopsworks. The app does no collection, training or prediction.
- **Never import from `housing-pipelines`.** Shared code goes in `housing-core`, so the deployed app installs only what it needs.
- **The agent's tools are thin wrappers** over the same data the dashboard shows: filter vacancies, get the predicted queue days and look up rules.
- **Commute times and benchmarks are optional.** They are collected only if there is enough time, so filters, ranking and the agent must work without them.
- **Rule answers cite their source passage.**
- **The language model runs on Modal**, outside the app. It is an open model of about 1–3B parameters, used first with prompting only. Fine-tuning is a stretch goal.
- **The app is deployed on Hugging Face Spaces.** Spaces won't pick up the uv workspace by itself, so a small deploy step must ship this package together with `housing-core`.
- **Show the extracted constraints to the user for confirmation** before filtering.
- **Present predictions honestly.** Always show the uncertainty range, and never present the ranking as a probability of getting an apartment.

## Still to decide

- Streamlit or Gradio for the dashboard.
- Where ChromaDB is stored. The daily collection job writes the queue rules to it and the deployed app reads them, so both must reach the same copy.
