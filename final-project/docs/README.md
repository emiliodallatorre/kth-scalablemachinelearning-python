# A Serverless ML System with Deep Queue Prediction and an LLM Agent for Student Housing in Stockholm

Project proposal for Scalable Machine Learning and Deep Learning.

- **Team members:** Livia Cardaccia, Emilio Dalla Torre, Filippo Galletta
- **Date:** December 8, 2026

## 1. Problem Description

Finding student accommodation in Stockholm means balancing rent, accommodation type, commute to the university and, above all, housing-queue days. Published queue averages are backward-looking, and the queue time needed for a specific vacancy varies with area, rent, unit type, listing characteristics and time of year. A student with 400 queue days cannot easily tell which of today's vacancies are realistically within reach, nor easily find the relevant queue rules.

Our solution is a serverless ML system that continuously collects newly published student-housing vacancies, predicts with a deep probabilistic model how competitive each one will be (the queue days needed to obtain it), and combines this with rent and public-transport commute time. Students use a dashboard and a conversational agent: a user can type "a cheap studio near KTH, I have 300 queue days" and receive a ranked list of current vacancies with the predicted queue-day threshold, an uncertainty range, rent, commute time and a plain-language explanation.

**Research questions:**

1. Can a probabilistic deep model predict the queue days needed for a Stockholm student-housing vacancy better than gradient-boosted trees and historical averages?
2. Can an LLM agent with tool calling and retrieval reliably turn free-text requests into structured queries and grounded answers?

The scope is Stockholm and publicly documented student-housing properties. The system predicts a market-level threshold for a vacancy, not the outcome of an individual application, and cannot guarantee that a student will get a particular apartment.

## 2. System Architecture and Tools

The system follows the feature–training–inference (FTI) architecture on free serverless infrastructure: **Python/Pandas** (collection, features), **Hopsworks** (feature store, model registry), **GitHub Actions** (scheduling), **PyTorch** and **CatBoost** (deep model, baseline), **Hugging Face Transformers/PEFT** (LLM, LoRA), **sentence-transformers with ChromaDB** (retrieval), **Modal** (GPU jobs and LLM serving on free credits) and **Streamlit/Gradio on Hugging Face Spaces** with Plotly and Folium (interface).

- **Feature pipelines (daily):**
  1. a vacancy pipeline snapshots newly published and recently closed SSSB vacancies into Hopsworks feature groups with event-time columns, including listing-text embeddings;
  2. commute times from each property to four campuses, computed from the SL GTFS Regional feed and refreshed when the schedule changes;
  3. a benchmark pipeline refreshing SCB and Bostadsförmedlingen statistics when new releases appear;
  4. a document pipeline re-indexing queue rules, contract terms and FAQ pages into a vector store when they change.
- **Training pipeline (weekly):** the deep model and the CatBoost baseline are trained and compared on a time-consistent feature view; the best model is registered. If completed, the LoRA adapter of the agent is versioned in the same registry.
- **Inference pipeline (daily batch):** predicts queue-day quantiles for all open vacancies; predictions for vacancies that later close are compared with the observed outcome (hindcast) to monitor error.
- **Interface:** map, filters, ranked recommendations and monitoring page, plus a chat tab backed by the agent.

## 3. Data

Four sources are integrated, prioritising official Swedish data. Each keeps its own label and definition, and each snapshot records its source and retrieval date. Queue days from SSSB and Bostadsförmedlingen come from separate systems and are never treated as interchangeable.

1. **SSSB (primary, continuously updated).** The [housing catalogue and area map](https://www.sssb.se/en/our-homes/) and vacancy listings give area, type, size, rent, location, description text, publication and closing dates, and queue-time information. Daily snapshots build a growing time series; closed vacancies provide the training target.
2. **Bostadsförmedlingen Stockholm.** The [open statistics service](https://bostad.stockholm.se/statistik/hyra-och-kotid-per-omrade/) gives rent and queue-time statistics by area, rooms and housing type, used as context features. If its volume of listings and outcomes can be collected under its terms, it is also used to pre-train the deep model (stretch goal).
3. **Trafiklab GTFS Regional (updated daily).** The [SL schedule dataset](https://www.trafiklab.se/api/gtfs-datasets/gtfs-regional/) gives scheduled journey times (with transfers and walking) to KTH, Stockholm University, Karolinska Institutet and Södertörn University for morning, midday and evening departures. An API key is required.
4. **SCB, Rents for Dwellings (slowly changing).** Annual rent statistics via [PxWebApi v2](https://www.scb.se/en/services/open-data-api/pxwebapi/pxwebapi-2.0/) serve as rent benchmark features.

**Target and data risk.** The primary target is the queue days required to obtain a closed vacancy (e.g. the accepted applicant's queue time or observed cutoff), as published on or derivable from listings. Because daily collection starts only now, approximately four weeks of snapshots will exist at the deadline. In week one we verify which outcome fields exist, how many closed vacancies are available and whether automated collection is permitted. If the per-vacancy history is too short for a reliable deep model, we use the fallback target: average monthly rent of a housing segment from SCB and Bostadsförmedlingen, which has many years of history, with the same pipelines and model family. Collection of vacancy snapshots continues in either case, and the hindcast monitoring shows the live predictor's accuracy as outcomes arrive.

**Features.** Area and unit type (learned embeddings), floor area, rooms, rent and rent per m² relative to the benchmark, GTFS commute time per campus, move-in month (cyclical), days on market, open vacancies in the same area, lagged area-level queue statistics, and a listing-text embedding.

## 4. Methodology

**Deep model.** A feed-forward network combines learned categorical embeddings, numeric features and a sentence-embedding of the listing text, and outputs several quantiles of the target jointly with the pinball loss. Dropout, weight decay, early stopping and a small hyperparameter search address the limited sample size.

**Baselines:** the area's published average, the historical median for the same area and unit type, Ridge regression, and CatBoost with quantile loss. The deep model is reported as an improvement only if it beats these on held-out data; an honest negative result with a careful comparison is an acceptable outcome.

**Evaluation:** chronological split with the most recent data held out; MAE, RMSE, pinball loss and interval coverage by area and unit type, plus live hindcasts in the dashboard.

**LLM agent.** An open instruction-tuned model (about 1–3B parameters) is given tools to filter vacancies, get the predicted threshold, get the commute time and retrieve rules, with retrieval-augmented answers over the indexed documents that cite their passages. The agent works first with prompting and in-context examples (core). As a stretch goal, the model is LoRA/QLoRA fine-tuned on synthetic and hand-written request–tool-call pairs in English and Swedish, and compared against the prompted version. Evaluation uses a held-out request set (valid-JSON rate, constraint extraction accuracy, tool-selection accuracy) and a set of rule questions (groundedness against the cited passage).

**Recommendation layer.** Constraints (maximum rent, accommodation type, maximum commute, queue days), extracted by the agent and always shown to the user for confirmation, filter open vacancies. The predicted threshold is compared with the user's queue days to give a feasibility indicator with its uncertainty range, and remaining vacancies are ranked by a transparent, configurable score of affordability, commute and feasibility. This is a decision-support heuristic, not a probability of receiving an offer.

**Limitations.** Few closed vacancies with outcomes at first; thresholds depend on an applicant pool the data do not capture; scheduled GTFS times ignore real-time delays; source terms limit collection frequency and reuse; model estimates are distinguished from observed values and official statistics.

## 5. Plan, Scope and Division of Work

**Core scope:** daily vacancy, commute and benchmark pipelines; baselines and deep model with hindcast monitoring; agent with tool calling and RAG (prompted); dashboard with chat.

**Stretch:** LoRA fine-tuning of the agent, pre-training on Bostadsförmedlingen data.

**Workstreams:**

- **(A)** data and feature pipelines, scheduling and Hopsworks;
- **(B)** commute and benchmark features, then the deep model, baselines and evaluation;
- **(C)** agent, RAG, dashboard and deployment.

Everyone contributes to the evaluation and report.
