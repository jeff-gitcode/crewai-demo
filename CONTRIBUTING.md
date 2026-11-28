# Contributing

## Local setup

```sh
git clone --recurse-submodules https://github.com/jeff-gitcode/crewai-demo.git
cd crewai-demo
uv sync --python 3.12 --locked
```

If the repository was cloned without submodules, initialize the optional external catalogs with:

```sh
git submodule update --init --recursive
```

The Todo API and test suite do not require the submodules. The submodules provide external skill catalogs, not application dependencies.

## Run and verify

```sh
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
uv run --locked ruff check app automation crewai_app tests
uv run --locked ruff format --check app automation crewai_app tests
uv run --locked pytest -q
docker build -t local-todo-api .
```

CrewAI can be verified without credentials:

```sh
uv run --locked crewai --version
uv run --locked python -m crewai_app.config
```

## Change workflow

1. Create a focused branch from `master`.
2. Keep changes within the approved scope and preserve unrelated work.
3. Add or update tests for changed behavior.
4. Run the checks above, including Docker when container behavior changes.
5. Open a pull request describing behavior, verification, and migration or deployment impact.

Do not commit secrets, credentials, local `.env` files, virtual environments, generated caches, local databases, Copilot session state, or local `.agents/` installations.

## GitHub and Kanban automation

Repository automation is optional and intentionally isolated from the local API workflow. Contributors do not need GitHub Project credentials or a Copilot subscription to run or test the application.

To work on `automation/`:

- never put token values in code, commits, tests, logs, or issue comments
- use mock tests for normal contributions
- obtain explicit authorization before creating issues, moving cards, assigning agents, setting workflow variables, or configuring secrets
- document credential scopes and activation separately from the code change

## Skills

Project-owned skills belong in `.github/skills/jeff-*`. Vendored third-party skills belong in `.github/external-skills/` and retain their source licenses. Local copies installed under `.agents/` are ignored.

`skills-lock.json` records reproducibility metadata for installed skill sources and may be committed. Do not add a skill package merely because it was installed on one machine; include it only when the repository intentionally depends on it.
