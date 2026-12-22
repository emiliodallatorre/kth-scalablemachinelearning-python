# Agent instructions

Always use [Conventional Commits](https://www.conventionalcommits.org/) for commit messages: `<type>: <description>`, for example `feat: add vacancy collector`.

Use meaningful branch names in the form `<type>/<short-description>`, with the same types as Conventional Commits (`feat`, `fix`, `docs`, `refactor`, `test`, `chore`, ...) and a kebab-case description of the work, for example `feat/vacancy-collector` or `docs/data-sources`. Do not use generated or generic names.

Documentation-only changes can be committed directly to `main`. Pull before pushing. Use a branch for everything else.

Commit relevant changes immediately after completing a self-contained task.

Keep the README updated when the project structure or contents change, including links to new labs.
