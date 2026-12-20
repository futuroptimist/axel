# Agents.md for axel

This file guides LLM assistants working on this repository. See the [Agents.md specification](https://gist.github.com/dpaluy/cc42d59243b0999c1b3f9cf60dfd3be6) and [agentsmd.net](https://agentsmd.net/) for background.

## Project Structure
- `axel/` – Python package with the CLI and helpers
- `tests/` – pytest suite
- `docs/` – documentation and security notes
- `outages/` – dated outage postmortems and their companion JSON metadata
- `examples/` – sample repo lists
- `issues/` – markdown tasks to track progress

## Coding Conventions
- Python 3.11+
- Black and isort formatting
- Descriptive names and inline comments for complex logic
- Keep modules small; prefer functions over large classes

## Testing Requirements
- Run `flake8 axel tests` and `pytest --cov=axel --cov=tests` before committing
- `pre-commit run --all-files` enforces formatting and runs tests
- Add tests for new functionality

## Pull Request Guidelines
1. Provide a clear description and reference related issues
2. Ensure all checks pass and coverage does not regress
3. Include screenshots if UI changes are introduced
4. Keep each PR focused on one concern
5. Review incident reports for the [outage catalog convention](README.md#outage-postmortems), even when CI is green.

### Outage postmortem review

Read relevant entries in this repo's `outages/` before changing a component
with incident history. The catalog is learning context for humans and AI agents
working on Axel: it explains which assumptions failed here, what decisions
followed, and which signals or regression checks matter now.

- **Authors:** Store each outage or operational incident postmortem as
  `outages/YYYY-MM-DD-<slug>.md` with a same-stem `.json` file in `outages/`.
  Use the incident date, not the PR date. The JSON `id` must equal the
  filename stem, `date` must match the filename date, and `longForm`
  must point to the matching Markdown file from the repo root.
- **Reviewers:** When a PR introduces, moves, or edits a postmortem, inspect the
  changed paths and the resulting tree. Flag the report if it lives in
  `docs/` or elsewhere, or if the companion is missing or mismatched. Name
  the offending path and the expected Markdown/JSON pair in the finding; do
  not call the PR ready until corrected. Also check that the report teaches
  a contributor unfamiliar with the incident what to inspect or test in this
  codebase. If that is missing, request a specific lesson grounded in the
  observed failure and linkable evidence. A runbook or guide that only
  explains or links to postmortems is not itself an incident record.
- **Example:** A PR adding only
  `docs/github-authentication-postmortem-2026-12.md` is a format finding.
  Use the [paired GitHub authentication outage record](outages/2026-12-13-github-authentication-loss.md)
  as the corrected example.

## Programmatic Checks
```bash
flake8 axel tests
pytest --cov=axel --cov=tests
```

## Workflow Notes
- Before commits, pushes, or other operational mutations, run
  `python -m axel.working_hours --config .axel/hillclimb/config.yml` and proceed only
  when it succeeds. Repeat the check before each later mutation. Default blocked
  working hours are Monday–Friday, 09:00 inclusive to 17:00 exclusive in
  `America/Los_Angeles` (DST-aware). Read-only inspection and planning may continue.
  Forks/clones can customize the configuration; see
  [the working-hours guide](docs/HILLCLIMB.md#working-hours-guard).
- Manage repositories with `python -m axel.repo_manager`
- Set `AXEL_REPO_FILE` for a custom repo list
- Keep the [roadmap](README.md#roadmap) updated
- Suggest quests that link multiple projects from `repos.txt`
- Document private notes in `local/` (ignored by Git)
- Scan for secrets with the command in `README.md` before publishing
- Integrate `token.place` clients and coordinate with [gabriel](https://github.com/futuroptimist/gabriel)
- Use [`futuroptimist/flywheel`](https://github.com/futuroptimist/flywheel) when starting new repositories to
  inherit preconfigured linting, testing, and docs checks. Flywheel is the
  opinionated reference stack and a superset of conventions used across the
  maintainer's repositories. Check Axel's local rules and examples first,
  then consult Flywheel for applicable precedent. Don't copy unrelated
  boilerplate or override a documented Axel-specific decision.
