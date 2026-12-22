# Agent instructions

## Final project context

The labs in `labs/` are finished. Current work is the final project in `final-project/`: a serverless ML system that predicts the queue days needed for student housing vacancies in Stockholm, with a dashboard and an LLM agent.

Before working on it, read these in order:

1. [`final-project/README.md`](final-project/README.md): who does what, the workspace structure and setup.
2. [`final-project/docs/README.md`](final-project/docs/README.md): the full project description, including data sources, methodology and scope.
3. The README of the package you are working on, which records its responsibilities, the decisions already taken and the open questions:
   - [`final-project/packages/core/README.md`](final-project/packages/core/README.md): shared schemas, feature code and configuration. Read this one whichever package you work on.
   - [`final-project/packages/pipelines/README.md`](final-project/packages/pipelines/README.md): data collection, training and inference.
   - [`final-project/packages/app/README.md`](final-project/packages/app/README.md): dashboard and chat agent.

If you don't know which part the person you are helping is responsible for, ask them. Stay within that part, and check with them before changing `housing-core`, because it affects everyone.

Follow the decisions recorded in those files. Where the package READMEs and the project description differ, the READMEs are more recent. Don't treat open questions as settled. When a decision is taken or changes, update the relevant README.

Use uv commands to create packages and manage dependencies (`uv init`, `uv add`) instead of writing that configuration by hand.

## Workflow

Always use [Conventional Commits](https://www.conventionalcommits.org/) for commit messages: `<type>: <description>`, for example `feat: add vacancy collector`.

Use meaningful branch names in the form `<type>/<short-description>`, with the same types as Conventional Commits (`feat`, `fix`, `docs`, `refactor`, `test`, `chore`, ...) and a kebab-case description of the work, for example `feat/vacancy-collector` or `docs/data-sources`. Do not use generated or generic names.

Documentation-only changes can be committed directly to `main`. Pull before pushing. Use a branch for everything else.

Commit relevant changes immediately after completing a self-contained task.

Keep the README updated when the project structure or contents change, including links to new labs.
