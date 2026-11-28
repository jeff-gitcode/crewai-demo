# CrewAI Demo

A personal software-delivery workspace for combining CrewAI, Copilot skills, code knowledge tools, specifications, implementation planning, and GitHub Projects.

## Repository resources

- [GitHub repository](https://github.com/jeff-gitcode/crewai-demo)
- [Kanban project](https://github.com/users/jeff-gitcode/projects/2)
- [Documentation](docs/)
- [Project-level skills](.github/skills/)

## Project skills

| Skill | Purpose |
|---|---|
| `jeff-explore-code-skill` | Reverse-engineer features, trace call chains, investigate regressions, and generate specs or plans |
| `jeff-feature-implementation-skill` | Implement features with repository evidence, tests, verification, and review |
| `jeff-project-generator-skill` | Create, configure, verify, and link GitHub Projects and Kanban boards |
| `jeff-python-sdlc-delivery-skill` | Deliver Python APIs through tests, CI/CD, Docker, observability, review, and guarded deployment |
| `jeff-realmaster-skill` | Search and inspect RealMaster listings in a connected browser |
| `jeff-web-search-skill` | Search and inspect general websites through the connected browser |

## Delivery workflow

1. Explore the repository and locate the relevant entry points.
2. Trace architecture, dependencies, tests, and git history.
3. Generate or update a current-state and target-state specification.
4. Produce an implementation plan or RFC.
5. Implement the approved change.
6. Add or update tests and run verification.
7. Review the diff and report residual risks.

Specification should precede implementation planning so plans are grounded in actual repository evidence.

## Kanban

The project uses a Board view named **Kanban** with these columns:

- Backlog
- Ready
- In progress
- In review
- Done

Planning fields include Priority, Size, Estimate, Start date, and Target date.

## Documentation

The `docs/` directory contains:

- `crewai-demo.txt`: a practical one-day CrewAI demo
- `crewai-delivery-agent.txt`: the multi-agent code-delivery design
- `code-explore.txt`: repository investigation and architecture-specification workflow
- `code delivery skill.txt`: the code-delivery skill architecture
- `experience.md`: lessons learned from repository and GitHub Projects setup
